"""The supervisor's app. Start customer.py first, because it creates the tables in the database.

    python review.py
"""
from agent import CONFIG, support
from agentui import ReviewUI

app = ReviewUI(support, CONFIG)

if __name__ == "__main__":
    app.launch()
