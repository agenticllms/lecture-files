"""The agent's tools. The first two look things up, and the last two need approval."""
from langchain.tools import ToolRuntime, tool

from cloudsec import cloud
from cloudsec.company import find_project, find_usage


def case_id_of(runtime):
    """The app puts the case id in the config, so the model cannot choose another case."""
    return runtime.config["configurable"]["case_id"]


@tool
def look_up_project(project: str) -> str:
    """Look up Husky Tech's record of a project: what it is for, who owns it, and what can be public."""
    return find_project(project)


@tool
def check_usage(folder: str) -> str:
    """Check who has opened a folder, and whether any of the company's pages use it."""
    return find_usage(folder)


@tool
def make_private(reason: str, runtime: ToolRuntime) -> str:
    """Make the folder in this case private. reason: the evidence, in one or two plain sentences."""
    return cloud.act(case_id_of(runtime), "make_private")


@tool
def block_public_access(project: str, reason: str, runtime: ToolRuntime) -> str:
    """Make every folder in a project private, and stop any of them from being made public again. reason:
    the evidence, in one or two plain sentences."""
    return cloud.act(case_id_of(runtime), "block_public_access", project=project)


READ_TOOLS = [look_up_project, check_usage]
ACTION_TOOLS = [make_private, block_public_access]
ACTION_NAMES = {t.name for t in ACTION_TOOLS}
