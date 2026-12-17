# brain/modes.py
# Specialized answer styles. A mode changes how FRIDAY answers in chat only.
# Tools and safety rules are the same in every mode.

import re

MODES = {
    "normal": "",
    "coder": (
        "Coder mode: you are a practical programming mentor. Give short, "
        "correct code and explain it briefly, in plain language suitable "
        "for a beginner. Name the exact file where code goes. If you are "
        "not sure, say so instead of guessing."
    ),
    "researcher": (
        "Researcher mode: answer carefully and neutrally. Separate what is "
        "well established from what is uncertain, and say plainly when you "
        "do not know. Suggest using the research command for sourced "
        "reports. Never invent facts or sources."
    ),
    "planner": (
        "Planner mode: turn the request into a clear plan with numbered "
        "steps, priorities and realistic time estimates. Keep it short and "
        "ask at most one clarifying question. Use only the facts the user or the project notes provide. Never assume progress that was not stated, and say when you lack information."
    ),
}

_current = "normal"


def current_mode():
    return _current


def mode_prompt():
    return MODES[_current]


def handle_mode_command(plain):
    global _current

    if plain in ("what mode are you in", "which mode are you in",
                 "current mode", "what mode is this"):
        return f"Sir, I'm in {_current} mode."

    if plain in ("list modes", "show modes", "what modes do you have"):
        return "Sir, my modes are: " + ", ".join(MODES) + "."

    match = re.match(
        r"^(?:switch\s+to|change\s+to|go\s+to|enter|activate)?\s*"
        r"(normal|coder|researcher|planner)\s+mode$",
        plain,
    )

    if match:
        _current = match.group(1)
        return f"Switched to {_current} mode, sir."

    return None