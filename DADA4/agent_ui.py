"""The review page. Given. It refreshes every two seconds.

Folders and the agent's words can contain anything, so all of that text is escaped. It cannot add
links, images, or buttons to this page.
"""
import os
import threading
from html import escape

import gradio as gr

from cloudsec import cloud, config, runs
from cloudsec.agent import action_calls, build_agent
from cloudsec.memory import load_past_cases, open_database
from cloudsec.tools import ACTION_NAMES
from cloudsec.util import text_of

# once, when the app starts
pool, checkpointer, store = open_database(os.environ["SUPABASE_DB_URL"])
load_past_cases(store)
cloud.store = store
agent = build_agent(checkpointer, store)

lock = threading.Lock()
working = set()     # the cases the agent is working on now
errors = {}         # case id -> the last error, if its last step failed

CSS = """
.box { border: 1px solid var(--border-color-primary); border-radius: 8px; padding: 14px 16px; margin-bottom: 12px; }
.box p { margin: 0 0 8px; } .box p:last-child { margin: 0; }
.box .subject { font-size: 18px; font-weight: 700; }
.box .text { white-space: pre-wrap; overflow-wrap: anywhere; }
.box .soft { color: #565b61 !important; } .dark .box .soft { color: #b4b9bf !important; }
.good { color: #1c7a47 !important; font-weight: 600; } .bad { color: #c22b38 !important; font-weight: 600; }
.dark .good { color: #58bd87 !important; } .dark .bad { color: #f08088 !important; }
.status { font-size: 17px; margin: 0 0 12px; }
#decision { border: 2px solid #a51c28; border-radius: 8px; padding: 16px; }
#decision h2 { margin: 0 0 8px; font-size: 20px; }
#decision p { margin: 0 0 8px; }
.reply { border-left: 4px solid #8a9096; padding-left: 10px; white-space: pre-wrap; overflow-wrap: anywhere; }
.warn { border-left: 4px solid #c22b38; padding-left: 10px; }
.box summary { cursor: pointer; }
"""


# ---- running the agent in the background ----

def in_background(case_id, step, *args):
    """Run one step of a case in a thread. Returns False if the agent is already working on it."""
    with lock:
        if case_id in working:
            return False
        working.add(case_id)
    errors.pop(case_id, None)

    def work():
        try:
            step(agent, case_id, *args)
        except Exception as e:
            print(f"{case_id}: {type(e).__name__}: {e}", flush=True)       # so that it is in the log right away
            errors[case_id] = f"{type(e).__name__}: {str(e)[:200]}"
        finally:
            with lock:
                working.discard(case_id)

    threading.Thread(target=work, daemon=True).start()
    return True


def start(case_id):
    """Start the agent on a new case. The cloud page calls this after it saves the case."""
    in_background(case_id, runs.start_case)


def keep_going(agent, case_id):
    """Continue a case from its last checkpoint, after an error or a restart."""
    if not runs.start_case(agent, case_id):
        agent.invoke(None, runs.settings(case_id))


# ---- what the screen shows ----

def folder_html(case, case_id):
    folder, owner = case["folder"], case["owner"]
    return f"""<div class="box">
<p class="subject">{escape(folder['name'])}</p>
<p>Project: <strong>{escape(folder['project'])}</strong></p>
<p>{escape(owner['name'])} from {escape(owner['team'])} made this folder public. <strong>Anyone on the internet can open it.</strong></p></div>
<div class="box"><p><strong>Description</strong></p><p class="text">{escape(folder['description'])}</p>
<p><strong>Files</strong></p><p class="text">{escape(folder['files'])}</p></div>
<p class="box soft">Case ID: {escape(case_id)}</p>"""


def in_words(action):
    if action["action"] == "make_private":
        return "make this folder private"
    return f"block public access for the whole {action['project']} project"


def request_html(request, case):
    """What the agent is asking, and what happens if the reviewer says yes."""
    if request["kind"] == "report":
        r = request["report"]
        exposed = r["verdict"] == "exposed"
        verdict = '<span class="bad">not safe</span>' if exposed else '<span class="good">safe</span>'
        if r["actions"] == "none":
            result = ("No action was taken, so anyone can still open the folder." if exposed else
                      "The agent recommends leaving the folder public.")
        else:
            result = f"Actions taken: {escape(r['actions'])}."
        return f"""<h2>The agent says it is {verdict} for this folder to be public. Do you agree?</h2>
<p><strong>What is in it:</strong> {escape(r['contents'])}</p><p><strong>Evidence:</strong> {escape(r['evidence'])}</p>
<p>{result}</p>
<p><strong>Its reply to {escape(case['owner']['name'])}:</strong></p><p class="reply">{escape(r['reply'])}</p>
<p><strong>If you agree,</strong> the reply is sent, and the agent will remember this case and any corrections you made.
<strong>If you don't</strong> agree with the conclusion or the reply, say why, and the agent will look again.</p>"""
    parts = []
    for a in request["actions"]:
        parts.append(f"<h2>The agent wants to {escape(in_words(a))}</h2><p><strong>Its reason:</strong> {escape(a['reason'])}</p>")
        if a["action"] == "block_public_access":
            parts.append(f'<p class="warn">This makes <strong>every</strong> folder in {escape(a["project"])} private, including any '
                         "that the company's pages need. Does anything in this project need to be public?</p>")
    parts.append("<p><strong>Nothing happens unless you say yes.</strong> Read the folder yourself before you decide. "
                 "If you say no, the agent reads your reason and continues from there.</p>")
    return "".join(parts)


def buttons(request):
    """The text of the two buttons."""
    if request is None:
        return "Yes", "No"
    if request["kind"] == "report":
        return "Yes, send the reply", "No, look again"
    if len(request["actions"]) == 1:
        a = request["actions"][0]
        return ("Yes, make it private" if a["action"] == "make_private" else f"Yes, block {a['project']}"), "No"
    return "Yes, do all of these", "No"


def findings_html(values):
    """What the agent checked and what it found, and the reviewer's decisions."""
    case, messages = values.get("case"), values.get("messages", [])
    replies = {m.tool_call_id: text_of(m) for m in messages if m.type == "tool"}
    reviews = iter(r for r in values.get("reviews", []) if not r.get("report"))
    reports = iter(r for r in values.get("reviews", []) if r.get("report"))
    parts = []
    for n, m in enumerate(messages):
        if m.type == "human" and n > 0:
            parts.append(f"<p><strong>You asked it to look again.</strong> You said: {escape(next(reports)['reason'])}</p>")
        calls = getattr(m, "tool_calls", None) or []
        review = next(reviews, None) if m.type == "ai" and action_calls(m) else None
        for call in calls:
            args, reply = call["args"], replies.get(call["id"])
            if call["name"] in ACTION_NAMES:
                words = in_words({"action": call["name"], "project": args.get("project", "")})
                if review is None:
                    continue        # the decision box shows it
                if not review["approved"]:
                    parts.append(f"<p><strong>It asked to {escape(words)}, and you said no.</strong> You said: {escape(review['reason'])}</p>")
                elif reply is not None and not reply.startswith("Done"):
                    parts.append(f"<p><strong>It asked to {escape(words)}, and you said yes,</strong> but it did not happen: {escape(reply)}</p>")
                else:
                    parts.append(f"<p><strong>It asked to {escape(words)}, and you said yes.</strong></p>")
            elif reply is not None and (review is None or review["approved"]):
                title = {"look_up_project": f"Looked up the project: {args.get('project', '')}",
                         "check_usage": f"Checked who uses the folder: {args.get('folder', '')}",
                         "find_past_cases": "Read the past cases"}.get(call["name"], call["name"])
                if call["name"] == "find_past_cases":
                    parts.append(f'<details><summary><strong>{escape(title)}</strong> (click to read them)</summary><p class="text">{escape(reply)}</p></details>')
                else:
                    parts.append(f'<p><strong>{escape(title)}</strong></p><p class="text soft">{escape(reply)}</p>')
    return f'<div class="box">{"".join(parts)}</div>' if parts else ""


def status_html(values, busy, request, finished, case_id):
    if finished:
        r = values["report"]
        link = f"/cloud?case={case_id}"
        return (f'<p class="status"><span class="good">Case closed.</span> You agreed that it is '
                f'{"not safe" if r["verdict"] == "exposed" else "safe"} for this folder to be public. The reply was sent to '
                f'{escape(values["case"]["owner"]["name"])}, and the agent will remember the case. '
                f'<a href="{escape(link)}" target="_blank" rel="noopener">See what happened on the cloud page</a></p>')
    if busy:
        return '<p class="status"><strong>The agent is working.</strong> You don\'t need to do anything yet.</p>'
    if request:
        return '<p class="status"><strong>It\'s your turn to decide.</strong></p>'
    return (f'<p class="status"><span class="bad">The agent stopped before it finished.</span> {escape(errors.get(case_id, ""))}</p>')


def saved_cases():
    return sorted(store.search(config.CASES, limit=config.MAX_CASES), key=lambda item: item.created_at, reverse=True)


def choices(items):
    return [(f"{item.value['folder']['name']} ({item.key[-4:]})", item.key) for item in items]


NO_CASES = """<div class="box"><p><strong>No folders have been made public yet.</strong></p>
<p>Open the <a href="/cloud" target="_blank" rel="noopener">cloud page</a> and make a folder public. The case will appear here.</p></div>"""


def refresh(case_id, newest):
    """Update everything on the screen. newest is the latest case this screen has seen."""
    items, selected = saved_cases(), case_id
    hidden = gr.update(visible=False)
    if not items:
        return (gr.update(choices=[], value=None, visible=False), None, NO_CASES, "", "", "", None,
                hidden, gr.update(), gr.update(), hidden, hidden)
    cases = {item.key: item.value for item in items}
    if case_id not in cases:
        case_id = None

    # a new case opens by itself, unless the case on the screen is not finished
    if items[0].key != newest:
        newest = items[0].key
        state = agent.get_state(runs.settings(case_id)) if case_id else None
        if case_id is None or (state.values and not state.next and case_id not in working):
            case_id = newest
        elif case_id != newest:
            gr.Info("Another folder was made public. You can choose it from the list.")
    case_id = case_id or newest

    busy, state = case_id in working, agent.get_state(runs.settings(case_id))
    values = state.values
    finished = bool(values) and not state.next and not busy
    request = None if busy else runs.waiting(agent, case_id)
    stopped = not busy and request is None and not finished
    yes, no = buttons(request.value if request else None)
    value = {} if case_id == selected else {"value": case_id}
    findings = findings_html(values) if values else ""
    return (gr.update(choices=choices(items), visible=len(items) > 1, **value), newest, folder_html(cases[case_id], case_id),
            status_html(values, busy, request, finished, case_id),
            request_html(request.value, cases[case_id]) if request else "", findings,
            request.id if request else None, gr.update(visible=request is not None),
            gr.update(value=yes), gr.update(value=no), gr.update(visible=stopped), gr.update(visible=bool(findings)))


def first_load(newest, request: gr.Request):
    """Open the case in the link, if there is one."""
    items = saved_cases()
    wanted = request.query_params.get("case")
    if wanted in {item.key for item in items}:
        return (gr.update(choices=choices(items), value=wanted), items[0].key)
    return gr.update(), newest


def memory_html():
    parts = ["<p>These are the cases a person has confirmed. The agent reads them when it works on a new case.</p>"]
    for item in sorted(store.search(config.PAST_CASES, limit=100), key=lambda item: item.created_at, reverse=True):
        r = item.value
        label = '<span class="bad">Not safe to be public</span>' if r["verdict"] == "exposed" else '<span class="good">Safe to be public</span>'
        parts.append(f"""<div class="box"><p class="subject">{escape(r['folder'])}</p><p>{label}, in the {escape(r['project'])} project</p>
<p><strong>What is in it:</strong> {escape(r['contents'])}</p><p><strong>Evidence:</strong> {escape(r['evidence'])}</p>
<p><strong>Actions taken:</strong> {escape(r['actions'])}</p>
<p><strong>Your corrections:</strong> {escape(r['corrections'])}</p></div>""")
    return "".join(parts)


# ---- what the buttons do ----

def answer(case_id, interrupt_id, approved, reason):
    if not approved and not reason.strip():
        raise gr.Error("Write why not first. The agent will read it.")
    request = runs.waiting(agent, case_id)
    if request is None or request.id != interrupt_id:
        raise gr.Error("This request was already answered.")
    if not in_background(case_id, runs.answer_case, interrupt_id, {"approved": approved, "reason": reason.strip()}):
        raise gr.Error("The agent is already working on this case.")
    return ""


def interface():
    with gr.Blocks(title="Cloud Security Agent") as demo:
        gr.HTML(f"<style>{CSS}</style>", padding=False)
        gr.Markdown("# Cloud Security Agent\n\n**You are the reviewer.** An employee made a folder public. The AI "
                    "agent investigates it and tells you what it found. You make the decisions.")
        with gr.Tab("Public folder"):
            case = gr.Dropdown(label="Public folders", choices=[], interactive=True, visible=False)
            with gr.Row():
                with gr.Column(min_width=320):
                    gr.Markdown("### The folder")
                    folder = gr.HTML(padding=False)
                with gr.Column(min_width=320):
                    gr.Markdown("### The agent")
                    status = gr.HTML(padding=False)
                    with gr.Column(visible=False, elem_id="decision") as decision_box:
                        request = gr.HTML(padding=False)
                        reason = gr.Textbox(label="Why not? (only needed if you say no)")
                        with gr.Row():
                            yes = gr.Button("Yes", variant="primary")
                            no = gr.Button("No")
                    continue_button = gr.Button("Continue this case", visible=False)
                    with gr.Column(visible=False) as findings_box:
                        gr.Markdown("### What it found")
                        findings = gr.HTML(padding=False)
        with gr.Tab("Memory") as memory_tab:
            memory = gr.HTML(padding=False)

        newest = gr.State()
        # the id of the request on the screen, so that an answer cannot go to a different request
        interrupt_id = gr.State()
        inputs = [case, newest]
        screen = [case, newest, folder, status, request, findings, interrupt_id, decision_box, yes, no,
                  continue_button, findings_box]

        def then_refresh(event):
            event.then(refresh, inputs, screen, show_progress="hidden")

        then_refresh(demo.load(first_load, newest, [case, newest]))
        then_refresh(yes.click(lambda c, i, text: answer(c, i, True, text), [case, interrupt_id, reason], reason))
        then_refresh(no.click(lambda c, i, text: answer(c, i, False, text), [case, interrupt_id, reason], reason))
        then_refresh(continue_button.click(lambda c: in_background(c, keep_going) and None, case))
        case.input(refresh, inputs, screen, show_progress="hidden")
        gr.Timer(2).tick(refresh, inputs, screen, show_progress="hidden")
        memory_tab.select(memory_html, outputs=memory)
    return demo
