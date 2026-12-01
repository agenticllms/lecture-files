"""The agent's memory of past cases that a person has confirmed, and its connection to Supabase."""
import json
import uuid

from langchain.tools import ToolRuntime, tool
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.store.postgres import PostgresStore
from psycopg_pool import ConnectionPool

from cloudsec import config


def save_case(store, record):
    """Save a confirmed case."""
    # TODO 2.1: notebook 2
    raise NotImplementedError("TODO 2.1 (notebook 2)")


@tool
def find_past_cases(runtime: ToolRuntime) -> str:
    """Read the past cases that a person has confirmed."""
    # TODO 2.1: notebook 2
    raise NotImplementedError("TODO 2.1 (notebook 2)")


def load_past_cases(store):
    """Save the cases in past_cases.json, skipping any that are already there. Given."""
    saved = {item.value.get("id") for item in store.search(config.PAST_CASES, limit=100)}
    with open(config.PAST_CASES_FILE) as f:
        for record in json.load(f):
            if record["id"] not in saved:
                save_case(store, record)


def open_database(url):
    """Connect to Supabase. Returns the pool, and a checkpointer and a store that share it."""
    # TODO 2.3: notebook 2
    raise NotImplementedError("TODO 2.3 (notebook 2)")
