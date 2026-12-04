"""The support agent from W13b.1: the supervisor decides on each refund over the limit.

The code is the same as in W13b.1. The one difference is that build_support takes the tools and a checkpointer,
so that W13b.2 can add a tool and save the conversations in a database.
"""

import operator
from typing import Annotated

from langchain.messages import ToolMessage
from langgraph.graph import StateGraph, MessagesState, START, END
from langgraph.prebuilt import ToolNode
from langgraph.types import interrupt

import support_tools as st

APPROVAL_LIMIT = 200
NO_DECISION = {"approved": False, "reason": "The supervisor did not decide."}


class ReviewState(MessagesState):
    reviews: Annotated[list[dict], operator.add]
    rejected: dict


def refund_amount(call):
    """The price of the order in a refund call, or 0 if there is no such order."""
    order = st.ORDERS.get(call["args"]["order_id"].upper())
    return order["price"] if order else 0


def large_refunds(message):
    """The refund calls in the message that need approval."""
    large = []
    for call in message.tool_calls:
        if call["name"] == "issue_refund" and refund_amount(call) > APPROVAL_LIMIT:
            large.append(call)
    return large


def customer_message(state):
    """The customer's most recent message."""
    for message in reversed(state["messages"]):
        if message.type == "human":
            return message.text


def human_review(state: ReviewState) -> dict:
    """Ask a supervisor about each refund over the limit, and save the ones that were rejected."""
    last = state["messages"][-1]

    # 1. the refunds the supervisor will see
    large = large_refunds(last)
    refunds = []
    for call in large:
        refunds.append({**call["args"], "amount": refund_amount(call)})

    # 2. stop and wait for the answer
    decisions = interrupt({"refunds": refunds, "customer said": customer_message(state)})

    # 3. a decision for each refund
    reviews = []
    rejected = {}
    for call in large:
        order_id = call["args"]["order_id"]
        decision = decisions.get(order_id, NO_DECISION)
        reason = decision.get("reason", "")
        reviews.append({"order_id": order_id, "amount": refund_amount(call),
                        "approved": decision["approved"], "reason": reason})
        if not decision["approved"]:
            rejected[call["id"]] = reason

    return {"reviews": reviews, "rejected": rejected}


def skip_rejected(request, execute):
    """Run the tool call, unless the supervisor rejected it."""
    rejected = request.state.get("rejected", {})
    call_id = request.tool_call["id"]
    if call_id in rejected:
        return ToolMessage(content=f"Not run. A supervisor rejected this refund. Reason: {rejected[call_id]}",
                           tool_call_id=call_id)
    return execute(request)


def route_tools(state: ReviewState) -> str:
    """After the assistant: end, run the tools, or ask a person first."""
    last = state["messages"][-1]
    if not last.tool_calls:
        return END
    if large_refunds(last):
        return "human_review"
    return "tools"


def build_support(assistant_node, tools, checkpointer):
    builder = StateGraph(ReviewState)
    builder.add_node("assistant", assistant_node)
    builder.add_node("human_review", human_review)
    builder.add_node("tools", ToolNode(tools, wrap_tool_call=skip_rejected))
    builder.add_edge(START, "assistant")
    builder.add_conditional_edges("assistant", route_tools, ["human_review", "tools", END])
    builder.add_edge("human_review", "tools")
    builder.add_edge("tools", "assistant")
    return builder.compile(checkpointer=checkpointer)
