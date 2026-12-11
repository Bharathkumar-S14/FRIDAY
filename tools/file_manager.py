# tools/file_manager.py
# File tools. Everything is limited to the workspace folder.
# Deleting moves items to .trash instead of erasing them.

import shutil
from datetime import datetime
from pathlib import Path

from tools.safety import log_action

WORKSPACE = Path.home() / "FRIDAY_workspace"
TRASH = WORKSPACE / ".trash"
READABLE = {".txt", ".md", ".py", ".csv", ".json"}
MAX_READ_CHARS = 1500
MAX_FILE_BYTES = 200000


def _safe(name, allow_root=False):
    """Return a path inside the workspace, or None if it escapes."""
    WORKSPACE.mkdir(exist_ok=True)
    root = WORKSPACE.resolve()

    if not name:
        return root if allow_root else None

    candidate = (WORKSPACE / name.lstrip("/")).resolve()

    if candidate == root:
        return root if allow_root else None

    if root not in candidate.parents:
        return None

    if candidate == TRASH.resolve() or TRASH.resolve() in candidate.parents:
        return None

    return candidate


def list_files(folder=""):
    target = _safe(folder, allow_root=True)

    if target is None or not target.is_dir():
        log_action("list_files", folder, "refused or not found")
        return "Sir, I couldn't find that folder in my workspace."

    items = sorted(
        p for p in target.iterdir() if not p.name.startswith(".")
    )

    if not items:
        log_action("list_files", folder, "empty")
        return "Sir, that folder is empty."

    names = [p.name + ("/" if p.is_dir() else "") for p in items[:30]]
    log_action("list_files", folder, f"{len(items)} items")
    return "Sir, I found: " + ", ".join(names) + "."


def create_folder(name):
    target = _safe(name)

    if target is None:
        log_action("create_folder", name, "refused: outside workspace")
        return "Sir, I can only create folders inside my workspace."

    if target.exists():
        return "Sir, that folder already exists."

    target.mkdir(parents=True)
    log_action("create_folder", name, "ok")
    return f"Folder {name} created, sir."


def read_file(name):
    target = _safe(name)

    if target is None or not target.is_file():
        log_action("read_file", name, "refused or not found")
        return "Sir, I couldn't find that file in my workspace."

    if target.suffix.lower() not in READABLE:
        log_action("read_file", name, "refused: file type")
        return "Sir, I can only read text, markdown, Python, CSV and JSON files."

    if target.stat().st_size > MAX_FILE_BYTES:
        log_action("read_file", name, "refused: too large")
        return "Sir, that file is too large for me to read aloud."

    text = target.read_text(errors="replace")[:MAX_READ_CHARS]
    log_action("read_file", name, "ok")
    return f"Sir, here is {name}: {text}"


def prepare_delete(name):
    target = _safe(name)

    if target is None or not target.exists():
        log_action("delete", name, "refused or not found")
        return False, "Sir, I couldn't find that in my workspace."

    return True, (
        f"Sir, you want me to delete {name}. "
        "Say confirm to proceed, or cancel."
    )


def delete_item(name):
    target = _safe(name)

    if target is None or not target.exists():
        log_action("delete", name, "refused or not found")
        return "Sir, I couldn't find that in my workspace."

    TRASH.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    destination = TRASH / f"{stamp}_{target.name}"
    shutil.move(str(target), str(destination))
    log_action("delete", name, f"moved to trash as {destination.name}")
    return f"Done, sir. I moved {name} to the workspace trash."
