"""The agent in Discord. Customers send the bot a direct message, and the supervisor approves refunds over the limit
in a channel. Each refund gets its own message with Approve and Reject buttons, as in W13b.2.

    python discord_bot.py

It uses the same agent and database as customer.py and review.py. Each direct message conversation is its own
thread, named dm-<the channel id>, so it doesn't share a conversation with the Gradio pages. It needs
DISCORD_BOT_TOKEN, DISCORD_CHANNEL_ID, and DISCORD_SUPERVISOR_ID in .env (see ../SETUP.md).
"""
import asyncio
import os

import discord
from discord import ui
from langchain.messages import HumanMessage
from langgraph.types import Command

from agent import support

TOKEN = os.environ["DISCORD_BOT_TOKEN"]
CHANNEL_ID = int(os.environ["DISCORD_CHANNEL_ID"])
SUPERVISOR_ID = int(os.environ["DISCORD_SUPERVISOR_ID"])


def config(thread):
    return {"configurable": {"thread_id": thread}}


def waiting_for(thread):
    """The order ids that the conversation is waiting for a decision on."""
    state = support.get_state(config(thread))
    if not state.interrupts:
        return []
    order_ids = []
    for refund in state.interrupts[0].value["refunds"]:
        order_ids.append(refund["order_id"])
    return order_ids


# ---- the supervisor's side: a message for each refund, the buttons, and the reason form ----

decisions = {}      # thread id -> {order id: decision}, until every refund in the request has one. Kept in memory,
                    # so a restart in the middle of a request loses the decisions already made.


async def send_request(thread, request):
    channel = bot.get_channel(CHANNEL_ID) or await bot.fetch_channel(CHANNEL_ID)
    refunds = request["refunds"]
    for number, r in enumerate(refunds, start=1):
        text = (f"<@{SUPERVISOR_ID}> **Refund {number} of {len(refunds)}** in conversation `{thread}`\n"
                f"The customer said: \"{request['customer said']}\"\n"
                f"Order {r['order_id']}, {r['item']}: ${r['amount']:.2f}")
        buttons = ui.View(timeout=None)
        buttons.add_item(ui.Button(label="Approve", style=discord.ButtonStyle.success,
                                   custom_id=f"approve:{thread}:{r['order_id']}"))
        buttons.add_item(ui.Button(label="Reject", style=discord.ButtonStyle.danger,
                                   custom_id=f"reject:{thread}:{r['order_id']}"))
        await channel.send(text, view=buttons)


async def decide(interaction, thread, order_id, decision):
    verdict = "Approved" if decision["approved"] else f"Rejected. Reason: {decision['reason']}"
    await interaction.response.edit_message(
        content=f"{interaction.message.content}\n\n**{verdict}** by {interaction.user.mention}", view=None)

    if thread not in decisions:
        decisions[thread] = {}
    decisions[thread][order_id] = decision

    missing = []
    for waiting in waiting_for(thread):
        if waiting not in decisions[thread]:
            missing.append(waiting)
    if missing:
        await interaction.followup.send(f"Recorded. Still waiting for: {', '.join(missing)}", ephemeral=True)
        return

    # every refund in the request has a decision: resume the graph
    out = await asyncio.to_thread(support.invoke, Command(resume=decisions.pop(thread)), config(thread))
    if "__interrupt__" in out:                    # the agent asked for another large refund
        await send_request(thread, out["__interrupt__"][0].value)
        return
    reply = out["messages"][-1].text
    await interaction.followup.send(f"The agent replied to the customer:\n>>> {reply[:1800]}")
    customer = await bot.fetch_channel(int(thread.removeprefix("dm-")))
    await customer.send(reply[:2000])


class RejectReason(ui.Modal, title="Reject the refund"):
    reason = ui.TextInput(label="Reason (the agent tells the customer)", style=discord.TextStyle.paragraph,
                          placeholder="We need a photo of the damage first.", max_length=300)

    def __init__(self, thread, order_id):
        super().__init__()
        self.thread = thread
        self.order_id = order_id

    async def on_submit(self, interaction):
        await decide(interaction, self.thread, self.order_id, {"approved": False, "reason": self.reason.value})


# ---- the bot ----

class SupportBot(discord.Client):
    async def on_ready(self):
        print(f"Logged in as {self.user}. Customers can send it a direct message.")

    async def on_message(self, message):
        """A customer's direct message: run the agent and reply."""
        if message.author.bot or message.guild is not None:          # only direct messages from people
            return
        thread = f"dm-{message.channel.id}"
        if waiting_for(thread):
            await message.channel.send("A supervisor is still reviewing your refund. I'll write here as soon as they decide.")
            return
        async with message.channel.typing():
            out = await asyncio.to_thread(support.invoke, {"messages": [HumanMessage(content=message.content)]},
                                          config(thread))
        if "__interrupt__" in out:
            await send_request(thread, out["__interrupt__"][0].value)
            await message.channel.send("I've asked a supervisor to approve this refund. I'll write here as soon as they decide.")
        else:
            await message.channel.send(out["messages"][-1].text[:2000])

    async def on_interaction(self, interaction):
        """A click on Approve or Reject."""
        if interaction.type != discord.InteractionType.component:
            return
        parts = interaction.data.get("custom_id", "").split(":")
        if len(parts) != 3 or parts[0] not in ("approve", "reject"):
            return
        action, thread, order_id = parts
        if interaction.user.id != SUPERVISOR_ID:
            await interaction.response.send_message("Only the supervisor can decide this request.", ephemeral=True)
            return
        if order_id not in waiting_for(thread):
            await interaction.response.send_message("This refund is no longer waiting for a decision.", ephemeral=True)
            return
        if action == "approve":
            await decide(interaction, thread, order_id, {"approved": True})
        else:
            await interaction.response.send_modal(RejectReason(thread, order_id))


bot = SupportBot(intents=discord.Intents.default())

if __name__ == "__main__":
    bot.run(TOKEN)
