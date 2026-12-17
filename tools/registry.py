# tools/registry.py
# The list of actions FRIDAY's agent may use, and how risky each one is.
# risk "safe"    = runs automatically
# risk "confirm" = needs the user's confirmation first

from tools import file_manager
from tools.media_control import set_volume
from tools.reminders import add_task, list_items
from tools.routines import ROUTINES, run_routine
from tools.script_runner import _find as find_script, run_script
from tools.summarizer import summarize_file, summarize_url
from tools.system_control import ALLOWED_APPS, open_app
from tools.web_search import search_web
from tools.research import research_topic

TOOLS = {
    "open_app": {
        "description": "Open a Mac app from the approved list",
        "params": {"name": "str"},
        "risk": "safe",
        "run": lambda a: open_app(a["name"]),
    },
    "web_search": {
        "description": "Search the internet and answer a question",
        "params": {"query": "str"},
        "risk": "safe",
        "run": lambda a: search_web(a["query"]),
    },
    "research": {
        "description": "Research a topic online and save a report",
        "params": {"topic": "str"},
        "risk": "safe",
        "run": lambda a: research_topic(a["topic"]),
    },
    "summarize_url": {
        "description": "Summarize a public web page",
        "params": {"url": "str"},
        "risk": "safe",
        "run": lambda a: summarize_url(a["url"]),
    },
    "summarize_file": {
        "description": "Summarize a text or PDF file in the workspace",
        "params": {"name": "str"},
        "risk": "safe",
        "run": lambda a: summarize_file(a["name"]),
    },
    "list_files": {
        "description": "List the files in the workspace",
        "params": {},
        "risk": "safe",
        "run": lambda a: file_manager.list_files(),
    },
    "read_file": {
        "description": "Read a text file in the workspace",
        "params": {"name": "str"},
        "risk": "safe",
        "run": lambda a: file_manager.read_file(a["name"]),
    },
    "create_folder": {
        "description": "Create a folder in the workspace",
        "params": {"name": "str"},
        "risk": "safe",
        "run": lambda a: file_manager.create_folder(a["name"]),
    },
    "add_task": {
        "description": "Add an item to the to-do list",
        "params": {"text": "str"},
        "risk": "safe",
        "run": lambda a: add_task(a["text"]),
    },
    "list_tasks": {
        "description": "Read out the pending to-do items",
        "params": {},
        "risk": "safe",
        "run": lambda a: list_items("task"),
    },
    "set_volume": {
        "description": "Set the Mac volume from 0 to 100",
        "params": {"level": "int"},
        "risk": "safe",
        "run": lambda a: set_volume(a["level"]),
    },
    "run_routine": {
        "description": "Run a saved routine: " + ", ".join(sorted(ROUTINES)),
        "params": {"name": "str"},
        "risk": "safe",
        "run": lambda a: run_routine(a["name"]),
    },
    "run_script": {
        "description": "Run a Python script from the scripts folder",
        "params": {"name": "str"},
        "risk": "confirm",
        "run": lambda a: run_script(a["name"]),
    },
}


def describe_tools():
    lines = []
    for name, tool in TOOLS.items():
        params = ", ".join(tool["params"]) or "no arguments"
        lines.append(f"- {name}({params}): {tool['description']}")
    return "\n".join(lines)


def validate_step(step):
    """Return (clean_step, None) or (None, reason)."""
    if not isinstance(step, dict):
        return None, "a step was not an object"

    name = step.get("tool")
    tool = TOOLS.get(name)

    if tool is None:
        return None, f"unknown tool {name}"

    args = step.get("args") or {}

    if not isinstance(args, dict):
        return None, f"bad arguments for {name}"

    clean = {}

    for key, kind in tool["params"].items():
        if key not in args:
            return None, f"{name} is missing {key}"

        value = args[key]

        if kind == "int":
            try:
                value = max(0, min(100, int(value)))
            except (TypeError, ValueError):
                return None, f"{name}: {key} must be a number"
        else:
            value = str(value).strip()
            if not value:
                return None, f"{name}: {key} is empty"

        clean[key] = value

    if name == "summarize_url" and not clean["url"].startswith(
            ("http://", "https://")):
        return None, "summarize_url needs a real web address"

    if name == "run_routine" and clean["name"] not in ROUTINES:
        return None, f"unknown routine {clean['name']}"

    if name == "run_script" and find_script(clean["name"]) is None:
        return None, f"no script named {clean['name']}"

    if name == "open_app" and clean["name"].lower() not in ALLOWED_APPS:
        return None, f"{clean['name']} is not an approved app"

    return {"tool": name, "args": clean}, None