# tools/learning.py
# Study time log per subject. Stored locally in friday_learning.db.

import re
import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path

from tools.safety import log_action

DB_PATH = Path(__file__).resolve().parent.parent / "friday_learning.db"

# Weekly targets in minutes. Edit these to match your own goals.
MAIN_SUBJECTS = ["Python", "Java", "DSA", "AI / ML"]
WEEKLY_TARGET = {"Python": 120, "Java": 120, "DSA": 180, "AI / ML": 120}
DEFAULT_TARGET = 90
MAX_MINUTES = 600

ALIASES = {
    "python": "Python",
    "java": "Java",
    "dsa": "DSA",
    "data structures": "DSA",
    "data structure": "DSA",
    "data structures and algorithms": "DSA",
    "algorithms": "DSA",
    "ai": "AI / ML",
    "ml": "AI / ML",
    "machine learning": "AI / ML",
    "artificial intelligence": "AI / ML",
    "maths": "Maths",
    "math": "Maths",
    "mathematics": "Maths",
    "statistics": "Maths",
    "stats": "Maths",
    "probability": "Maths",
    "dbms": "DBMS",
    "sql": "DBMS",
    "database": "DBMS",
    "databases": "DBMS",
}

NUMBER_WORDS = {
    "half an": 0.5, "a": 1, "an": 1, "one": 1, "two": 2, "three": 3,
    "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
    "ten": 10, "fifteen": 15, "twenty": 20, "thirty": 30, "forty": 40,
    "sixty": 60,
}

AMOUNT = (r"(\d+(?:\.\d+)?|half an|an|a|one|two|three|four|five|six|seven|"
          r"eight|nine|ten|fifteen|twenty|thirty|forty|sixty)")
UNIT = r"(minutes?|mins?|hours?|hrs?)"

LOG_RE = re.compile(
    r"^(?:log|add|record|track)\s+" + AMOUNT + r"\s*" + UNIT +
    r"\s+(?:of\s+|on\s+|for\s+)?(?:study\s+|studying\s+)?(.+)$"
)
SAID_RE = re.compile(
    r"^i\s+(?:studied|practiced|practised|learned|learnt|revised|worked on)\s+"
    r"(.+?)\s+for\s+" + AMOUNT + r"\s*" + UNIT +
    r"(?:\s+(today|yesterday))?$"
)
SUMMARY_RE = re.compile(
    r"^(?:show |read |tell me )?(?:my )?(?:study log|study summary|study time)"
    r"(?: (?:today|this week))?$|^how much did i study(?: today| this week)?$"
)
UNDO_RE = re.compile(r"^(?:undo|remove|delete) (?:the )?last study (?:log|entry)$")


def _connect():
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        "CREATE TABLE IF NOT EXISTS study_log ("
        "id INTEGER PRIMARY KEY AUTOINCREMENT, day TEXT NOT NULL, "
        "subject TEXT NOT NULL, minutes INTEGER NOT NULL, "
        "created_at TEXT NOT NULL)"
    )
    return conn


def _minutes(amount, unit):
    value = float(amount) if amount[0].isdigit() else NUMBER_WORDS[amount]
    if unit.startswith("h"):
        value *= 60
    return int(round(value))


def _subject(raw):
    s = re.sub(r"[^a-z0-9\s/&+]", " ", raw.lower())
    s = " ".join(s.split())
    s = re.sub(r"^(?:my|the)\s+", "", s)

    if s in ALIASES:
        return ALIASES[s]

    for key in sorted(ALIASES, key=len, reverse=True):
        if re.search(r"\b" + re.escape(key) + r"\b", s):
            return ALIASES[key]

    return s.title()[:30] if s else ""


def _fmt(minutes):
    if minutes < 60:
        return f"{minutes} minutes"

    hours, rest = divmod(minutes, 60)
    text = f"{hours} hour" + ("s" if hours != 1 else "")
    return text + (f" {rest} minutes" if rest else "")


def _sum_by_subject(start, end):
    with _connect() as conn:
        rows = conn.execute(
            "SELECT subject, SUM(minutes) FROM study_log "
            "WHERE day >= ? AND day <= ? GROUP BY subject",
            (start.isoformat(), end.isoformat()),
        ).fetchall()
    return {subject: int(total) for subject, total in rows}


def _streak():
    with _connect() as conn:
        days = {row[0] for row in conn.execute(
            "SELECT DISTINCT day FROM study_log").fetchall()}

    cursor = date.today()
    if cursor.isoformat() not in days:
        cursor -= timedelta(days=1)

    count = 0
    while cursor.isoformat() in days:
        count += 1
        cursor -= timedelta(days=1)
    return count


def dashboard():
    today = date.today()
    monday = today - timedelta(days=today.weekday())
    week = _sum_by_subject(monday, today)

    names = list(MAIN_SUBJECTS)
    extra = sorted((s for s in week if s not in names), key=lambda s: -week[s])
    names += extra[:2]

    return {
        "subjects": [
            {"name": n, "minutes": week.get(n, 0),
             "target": WEEKLY_TARGET.get(n, DEFAULT_TARGET)}
            for n in names
        ],
        "today": sum(_sum_by_subject(today, today).values()),
        "week_total": sum(week.values()),
        "streak": _streak(),
    }


def _record(raw, amount, unit, day):
    subject = _subject(raw)
    if not subject:
        return "Sir, which subject was that?"

    minutes = _minutes(amount, unit)
    if minutes < 1 or minutes > MAX_MINUTES:
        return ("Sir, that amount doesn't look right. "
                "I log between 1 minute and 10 hours at a time.")

    with _connect() as conn:
        conn.execute(
            "INSERT INTO study_log (day, subject, minutes, created_at) "
            "VALUES (?, ?, ?, ?)",
            (day.isoformat(), subject, minutes, datetime.now().isoformat()),
        )

    log_action("study_log", subject, f"{minutes} min")
    total = sum(_sum_by_subject(day, day).values())
    when = "today" if day == date.today() else "that day"
    return (f"Logged {_fmt(minutes)} of {subject}, sir. "
            f"That makes {_fmt(total)} of study logged {when}.")


def _summary(scope):
    today = date.today()
    start = today if scope == "today" else today - timedelta(days=today.weekday())
    label = "today" if scope == "today" else "this week"
    totals = _sum_by_subject(start, today)

    if not totals:
        return (f"Sir, you haven't logged any study time {label}. "
                "Say, log 30 minutes of Python.")

    parts = [f"{s}, {_fmt(m)}" for s, m in
             sorted(totals.items(), key=lambda item: -item[1])]
    text = f"Sir, {label} you logged {_fmt(sum(totals.values()))}: " + "; ".join(parts) + "."

    streak = _streak()
    if streak > 0:
        text += f" Your study streak is {streak} day" + ("s." if streak != 1 else ".")
    return text


def _undo():
    with _connect() as conn:
        row = conn.execute(
            "SELECT id, subject, minutes FROM study_log "
            "ORDER BY id DESC LIMIT 1").fetchone()
        if row is None:
            return "Sir, there is nothing to undo."
        conn.execute("DELETE FROM study_log WHERE id = ?", (row[0],))

    log_action("study_log_undo", row[1], f"{row[2]} min")
    return f"Removed the last entry: {_fmt(row[2])} of {row[1]}, sir."


def _split_day(raw):
    raw = raw.strip()
    if raw.endswith(" yesterday"):
        return raw[:-10].strip(), date.today() - timedelta(days=1)
    if raw.endswith(" today"):
        return raw[:-6].strip(), date.today()
    return raw, date.today()


def handle_learning_command(text, plain):
    if UNDO_RE.match(plain):
        return _undo()

    if SUMMARY_RE.match(plain):
        return _summary("week" if "week" in plain else "today")

    t = " ".join(text.lower().split()).rstrip(".!?")

    match = LOG_RE.match(t)
    if match:
        amount, unit, raw = match.groups()
        raw, day = _split_day(raw)
        return _record(raw, amount, unit, day)

    match = SAID_RE.match(t)
    if match:
        raw, amount, unit, word = match.groups()
        day = date.today() - timedelta(days=1) if word == "yesterday" else date.today()
        return _record(raw, amount, unit, day)

    return None