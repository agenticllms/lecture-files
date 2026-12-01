"""The company's pretend cloud storage. Given.

Each case has one folder that someone made public, and its own copy of the company, so one case does not
affect another. Cases from the app are saved in the store, in your Supabase project. Cases from the
notebooks are only in this Python process, and their ids start with "local-".
"""
import secrets
import threading
import uuid

from cloudsec import config
from cloudsec.company import PROJECTS, project_id

LOCAL = {}      # case id -> the alert, the actions taken, and the reply
store = None    # the app sets this when it starts
lock = threading.Lock()


def start_local(alert):
    """Start a case in this process and return its id. alert has the folder and who made it public."""
    case_id = f"local-{uuid.uuid4().hex[:8]}"
    LOCAL[case_id] = {"alert": {k: alert[k] for k in ("folder", "owner")}, "actions": [], "reply": ""}
    return case_id


def create(folder, owner, sample=None):
    """Save a new case and return its id, or None if the app already has config.MAX_CASES cases."""
    with lock:
        if len(store.search(config.CASES, limit=config.MAX_CASES)) >= config.MAX_CASES:
            return None
        case_id = f"case-{secrets.token_hex(8)}"
        store.put(config.CASES, case_id, {"folder": folder, "owner": owner, "sample": sample,
                                          "private": False, "blocked": [], "reply": ""})
    return case_id


def load(case_id):
    """A case from the app, or None if there is no case with this id."""
    item = store.get(config.CASES, case_id)
    return item.value if item else None


def update(case_id, **changes):
    """Change some of a case's values, and leave the others as they are."""
    with lock:
        store.put(config.CASES, case_id, {**load(case_id), **changes})


def get_alert(case_id):
    """The folder, and the employee who made it public."""
    if case_id in LOCAL:
        return LOCAL[case_id]["alert"]
    case = load(case_id)
    return {"folder": case["folder"], "owner": case["owner"]}


def act(case_id, action, **args):
    """Take an action and return what was done. The actions are make_private and block_public_access."""
    if case_id in LOCAL:
        LOCAL[case_id]["actions"].append({"action": action, **args})
        return f"Done: {action} {args.get('project', '')}".strip() + "."
    case = load(case_id)
    if action == "make_private":
        update(case_id, private=True)
        return f"Done: {case['folder']['name']} is now private."
    name = project_id(args["project"])
    if name not in PROJECTS:
        return f"Nothing was done. There is no project with this name. The projects are {', '.join(PROJECTS)}."
    changes = {"blocked": sorted({*case["blocked"], name})}
    if name == case["folder"]["project"]:
        changes["private"] = True
    update(case_id, **changes)
    return f"Done: every folder in {name} is now private, and no folder in it can be made public."


def send_reply(case_id, text):
    """Send the reply to the employee who made the folder public."""
    if case_id in LOCAL:
        LOCAL[case_id]["reply"] = text
        return
    update(case_id, reply=text)
