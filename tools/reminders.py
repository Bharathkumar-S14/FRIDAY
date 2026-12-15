# tools/reminders.py
# Reminders and tasks, stored in a local SQLite file.

import re
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

from tools.safety import log_action

DB_PATH = Path(__file__).resolve().parent.parent / "friday_tasks.db"

NUMBER_WORDS = {
    "a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4,
    "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "fifteen": 15, "twenty": 20, "thirty": 30, "forty": 40, "sixty": 60,
}


def _connect():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            kind TEXT NOT NULL,
            text TEXT NOT NULL,
            due_at TEXT,
            done INTEGER NOT NULL DEFAULT 0,
            notified INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        )
    """)
    return conn


def _to_int(word):
    word = word.lower()
    return int(word) if word.isdigit() else NUMBER_WORDS.get(word)


def _format_due(due):
    hour = due.hour % 12 or 12
    ampm = "AM" if due.hour < 12 else "PM"
    today = datetime.now().date()

    if due.date() == today:
        day = "today"
    elif due.date() == today + timedelta(days=1):
        day = "tomorrow"
    else:
        day = f"{due.strftime('%b')} {due.day}"

    return f"{hour}:{due.minute:02d} {ampm} {day}"


def parse_when(text, now):
    """Find a time in the text. Returns (datetime, leftover text) or None."""
    text = re.sub(r"\b([ap])\.m\.?", r"\1m", text, flags=re.IGNORECASE)

    match = re.search(
        r"\bin\s+(\d+|a|an|one|two|three|four|five|six|seven|eight|nine|"
        r"ten|fifteen|twenty|thirty|forty|sixty)\s+"
        r"(second|minute|hour)s?\b",
        text, re.IGNORECASE
    )
    if match:
        amount = _to_int(match.group(1))
        unit = match.group(2).lower()
        delta = timedelta(**{unit + "s": amount})
        leftover = text[:match.start()] + " " + text[match.end():]
        return now + delta, leftover

    match = re.search(
        r"\b(tomorrow\s+)?at\s+(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\b",
        text, re.IGNORECASE
    )
    if match:
        hour = int(match.group(2))
        minute = int(match.group(3) or 0)
        ampm = (match.group(4) or "").lower()

        if ampm == "pm" and hour < 12:
            hour += 12
        elif ampm == "am" and hour == 12:
            hour = 0
        elif not ampm and hour <= 12:
            return None  # ambiguous: needs am or pm

        if hour > 23 or minute > 59:
            return None

        due = now.replace(hour=hour, minute=minute, second=0, microsecond=0)

        if match.group(1):
            due += timedelta(days=1)
        elif due <= now:
            due += timedelta(days=1)

        leftover = text[:match.start()] + " " + text[match.end():]
        return due, leftover

    return None


def _clean_task(text):
    text = " ".join(text.split()).strip(" ,.")
    return re.sub(r"^(?:to|that|about)\s+", "", text, flags=re.IGNORECASE)


def add_reminder(text, due):
    with _connect() as conn:
        conn.execute(
            "INSERT INTO items (kind, text, due_at, created_at) "
            "VALUES ('reminder', ?, ?, ?)",
            (text, due.isoformat(), datetime.now().isoformat()),
        )
    log_action("add_reminder", text, due.isoformat())
    return f"Understood, sir. I'll remind you to {text} at {_format_due(due)}."


def add_task(text):
    with _connect() as conn:
        conn.execute(
            "INSERT INTO items (kind, text, created_at) "
            "VALUES ('task', ?, ?)",
            (text, datetime.now().isoformat()),
        )
    log_action("add_task", text, "ok")
    return f"Task added, sir: {text}."


def list_items(kind):
    with _connect() as conn:
        rows = conn.execute(
            "SELECT id, text, due_at FROM items "
            "WHERE kind = ? AND done = 0 "
            "ORDER BY COALESCE(due_at, created_at)",
            (kind,),
        ).fetchall()

    if not rows:
        return f"Sir, you have no pending {kind}s."

    parts = []
    for item_id, text, due_at in rows[:15]:
        when = f" at {_format_due(datetime.fromisoformat(due_at))}" if due_at else ""
        parts.append(f"number {item_id}: {text}{when}")

    return f"Sir, your {kind}s: " + "; ".join(parts) + "."


def complete_task(item_id):
    with _connect() as conn:
        cursor = conn.execute(
            "UPDATE items SET done = 1 "
            "WHERE id = ? AND kind = 'task' AND done = 0",
            (item_id,),
        )
    log_action("complete_task", str(item_id), f"rows={cursor.rowcount}")
    if cursor.rowcount:
        return "Marked as done, sir."
    return "Sir, I couldn't find that task."


def remove_item(kind, item_id):
    with _connect() as conn:
        cursor = conn.execute(
            "DELETE FROM items WHERE id = ? AND kind = ?",
            (item_id, kind),
        )
    log_action("remove_item", f"{kind} {item_id}", f"rows={cursor.rowcount}")
    if cursor.rowcount:
        return f"Removed that {kind}, sir."
    return f"Sir, I couldn't find that {kind}."


def due_reminders():
    """Reminders that are due now. Marks them as notified."""
    now = datetime.now().isoformat()

    with _connect() as conn:
        rows = conn.execute(
            "SELECT id, text FROM items WHERE kind = 'reminder' "
            "AND done = 0 AND notified = 0 AND due_at <= ?",
            (now,),
        ).fetchall()

        for item_id, _ in rows:
            conn.execute(
                "UPDATE items SET notified = 1, done = 1 WHERE id = ?",
                (item_id,),
            )

    return [text for _, text in rows]


def handle_reminder_command(text):
    plain = re.sub(r"[^a-z0-9\s]", " ", text.lower())
    plain = " ".join(plain.split())

    if plain in ("list reminders", "show reminders", "my reminders",
                 "what are my reminders", "show my reminders"):
        return list_items("reminder")

    if plain in ("list tasks", "show tasks", "my tasks", "show my tasks",
                 "what are my tasks", "to do list", "show my to do list"):
        return list_items("task")

    match = re.match(r"^(?:add|create)\s+(?:a\s+)?task\s+(?:to\s+)?(.+)$",
                     text, re.IGNORECASE)
    if match:
        task = _clean_task(match.group(1))
        return add_task(task) if task else "Sir, what is the task?"

    match = re.match(
        r"^(?:complete|finish|done with|mark)\s+task\s+(?:number\s+)?(\w+)"
        r"(?:\s+(?:as\s+)?done)?$", text, re.IGNORECASE)
    if match:
        number = _to_int(match.group(1))
        return complete_task(number) if number else "Sir, which task number?"

    match = re.match(
        r"^(?:remove|cancel|delete)\s+(reminder|task)\s+(?:number\s+)?(\w+)$",
        text, re.IGNORECASE)
    if match:
        number = _to_int(match.group(2))
        if number is None:
            return "Sir, which number?"
        return remove_item(match.group(1).lower(), number)

    match = re.match(r"^remind me\s+(.+)$", text, re.IGNORECASE)
    if match:
        parsed = parse_when(match.group(1), datetime.now())

        if parsed is None:
            return ("Sir, I need a time. Try: remind me to call mom "
                    "at 5 pm, or in 10 minutes.")

        due, leftover = parsed
        task = _clean_task(leftover)

        if not task:
            return "Sir, what should I remind you about?"

        return add_reminder(task, due)

    return None