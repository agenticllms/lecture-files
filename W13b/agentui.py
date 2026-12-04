"""Two Gradio pages that share one agent: a chat for the customer, and a review page for the supervisor.

    from agentui import ChatUI, ReviewUI

    ChatUI(agent, config).launch()
    ReviewUI(agent, config).launch()

The pages do not talk to each other. Each one checks the agent's saved state every second, so it shows what
happens on the other page. Use the same config for both. The agent needs a checkpointer.
"""
import html
import inspect
import json

import gradio as gr
from langchain.messages import HumanMessage
from langgraph.types import Command

WAITING = "⏳ **Waiting for a supervisor to approve this request.** You'll get a reply here after they answer."

STYLE = """<style>
.gradio-container { width: 100% !important; max-width: 760px !important; margin: 0 auto !important; }
.gradio-container main { width: 100% !important; padding-top: 12px !important; }
footer { display: none !important; }
.request { border: 1px solid #f0b429; border-left: 5px solid #f0b429; border-radius: 10px; padding: 16px; }
.request h3 { margin: 0 0 10px; font-size: 1.1em; }
.request dl { display: grid; grid-template-columns: max-content 1fr; gap: 6px 18px; margin: 0; }
.request dt { opacity: .7; }
.request dd { margin: 0; font-weight: 600; overflow-wrap: anywhere; }
</style>"""


class ReviewUI:
    """The supervisor's page. It shows the request that is waiting, with a checkbox for each refund. The checked
    refunds are approved, and the others are rejected with the reason in the text box."""

    def __init__(self, agent, config, title="Supervisor"):
        self.agent, self.config, self.title = agent, config, title

    def _refunds(self):
        """The refunds in the request that is waiting, or an empty list."""
        interrupts = self.agent.get_state(self.config).interrupts
        return interrupts[0].value["refunds"] if interrupts else []

    def _show(self, shown):
        """Show the request that is waiting. shown is the id of the one that is already on the page."""
        interrupts = self.agent.get_state(self.config).interrupts
        current = interrupts[0].id if interrupts else "none"
        if current == shown:
            return [gr.skip()] * 5
        card = request_card(interrupts[0].value) if interrupts else "Nothing is waiting for you."
        choices = []
        for refund in self._refunds():
            choices.append((f"{refund['order_id']}: ${refund['amount']:,.2f}", refund["order_id"]))
        return current, card, gr.update(visible=bool(interrupts)), "", gr.update(choices=choices, value=[])

    def _check(self, approved, reason):
        """Every rejected refund needs a reason, because the agent tells the customer."""
        if len(approved) < len(self._refunds()) and not reason.strip():
            raise gr.Error("Write a reason for the refunds you don't approve.")
        return "Sending your answer...", gr.update(visible=False)

    def _send(self, approved, reason):
        """Resume the graph with a decision for each refund."""
        decisions = {}
        for refund in self._refunds():
            if refund["order_id"] in approved:
                decisions[refund["order_id"]] = {"approved": True}
            else:
                decisions[refund["order_id"]] = {"approved": False, "reason": reason}
        if decisions:
            self.agent.invoke(Command(resume=decisions), self.config)

    def interface(self):
        with gr.Blocks(title=self.title) as demo:
            gr.HTML(STYLE, padding=False)
            gr.Markdown(f"## {self.title}")
            shown = gr.State("")
            request = gr.HTML(padding=False)
            with gr.Column(visible=False) as form:
                approved = gr.CheckboxGroup(label="Approve these refunds. The others are rejected.")
                reason = gr.Textbox(label="Reason for rejecting", placeholder="Needed if you don't approve them all")
                send = gr.Button("Send decisions", variant="primary")

            page = [shown, request, form, reason, approved]
            again = lambda: self._show("")
            send.click(self._check, [approved, reason], [request, form]).success(
                self._send, [approved, reason]).then(again, None, page)
            gr.Timer(1).tick(self._show, shown, page, show_progress="hidden")
        return demo

    def launch(self, **kwargs):
        return self.interface().launch(**kwargs)


class ChatUI:
    """The customer's page. The customer can't send a message while the agent is working, or while a request
    is waiting for the supervisor."""

    def __init__(self, agent, config, title="Husky Tech Support"):
        self.agent, self.config, self.title = agent, config, title
        self.working = False

    def _show(self, shown):
        """Show the conversation. shown describes what is already on the page."""
        state = self.agent.get_state(self.config)
        messages, waiting = state.values.get("messages", []), bool(state.interrupts)
        current = (len(messages), waiting, self.working)
        if current == shown:
            return [gr.skip()] * 4
        hint = ("Waiting for a supervisor..." if waiting else "The agent is working..." if self.working else "Type a message")
        ready = not waiting and not self.working
        chat = chat_entries(messages)
        if waiting:                 # only shown on the page. It is not one of the agent's messages.
            chat.append({"role": "assistant", "content": WAITING})
        return current, chat, gr.update(placeholder=hint, interactive=ready), gr.update(interactive=ready)

    def _send(self, text):
        self.working = True
        try:
            self.agent.invoke({"messages": [HumanMessage(content=text)]}, self.config)
        finally:
            self.working = False

    def interface(self):
        # Gradio 5 needs type="messages". Gradio 6 removed it.
        chat_type = {"type": "messages"} if "type" in inspect.signature(gr.Chatbot.__init__).parameters else {}

        with gr.Blocks(title=self.title) as demo:
            gr.HTML(STYLE, padding=False)
            gr.Markdown(f"## {self.title}")
            shown, text = gr.State(), gr.State()
            chat = gr.Chatbot(height=420, show_label=False, placeholder="Send a message to start.", **chat_type)
            with gr.Row(equal_height=True):
                message = gr.Textbox(show_label=False, placeholder="Type a message", scale=6)
                send = gr.Button("Send", variant="primary", scale=1, min_width=90)

            page = [shown, chat, message, send]
            clear = lambda text: (text, gr.update(value="", interactive=False), gr.update(interactive=False))
            gr.on([message.submit, send.click], clear, message, [text, message, send]).then(
                self._send, text, show_progress="hidden").then(lambda: self._show(None), None, page, show_progress="hidden")
            gr.Timer(1).tick(self._show, shown, page, show_progress="hidden")
        return demo

    def launch(self, **kwargs):
        return self.interface().launch(**kwargs)


# ---- how things look ----

def request_card(request):
    """Show each field of the request. html.escape shows the values as plain text."""
    rows = ""
    for name, value in request.items():
        values = value if isinstance(value, list) else [value]          # each item in a list gets its own line
        text = "<br>".join(html.escape(as_text(name, v)) for v in values)
        rows += f"<dt>{html.escape(name.replace('_', ' ').capitalize())}</dt><dd>{text}</dd>"
    return f'<div class="request"><h3>Approval needed</h3><dl>{rows}</dl></div>'


def as_text(name, value):
    """Write one value as text, such as $419.00. A refund is written as HT-1004 | It flickers. | $419.00."""
    if isinstance(value, dict):
        return " | ".join(as_text(k, v) for k, v in value.items())
    return f"${value:,.2f}" if name == "amount" else str(value)


def chat_entries(messages):
    """Turn the agent's messages into chat entries. Each tool call is one line that opens."""
    results = {m.tool_call_id: m.text for m in messages if m.type == "tool"}
    entries = []
    for m in messages:
        if m.type in ("human", "ai") and m.text.strip():
            entries.append({"role": "user" if m.type == "human" else "assistant", "content": m.text})
        for call in getattr(m, "tool_calls", []):
            done = call["id"] in results
            content = f"```json\n{json.dumps(call['args'], indent=2)}\n```"
            if done:
                content += f"\n```\n{results[call['id']]}\n```"
            entries.append({"role": "assistant", "content": content,
                            "metadata": {"title": f"🛠️ {call['name']}" + ("" if done else " ..."), "status": "done"}})
    return entries
