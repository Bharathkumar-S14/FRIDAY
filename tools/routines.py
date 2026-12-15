# tools/routines.py
# Named routines: a chain of safe steps. Edit ROUTINES to add your own.

import re

from tools.media_control import set_volume
from tools.reminders import list_items
from tools.safety import log_action
from tools.system_control import open_app

# Step types: ("open", app name), ("volume", 0-100), ("tasks",), ("reminders",)
ROUTINES = {
    "work mode": [
        ("open", "Visual Studio Code"),
        ("open", "Terminal"),
        ("volume", 30),
        ("tasks",),
    ],
    "study mode": [
        ("open", "Notes"),
        ("open", "Safari"),
        ("volume", 20),
        ("tasks",),
    ],
    "good morning": [
        ("open", "Calendar"),
        ("volume", 40),
        ("reminders",),
        ("tasks",),
    ],
}


def list_routines():
    return "Sir, my routines are: " + ", ".join(sorted(ROUTINES)) + "."


def run_routine(name):
    steps = ROUTINES[name]
    replies = [f"Running {name}, sir."]

    for step in steps:
        kind = step[0]

        if kind == "open":
            replies.append(open_app(step[1]))
        elif kind == "volume":
            replies.append(set_volume(step[1]))
        elif kind == "tasks":
            replies.append(list_items("task"))
        elif kind == "reminders":
            replies.append(list_items("reminder"))

    log_action("routine", name, f"{len(steps)} steps")
    return " ".join(replies)


def handle_routine_command(plain):
    if plain in ("list routines", "show routines", "what routines do you have"):
        return list_routines()

    match = re.match(
        r"^(?:run|start|activate|begin)\s+(?:the\s+)?(?:routine\s+)?(.+?)"
        r"(?:\s+routine)?$",
        plain,
    )

    if match and match.group(1) in ROUTINES:
        return run_routine(match.group(1))

    if plain in ROUTINES:
        return run_routine(plain)

    return None