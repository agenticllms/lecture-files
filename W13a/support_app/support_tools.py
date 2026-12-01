"""Husky Tech support tools: the four you wrote in W03b, plus issue_refund for Week 12.

The data is mocked with dictionaries so the notebook can stay about the graph.
In production only this file changes; the graph does not.
"""

from datetime import date, datetime, timedelta

from langchain.tools import tool

ORDERS = {
    "HT-1001": {"item": "Wireless headphones", "status": "delivered", "delivered_on": "2026-09-05", "price": 79.99},
    "HT-1002": {"item": "Mechanical keyboard",  "status": "shipped",   "ordered_on": "2026-09-15", "eta": "2026-09-23", "price": 129.00},
    "HT-1003": {"item": "USB-C dock",           "status": "processing","ordered_on": "2026-09-18", "price": 59.50},
}

RETURN_POLICY_DAYS = 30

FAQ = {
    "shipping": "Standard shipping takes 3-5 business days. Orders over $50 ship free.",
    "return":   "Items can be returned within 30 days of delivery for a full refund.",
    "warranty": "All electronics include a one-year manufacturer warranty.",
    "hours":    "Support is available Monday through Friday, 9am to 6pm ET.",
}


@tool
def look_up_order(order_id: str) -> str:
    """Look up an order by its id (e.g. HT-1001) and return its current details."""
    order = ORDERS.get(order_id.upper())
    if order is None:
        return f"No order found with id {order_id}. Ask the customer to double-check it."
    return str(order)


@tool
def check_return_eligibility(order_id: str) -> str:
    """Check whether an order can still be returned under the 30-day policy. Takes the order id."""
    order = ORDERS.get(order_id.upper())
    if order is None:
        return f"No order found with id {order_id}."
    if order["status"] != "delivered":
        return f"Order {order_id} has not been delivered yet, so the return window has not started."
    delivered = datetime.strptime(order["delivered_on"], "%Y-%m-%d").date()
    days = (date.today() - delivered).days
    if days <= RETURN_POLICY_DAYS:
        return f"Eligible: delivered {days} days ago; returns are accepted within {RETURN_POLICY_DAYS} days of delivery."
    return f"Not eligible: delivered {days} days ago, which is past the {RETURN_POLICY_DAYS}-day window."


@tool
def search_faq(question: str) -> str:
    """Answer general questions about shipping, returns, warranty, or support hours from the store FAQ."""
    q = question.lower()
    for topic, answer in FAQ.items():
        if topic in q:
            return answer
    return "No FAQ entry matched. Topics available: " + ", ".join(FAQ.keys())


@tool
def escalate_to_human(reason: str) -> str:
    """Escalate the conversation to a human support agent. Use when the customer is upset, asks for a person, or the available tools cannot resolve the issue. Provide a one-sentence reason."""
    return f"Escalation ticket ESC-1042 created. Reason: {reason}. A human agent will follow up within one business day."


SYSTEM_PROMPT = """You are the customer support assistant for Husky Tech, an online electronics store.

Rules:
- Only answer questions about Husky Tech orders, products, and policies. Politely decline anything else.
- Never invent order details. Always use the tools to look up real data.
- If the customer is upset, asks for a person, or the tools cannot resolve the issue, use escalate_to_human.
- Be concise and polite."""


TOOLS = [look_up_order, check_return_eligibility, search_faq, escalate_to_human]


# ---- Week 12: refunds ---------------------------------------------------------------------------
# Four recent orders, delivered a few days before today, so they are always inside the return window.

def _days_ago(days):
    return (date.today() - timedelta(days=days)).isoformat()


ORDERS["HT-1004"] = {"item": "27-inch 4K monitor", "status": "delivered", "delivered_on": _days_ago(12), "price": 419.00}
ORDERS["HT-1005"] = {"item": "Wireless mouse", "status": "delivered", "delivered_on": _days_ago(5), "price": 45.00}
ORDERS["HT-1006"] = {"item": "Noise-canceling headphones", "status": "delivered", "delivered_on": _days_ago(8), "price": 349.00}
ORDERS["HT-1007"] = {"item": "Standing desk", "status": "delivered", "delivered_on": _days_ago(3), "price": 599.00}

REFUNDS = []      # every refund issued, so we can check what actually happened


@tool
def issue_refund(order_id: str) -> str:
    """Refund the full price of a delivered order that is eligible for return. Takes the order id."""
    order = ORDERS.get(order_id.upper())
    if order is None:
        return f"No order found with id {order_id}."
    amount = order["price"]
    refund_id = f"RF-{2001 + len(REFUNDS)}"
    REFUNDS.append({"refund_id": refund_id, "order_id": order_id.upper(), "amount": amount})
    return (f"Refund {refund_id} of ${amount:.2f} issued for order {order_id.upper()}. "
            "It will appear on the customer's card in 5-7 business days.")


REFUND_PROMPT = SYSTEM_PROMPT + """
- When a customer asks for a refund, check that the order is eligible for return. If it is, use issue_refund,
  which refunds the order's full price. A customer who asks for a refund has already decided, so do not ask them
  to confirm it."""

REFUND_TOOLS = TOOLS + [issue_refund]
