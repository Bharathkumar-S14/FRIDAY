# tools/system_control.py
# Mac control. Only allowlisted apps can be opened. No shell is used.

import subprocess

from tools.safety import log_action

# Spoken name -> real macOS app name. Add more here to allow them.
ALLOWED_APPS = {
    "safari": "Safari",
    "terminal": "Terminal",
    "notes": "Notes",
    "calendar": "Calendar",
    "reminders": "Reminders",
    "music": "Music",
    "messages": "Messages",
    "mail": "Mail",
    "maps": "Maps",
    "photos": "Photos",
    "finder": "Finder",
    "calculator": "Calculator",
    "system settings": "System Settings",
    "settings": "System Settings",
    "visual studio code": "Visual Studio Code",
    "vs code": "Visual Studio Code",
    "vscode": "Visual Studio Code",
    "code": "Visual Studio Code",
}


def open_app(spoken_name):
    key = spoken_name.strip().lower()
    app = ALLOWED_APPS.get(key)

    if app is None:
        log_action("open_app", spoken_name, "blocked: not on allowlist")
        return f"Sir, {spoken_name} is not on my approved apps list."

    result = subprocess.run(
        ["open", "-a", app], capture_output=True, check=False
    )

    if result.returncode != 0:
        log_action("open_app", app, "failed: not installed")
        return f"Sir, I couldn't open {app}. It may not be installed."

    log_action("open_app", app, "ok")
    return f"Opening {app}, sir."


def list_apps():
    names = sorted(set(ALLOWED_APPS.values()))
    return "Sir, I can open: " + ", ".join(names) + "."
