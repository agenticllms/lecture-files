"""The support agent with the review node from W13a.2. Its conversations and refunds are saved in Supabase."""
import os
from typing import Literal

from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
from langchain.messages import SystemMessage, ToolMessage
from langchain.tools import tool
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode
from langgraph.types import Command, interrupt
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


TOOLS = st.TOOLS + [issue_refund]
model_with_tools = model.bind_tools(TOOLS)
sys_msg = SystemMessage(content=st.REFUND_PROMPT)


def assistant(state: MessagesState) -> dict:
    return {"messages": [model_with_tools.invoke([sys_msg] + state["messages"])]}


# The review node, as in W13a.2. The graph stops here before any tool in the message runs, so when it resumes,
# no refund is issued twice.

def find_order(call):
    """The order in a refund call, or None if there is no such order."""
    return st.ORDERS.get(str(call["args"].get("order_id", "")).upper())


def large_refunds(message):
    """The refunds in the message that need approval."""
    return [call for call in message.tool_calls
            if call["name"] == "issue_refund" and find_order(call) and find_order(call)["price"] > APPROVAL_LIMIT]


def route_tools(state: MessagesState) -> str:
    """After the assistant: end, run the tools, or ask a person first."""
    last = state["messages"][-1]
    if not last.tool_calls:
        return END
    return "human_review" if large_refunds(last) else "tools"


def human_review(state: MessagesState) -> Command[Literal["tools", "assistant"]]:
    """Stop and ask a supervisor about the refunds over the limit."""
    last = state["messages"][-1]
    refunds = [{"order_id": call["args"]["order_id"], "item": find_order(call)["item"],
                "amount": find_order(call)["price"], "reason": call["args"].get("reason", "")}
               for call in large_refunds(last)]
    customer = next(m.text for m in reversed(state["messages"]) if m.type == "human")
    decision = interrupt({"refunds": refunds, "customer said": customer})

    if decision["approved"]:
        return Command(goto="tools")
    # reply to every call in the message, because none of them ran
    rejection = f"Not run. A supervisor rejected this request. Reason: {decision['reason']}"
    return Command(goto="assistant", update={
        "messages": [ToolMessage(content=rejection, tool_call_id=call["id"]) for call in last.tool_calls]})


def build_support(checkpointer):
    builder = StateGraph(MessagesState)
    builder.add_node("assistant", assistant)
    builder.add_node("human_review", human_review)
    builder.add_node("tools", ToolNode(TOOLS))
    builder.add_edge(START, "assistant")
    builder.add_conditional_edges("assistant", route_tools, ["human_review", "tools", END])
    builder.add_edge("tools", "assistant")
    return builder.compile(checkpointer=checkpointer)


support = build_support(checkpointer)

# Both apps use the same conversation. In your app, each conversation needs its own thread_id. To start a new
# conversation here, change the id.
CONFIG = {"configurable": {"thread_id": "support-1"}}
