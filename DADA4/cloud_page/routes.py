"""The cloud page, where someone makes a folder public. Given. The page itself does not call a model.

It is part of your app. When someone makes a folder public, it saves the case in your Supabase project
and starts your agent. Nothing is really stored in a cloud or shared.
"""
import os
import re

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

import agent_ui
from cloud_page.samples import SAMPLES
from cloudsec import cloud, config
from cloudsec.company import PAGES, PROJECTS, USAGE

HERE = os.path.dirname(os.path.abspath(__file__))
router = APIRouter(prefix="/cloud")


class Folder(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    project: str = Field(min_length=1, max_length=30)
    description: str = Field(min_length=1, max_length=500)
    files: str = Field(min_length=1, max_length=2000)


class NewCase(BaseModel):
    sample: str | None = Field(default=None, max_length=20)
    folder: Folder | None = None


def check_folder(folder):
    """A new folder in a project that exists, with only made-up .example addresses and links."""
    if folder.project not in PROJECTS:
        raise HTTPException(400, "Choose one of the projects.")
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", folder.name):
        raise HTTPException(400, "Use lowercase letters, numbers, and hyphens in the folder's name, such as spring-photos")
    if folder.name in USAGE:
        raise HTTPException(400, "Husky Tech already has a folder with this name. Choose another name.")
    text = folder.description + " " + folder.files
    addresses = re.findall(r"(?:https?://|www\.|@)([^\s/:?#<>\"')]+)", text, re.I)
    addresses += re.findall(r"\b(?:[a-z0-9-]+\.)+(?:com|net|org|edu|gov|io|co|info|biz|us|uk)\b", text, re.I)
    if any(not a.lower().rstrip(".,;!").endswith(".example") for a in addresses):
        raise HTTPException(400, "Links and addresses must end in .example, such as alma@mailbox.example")


def load(case_id):
    case = cloud.load(case_id)
    if case is None:
        raise HTTPException(404, "There is no case with this id.")
    return case


@router.get("")
@router.get("/")
def page():
    return FileResponse(os.path.join(HERE, "page.html"))


@router.get("/start")
def start_info():
    """What the page needs to start. The answers stay on the server."""
    return {"projects": list(PROJECTS),
            "samples": [{"id": k, "title": s["title"], "folder": s["folder"]} for k, s in SAMPLES.items()]}


@router.post("/cases", status_code=201)
def new_case(new: NewCase):
    """Save the case, and start the agent on it in the background."""
    if new.sample:
        if new.sample not in SAMPLES:
            raise HTTPException(404, "There is no sample with this id.")
        folder, owner = SAMPLES[new.sample]["folder"], SAMPLES[new.sample]["owner"]
    elif new.folder:
        check_folder(new.folder)
        folder, owner = new.folder.model_dump(), {"name": "Alex Morgan", "team": "Operations"}
    else:
        raise HTTPException(400, "Choose a folder, or make your own.")
    case_id = cloud.create(folder, owner, new.sample)
    if case_id is None:
        raise HTTPException(409, f"This app already has {config.MAX_CASES} cases, which is the limit. "
                                 "The limit is MAX_CASES in cloudsec/config.py.")
    agent_ui.start(case_id)
    return {"case_id": case_id}


@router.get("/cases/{case_id}")
def status(case_id: str):
    """What the page shows."""
    case = load(case_id)
    pages = [{**p, "broken": p["project"] in case["blocked"] or (case["private"] and p["folder"] == case["folder"]["name"])}
             for p in PAGES]
    return {**{k: case[k] for k in ("folder", "owner", "reply", "private", "blocked")},
            "pages": pages, "has_answer": case["sample"] is not None}


@router.get("/cases/{case_id}/answer")
def answer(case_id: str):
    case = load(case_id)
    if case["sample"] is None:
        raise HTTPException(404, "You made this folder, so only you know the answer.")
    return SAMPLES[case["sample"]]["answer"]
