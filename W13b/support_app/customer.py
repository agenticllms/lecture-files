"""The customer's app. Start this one first, and wait for its link.

    python customer.py

Then start the supervisor's app in another terminal, with python review.py. The two apps share only the
database.
"""
from agent import CONFIG, support
from agentui import ChatUI

app = ChatUI(support, CONFIG)

if __name__ == "__main__":
    app.launch()
