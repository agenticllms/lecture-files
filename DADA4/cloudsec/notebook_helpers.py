"""Helpers for running cases in the notebooks. Given."""
from cloudsec import cloud, runs
from cloudsec.util import text_of


def show(agent, case_id, first=0):
    """Print the messages from number first on, and then the request that is waiting."""
    values = agent.get_state(runs.settings(case_id)).values
    for m in values["messages"][first:]:
        if m.type == "ai" and text_of(m).strip():
            print("agent: ", text_of(m))
        for call in getattr(m, "tool_calls", None) or []:
            print("call:  ", call["name"], call["args"])
        if m.type == "tool":
            print("result:", text_of(m).split("\n")[0])
    print()
    request = runs.waiting(agent, case_id)
    if request:
        print("waiting for the reviewer:", request.value)
    else:
        print("finished:", values["report"])


def start(agent, alert):
    """Start a case, show what the agent did, and return the case id."""
    case_id = cloud.start_local(alert)
    runs.start_case(agent, case_id)
    show(agent, case_id)
    return case_id


def answer(agent, case_id, decision):
    """Give the agent the reviewer's decision, and show what it did next."""
    request = runs.waiting(agent, case_id)
    if request is None:
        print("This case is not waiting for the reviewer.")
        return
    first = len(agent.get_state(runs.settings(case_id)).values["messages"])
    runs.answer_case(agent, case_id, request.id, decision)
    show(agent, case_id, first)
