# overview_data.py
# Read-only data for the Study Hub panels, plus the dashboard Listen button.

import sqlite3
import threading
from datetime import datetime
from pathlib import Path

import system_data
from tools.learning import dashboard as learning_dashboard
from tools.file_manager import WORKSPACE

ROOT = Path(__file__).resolve().parent
LOG_FILE = ROOT / "logs" / "actions.log"
MEMORY_DB = ROOT / "friday_memory.db"
NOTES = WORKSPACE / "notes"
NOTE_TYPES = {".pdf", ".txt", ".md"}


def recent_activity(limit=8):
    if not LOG_FILE.exists():
        return []

    try:
        lines = LOG_FILE.read_text(errors="replace").splitlines()[-80:]
    except OSError:
        return []

    items = []
    for line in reversed(lines):
        parts = [p.strip() for p in line.split(" | ", 3)]
        if len(parts) != 4:
            continue

        stamp, action, detail, result = parts
        try:
            when = datetime.fromisoformat(stamp).strftime("%H:%M")
        except ValueError:
            continue

        items.append({
            "time": when,
            "action": action,
            "detail": detail[:60],
            "result": result[:40],
        })

        if len(items) >= limit:
            break

    return items


def notes_files():
    if not NOTES.exists():
        return []

    names = sorted(
        p.name for p in NOTES.iterdir()
        if p.is_file() and p.suffix.lower() in NOTE_TYPES
    )
    return names[:12]


def memories(limit=30):
    if not MEMORY_DB.exists():
        return []

    try:
        conn = sqlite3.connect(MEMORY_DB.as_uri() + "?mode=ro", uri=True)
        try:
            rows = conn.execute(
                "SELECT content FROM memories ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        finally:
            conn.close()
    except sqlite3.Error:
        return []

    return [row[0] for row in rows]


def overview():
    return {
        "activity": recent_activity(),
        "docs": notes_files(),
        "memories": memories(),
        "learning": learning_dashboard(),
    }


def listen_now(seconds=6):
    """Acts like holding the push-to-talk key for a few seconds."""
    ptt = system_data._ptt()

    if ptt is None or not ptt.enabled:
        return False

    ptt.held.set()
    timer = threading.Timer(seconds, ptt.held.clear)
    timer.daemon = True
    timer.start()
    return True