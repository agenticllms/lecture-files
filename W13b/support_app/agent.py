"""The support agent with the review node from W13b.1: the supervisor decides on each refund over the limit.
Its conversations and refunds are saved in Supabase."""
import os
from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
from langchain.messages import SystemMessage, ToolMessage
from langchain.tools import ToolRuntime, tool
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode
from langgraph.types import interrupt
import requests
from psycopg_pool import ConnectionPool

import support_tools as st

load_dotenv()

# To use another model, set MODEL, for example to "claude-haiku-5-5", "google_genai:gemini-3.5-flash-lite",
# or "ollama:qwen3.5:9b".
model = init_chat_model(os.getenv("MODEL", "gpt-4.1-mini"))

APPROVAL_LIMIT = 200

# once, when the app starts, as in W11a.2
pool = ConnectionPool(os.environ["SUPABASE_DB_URL"], kwargs={"autocommit": True, "prepare_threshold": 0}, open=True)
pool.wait(timeout=10)           # stop with an error if the database can't be reached
checkpointer = PostgresSaver(pool)
checkpointer.setup()            # creates the tables if they are missing

with pool.connection() as connection:
    connection.execute("CREATE TABLE IF NOT EXISTS support_refunds (order_id TEXT, amount NUMERIC)")
    connection.execute("ALTER TABLE support_refunds ENABLE ROW LEVEL SECURITY")
    connection.execute("CREATE TABLE IF NOT EXISTS support_escalations (id SERIAL PRIMARY KEY, thread_id TEXT, "
                       "reason TEXT, created_at TIMESTAMPTZ DEFAULT now())")
    connection.execute("ALTER TABLE support_escalations ENABLE ROW LEVEL SECURITY")


def save_refund(order_id, amount):
    with pool.connection() as connection:
        connection.execute("INSERT INTO support_refunds VALUES (%s, %s)", (order_id, amount))


@tool
def issue_refund(order_id: str, reason: str) -> str:
    """Refund the full price of a delivered order that is eligible for return. Takes the order id and the customer's reason for the refund."""
    order = st.ORDERS.get(order_id.upper())
    if order is None:
        return f"No order found with id {order_id}."
    amount = order["price"]
    save_refund(order_id.upper(), amount)
    return f"Refund of ${amount:.2f} issued for order {order_id.upper()}."


def save_escalation(thread_id, reason):
    """Saves the escalation and returns its ticket number."""
    with pool.connection() as connection:
        row = connection.execute("INSERT INTO support_escalations (thread_id, reason) VALUES (%s, %s) RETURNING id",
                                 (thread_id, reason)).fetchone()
    return f"ESC-{row[0]}"


@tool
def escalate_to_human(reason: str, runtime: ToolRuntime) -> str:
    """Escalate the conversation to a human support agent. Use when the customer is upset, asks for a person, or the available tools cannot resolve the issue. Provide a one-sentence reason."""
    # The model writes only the reason. ToolRuntime gives the tool the conversation's thread id and messages; the
    # model doesn't see this argument.
    thread_id = runtime.config["configurable"]["thread_id"]
    ticket = save_escalation(thread_id, reason)
    recent = [f"> {'customer' if m.type == 'human' else 'agent'}: {m.text[:300]}"
              for m in runtime.state["messages"] if m.type in ("human", "ai") and m.text][-4:]
    post = (f"**Escalation {ticket}** (conversation `{thread_id}`)\n**Reason:** {reason}\n"
            f"**Recent messages:**\n" + "\n".join(recent))

    # Posts the case in the Discord channel from W13b. The channel is fixed here, and allowed_mentions is empty,
    # so the model can't choose where to post or notify anyone.
    response = requests.post(
        f"https://discord.com/api/v10/channels/{os.environ['DISCORD_CHANNEL_ID']}/messages",
        headers={"Authorization": f"Bot {os.environ['DISCORD_BOT_TOKEN']}"},
        json={"content": post[:2000], "allowed_mentions": {"parse": []}},
        timeout=10)
    if response.status_code != 200:
        return (f"Ticket {ticket} was saved, but the team could not be notified (Discord answered "
                f"{response.status_code}). Give the customer the ticket number and ask them to email support.")
    return (f"Ticket {ticket} was sent to the support team. Tell the customer their ticket number, {ticket}, and that "
            "a person will follow up within one business day.")


# The tools from support_tools, with the Discord version of escalate_to_human in place of the original
TOOLS = [t for t in st.TOOLS if t.name != "escalate_to_human"] + [escalate_to_human, issue_refund]
model_with_tools = model.bind_tools(TOOLS)
sys_msg = SystemMessage(content=st.REFUND_PROMPT)


class SupportState(MessagesState):
    rejected: dict          # the refund calls the supervisor rejected: {call id: reason}


def assistant(state: SupportState) -> dict:
    return {"messages": [model_with_tools.invoke([sys_msg] + state["messages"])]}


# The review node, as in W13b.1. The graph stops here before any tool in the message runs, and the supervisor
# decides on each large refund. ToolNode then runs the calls, and skip_rejected replies to the rejected ones instead.

NO_DECISION = {"approved": False, "reason": "The supervisor did not decide."}


def find_order(call):
    """The order in a refund call, or None if there is no such order."""
    return st.ORDERS.get(str(call["args"].get("order_id", "")).upper())


def large_refunds(message):
    """The refund calls in the message that need approval."""
    large = []
    for call in message.tool_calls:
        if call["name"] == "issue_refund" and find_order(call) and find_order(call)["price"] > APPROVAL_LIMIT:
            large.append(call)
    return large


def route_tools(state: SupportState) -> str:
    """After the assistant: end, run the tools, or ask a person first."""
    last = state["messages"][-1]
    if not last.tool_calls:
        return END
    return "human_review" if large_refunds(last) else "tools"


def customer_message(state):
    """The customer's most recent message."""
    for message in reversed(state["messages"]):
        if message.type == "human":
            return message.text


def human_review(state: SupportState) -> dict:
    """Ask a supervisor about each refund over the limit, and save the ones that were rejected.

    The supervisor answers with a decision for each order, for example
    {"HT-1006": {"approved": True}, "HT-1004": {"approved": False, "reason": "..."}}.
    """
    last = state["messages"][-1]
    large = large_refunds(last)
    refunds = []
    for call in large:
        refunds.append({"order_id": call["args"]["order_id"], "item": find_order(call)["item"],
                        "amount": find_order(call)["price"], "reason": call["args"].get("reason", "")})

    decisions = interrupt({"refunds": refunds, "customer said": customer_message(state)})

    rejected = {}
    for call in large:
        decision = decisions.get(call["args"]["order_id"], NO_DECISION)
        if not decision["approved"]:
            rejected[call["id"]] = decision["reason"]
    return {"rejected": rejected}


def skip_rejected(request, execute):
    """Run the tool call, unless the supervisor rejected it."""
    rejected = request.state.get("rejected", {})
    call_id = request.tool_call["id"]
    if call_id in rejected:
        return ToolMessage(content=f"Not run. A supervisor rejected this refund. Reason: {rejected[call_id]}",
                           tool_call_id=call_id)
    return execute(request)


def build_support(checkpointer):
    builder = StateGraph(SupportState)
    builder.add_node("assistant", assistant)
    builder.add_node("human_review", human_review)
    builder.add_node("tools", ToolNode(TOOLS, wrap_tool_call=skip_rejected))
    builder.add_edge(START, "assistant")
    builder.add_conditional_edges("assistant", route_tools, ["human_review", "tools", END])
    builder.add_edge("human_review", "tools")
    builder.add_edge("tools", "assistant")
    return builder.compile(checkpointer=checkpointer)


support = build_support(checkpointer)

# Both apps use the same conversation. In your app, each conversation needs its own thread_id. To start a new
# conversation here, change the id.
CONFIG = {"configurable": {"thread_id": "support-1"}}
