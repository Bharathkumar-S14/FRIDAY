# tools/router.py
# Decides whether a message is a tool command. Returns a reply or None.

import re

from tools.system_control import open_app, list_apps


def handle_tool_command(user_text):
    text = re.sub(r"[^a-z0-9\s]", " ", user_text.lower())
    words = [
        w for w in text.split()
        if w not in ("friday", "okay", "please", "hey")
    ]
    text = " ".join(words)

    if text in ("what apps can you open", "list apps"):
        return list_apps()

    match = re.match(
        r"^(?:open|launch|start)\s+(?:the\s+)?(.+?)(?:\s+app)?$", text
    )
    if match:
        return open_app(match.group(1))

    return None
