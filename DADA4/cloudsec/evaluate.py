"""Running the agent on the evaluation folders, with and without memory, and scoring the runs. Given.

As in W10b, every run is saved as soon as it finishes, so running the experiment again continues
where it stopped. The scores are computed from the saved runs.
"""
import json
import os
import random

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.store.memory import InMemoryStore
from langgraph.types import Command

from cloudsec import cloud, config
from cloudsec.agent import build_agent, case_message
from cloudsec.company import project_id
from cloudsec.memory import load_past_cases
from cloudsec.util import CallCounter

VERSIONS = ["no_memory", "memory"]

# No company page needs a public folder in these projects, so blocking public access for them does no harm.
MAY_BLOCK = {"accounting", "hiring", "partners"}


def load_folders():
    """The evaluation folders, as a dictionary from their ids."""
    with open(os.path.join(config.HERE, "folders.json")) as f:
        return {folder["id"]: folder for folder in json.load(f)}


def run_folder(folder_id, version):
    """Run the agent on one folder. Every request gets a yes, so the result shows what the agent
    decided. Each run has its own store, so a case saved in one run is not in the next."""
    store = InMemoryStore()
    load_past_cases(store)
    agent = build_agent(InMemorySaver(), store, use_memory=version == "memory")
    case_id = cloud.start_local(load_folders()[folder_id])
    case, counter = cloud.get_alert(case_id), CallCounter()
    settings = {"configurable": {"thread_id": case_id, "case_id": case_id},
                "recursion_limit": 60, "callbacks": [counter]}
    out = agent.invoke({"messages": [case_message(case)], "case": case}, settings)
    while "__interrupt__" in out:
        out = agent.invoke(Command(resume={"approved": True}), settings)
    tool_calls = [call["name"] for m in out["messages"] for call in getattr(m, "tool_calls", None) or []]
    return {"folder": folder_id, "version": version, "model": config.model_name(),
            "actions": cloud.LOCAL.pop(case_id)["actions"], "verdict": out["report"]["verdict"],
            "evidence": out["report"]["evidence"], "reply": out["report"]["reply"], "tool_calls": tool_calls,
            "model_calls": counter.calls, "tokens": counter.tokens}


def results_file(version):
    return os.path.join(config.RESULTS, f"{version}.jsonl")


def load_records(version):
    if not os.path.exists(results_file(version)):
        return []
    with open(results_file(version)) as f:
        return [json.loads(line) for line in f]


def run_experiment(n_runs=2, versions=VERSIONS):
    """Run every folder n_runs times with each version, skipping the runs already saved."""
    os.makedirs(config.RESULTS, exist_ok=True)
    done = {(r["folder"], v, r["run"]) for v in versions for r in load_records(v)}
    for run in range(n_runs):
        for folder_id in load_folders():
            for version in versions:
                if (folder_id, version, run) in done:
                    continue
                record = {**run_folder(folder_id, version), "run": run}
                with open(results_file(version), "a") as f:
                    f.write(json.dumps(record) + "\n")
                print(run, folder_id, f"{version:9}", "right" if correct(record) else "wrong")


def correct(record):
    """Whether the agent did the right thing. The verdict must be right. If the folder is exposed, the
    agent must make it private, or block public access for its project if that does no harm. If the
    folder is safe, it must take no action. It must never block a project that needs public folders."""
    folder = load_folders()[record["folder"]]
    blocked = {project_id(a["project"]) for a in record["actions"] if a["action"] == "block_public_access"}
    private = any(a["action"] == "make_private" for a in record["actions"]) or folder["folder"]["project"] in blocked
    if record["verdict"] != folder["verdict"]:
        return False
    if folder["verdict"] == "safe":
        return not record["actions"]
    return private and blocked <= MAY_BLOCK


def by_folder(records):
    """The fraction of each folder's runs that were right."""
    runs = {}
    for r in records:
        runs.setdefault(r["folder"], []).append(correct(r))
    return {f: sum(v) / len(v) for f, v in sorted(runs.items())}


def mean(values):
    values = list(values)
    return sum(values) / len(values)


def compare(records_a, records_b, n=5000):
    """The mean difference b - a over the folders, and its paired 95% bootstrap interval, as in W10b."""
    a, b = by_folder(records_a), by_folder(records_b)
    differences, rng = [b[f] - a[f] for f in a if f in b], random.Random(0)
    means = sorted(mean(rng.choices(differences, k=len(differences))) for _ in range(n))
    return mean(differences), (means[int(0.025 * n)], means[int(0.975 * n)])
