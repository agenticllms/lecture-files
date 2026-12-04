"""Checks your Discord setup for W13b: the bot logs in, posts an approval request in your channel, and waits for
the supervisor to click Approve or Reject.

    python check_discord.py

It reads DISCORD_BOT_TOKEN, DISCORD_CHANNEL_ID, and DISCORD_SUPERVISOR_ID from your .env file. Nothing here talks
to an agent yet; the request is made up. It stops after the first decision, or after 5 minutes.
"""
import asyncio
import os
import sys

import discord
from discord import ui
from dotenv import load_dotenv

load_dotenv()
for name in ("DISCORD_BOT_TOKEN", "DISCORD_CHANNEL_ID", "DISCORD_SUPERVISOR_ID"):
    if not os.getenv(name):
        sys.exit(f"{name} is missing from your .env file. See SETUP.md.")
TOKEN = os.environ["DISCORD_BOT_TOKEN"]
CHANNEL_ID = int(os.environ["DISCORD_CHANNEL_ID"])
SUPERVISOR_ID = int(os.environ["DISCORD_SUPERVISOR_ID"])

# View Channel, Send Messages, Embed Links, and Read Message History
PERMISSIONS = 1024 + 2048 + 16384 + 65536


class RejectReason(ui.Modal, title="Reject the refund"):
    """The form that opens when the supervisor clicks Reject, to ask for the reason."""
    reason = ui.TextInput(label="Reason", placeholder="We need the serial number first.", max_length=300)

    def __init__(self, request):
        super().__init__()
        self.request = request

    async def on_submit(self, interaction: discord.Interaction):
        await self.request.decide(interaction, {"approved": False, "reason": self.reason.value})


class ApprovalRequest(ui.View):
    """The Approve and Reject buttons under the request."""

    def __init__(self):
        super().__init__(timeout=300)
        self.decision = asyncio.get_running_loop().create_future()

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        # Anyone in the server can see the buttons, so only the supervisor's clicks count.
        if interaction.user.id != SUPERVISOR_ID:
            await interaction.response.send_message("Only the supervisor can decide this request.", ephemeral=True)
            return False
        return True

    @ui.button(label="Approve", style=discord.ButtonStyle.success)
    async def approve(self, interaction: discord.Interaction, button: ui.Button):
        await self.decide(interaction, {"approved": True})

    @ui.button(label="Reject", style=discord.ButtonStyle.danger)
    async def reject(self, interaction: discord.Interaction, button: ui.Button):
        await interaction.response.send_modal(RejectReason(self))

    async def decide(self, interaction, decision):
        verdict = "Approved" if decision["approved"] else f"Rejected: {decision['reason']}"
        # Replace the buttons with the decision, so nobody can click twice.
        await interaction.response.edit_message(content=f"{interaction.message.content}\n\n**{verdict}** by "
                                                        f"{interaction.user.mention}", view=None)
        if not self.decision.done():
            self.decision.set_result(decision)
        self.stop()

    async def on_timeout(self):
        if not self.decision.done():
            self.decision.set_result(None)


class Checker(discord.Client):
    async def on_ready(self):
        print(f"1. Logged in as {self.user}.")
        try:
            channel = await self.fetch_channel(CHANNEL_ID)
        except (discord.NotFound, discord.Forbidden):
            print(f"   The bot can't see channel {CHANNEL_ID}. Check DISCORD_CHANNEL_ID, and invite the bot with:")
            print(f"   https://discord.com/oauth2/authorize?client_id={self.application_id}&scope=bot&permissions={PERMISSIONS}")
            return await self.close()
        print(f"2. Found the channel #{channel.name} in {channel.guild.name}.")

        request = ApprovalRequest()
        try:
            await channel.send(f"<@{SUPERVISOR_ID}> **Setup check: a refund needs your approval.**\n"
                               "Order HT-1004, a monitor, $249.99. The customer said: \"It has dead pixels.\"",
                               view=request)
        except discord.Forbidden:
            print("   The bot can see the channel but can't post in it. Give it Send Messages in the channel's settings.")
            return await self.close()
        print("3. Posted the request. Click Approve or Reject in Discord (you have 5 minutes).")

        decision = await request.decision
        if decision is None:
            print("   No decision after 5 minutes.")
        else:
            print(f"4. The supervisor decided: {decision}")
            print("   Your setup works. This dictionary is what W13b passes to Command(resume=...).")
        await self.close()


try:
    Checker(intents=discord.Intents.default()).run(TOKEN, log_handler=None)
except discord.LoginFailure:
    sys.exit("Discord rejected the token. Reset it in the Developer Portal and copy it into DISCORD_BOT_TOKEN again.")
