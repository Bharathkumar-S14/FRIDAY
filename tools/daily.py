# tools/daily.py
# Daily planner for a student: timetable, nightly "plan tomorrow" session,
# today's plan and timed alerts. Stored locally in friday_planner.db.

import re
import sqlite3
import time
from datetime import datetime, timedelta, time as dtime
from pathlib import Path

from tools.projects import _load, _names
from tools.reminders import _to_int, add_reminder, list_items
from tools.safety import log_action

DB_PATH = Path(__file__).resolve().parent.parent / "friday_planner.db"

DAY_NAMES = ["monday", "tuesday", "wednesday", "thursday",
             "friday", "saturday", "sunday"]
SHORT_DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
DEFAULTS = {"night_time": "22:00", "morning_time": "07:30"}
LATE_MINUTES = 10
SESSION_TIMEOUT = 600
MAX_ITEMS = 15
MAX_SLOTS = 60

WEEKDAYS = "0,1,2,3,4"
TEMPLATE = [
    (WEEKDAYS, "06:45", "07:15", "Exercise or a walk"),
    (WEEKDAYS, "18:30", "19:30", "Coding practice: Python and DSA"),
    (WEEKDAYS, "19:30", "20:15", "Dinner and a break"),
    (WEEKDAYS, "20:15", "21:45",
     "Study: DBMS, maths, ML basics and assignments"),
    (WEEKDAYS, "22:45", "23:00", "Wind down: phone away, sleep by eleven"),
    ("5", "10:00", "12:00", "FRIDAY project work"),
    ("5", "15:00", "16:30", "Revise this week's subjects"),
    ("6", "10:00", "11:30", "Placement prep: aptitude and DSA"),
    ("6", "17:00", "17:30",
     "Weekly review: plan the week, update GitHub and LinkedIn"),
]

DONE_WORDS = {"done", "that s all", "thats all", "that is all", "finished",
              "finish", "i am done", "i m done", "im done", "save it",
              "save plan"}
CANCEL_WORDS = {"cancel", "never mind", "nevermind", "stop planning",
                "discard"}

TIME = r"\d{1,2}(?::\d{2})?\s*(?:am|pm)?"
ADD_SLOT_RE = re.compile(
    r"^add\s+(?:to\s+)?(?:the\s+|my\s+)?timetable\s*[:,]?\s*(.+?)\s+"
    r"(?:from\s+)?(" + TIME + r")\s*(?:to|till|until|-)\s*(" + TIME
    + r")\s+(.+)$",
    re.IGNORECASE,
)
PREFIX = r"(?:what s|what is|tell me|show me|show|give me|read)"
TODAY_RE = re.compile(
    r"^(?:" + PREFIX + r"\s+)?(?:my\s+|the\s+)?(?:today s|todays|today)"
    r"\s+(?:plan|work|schedule|agenda)$"
    r"|^(?:" + PREFIX + r"\s+)?(?:my\s+)?(?:plan|work|schedule|agenda)"
    r"\s+(?:for\s+)?today$"
    r"|^what do i have today$|^what should i do today$"
)
TOMORROW_RE = re.compile(
    r"^" + PREFIX + r"\s+(?:my\s+|the\s+)?(?:plan|work|schedule|agenda)"
    r"\s+(?:for\s+)?tomorrow$"
    r"|^" + PREFIX + r"\s+(?:my\s+)?(?:tomorrow s|tomorrows)\s+"
    r"(?:plan|work|schedule|agenda)$"
)
TIMETABLE_RE = re.compile(
    r"^(?:(?:show|read|what s|what is|tell me)\s+)?(?:my\s+|the\s+)?"
    r"(?:today s\s+|todays\s+)?timetable(?:\s+for\s+today)?$"
)

_session = {"active": False, "items": [], "last": 0.0}


# ---------- helpers ----------

def _connect():
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        "CREATE TABLE IF NOT EXISTS timetable ("
        "id INTEGER PRIMARY KEY AUTOINCREMENT, days TEXT NOT NULL, "
        "start TEXT NOT NULL, end TEXT NOT NULL, title TEXT NOT NULL)")
    conn.execute(
        "CREATE TABLE IF NOT EXISTS day_plan ("
        "id INTEGER PRIMARY KEY AUTOINCREMENT, plan_date TEXT NOT NULL, "
        "text TEXT NOT NULL, at TEXT, done INTEGER NOT NULL DEFAULT 0)")
    conn.execute(
        "CREATE TABLE IF NOT EXISTS settings ("
        "key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    conn.execute(
        "CREATE TABLE IF NOT EXISTS fired ("
        "day TEXT NOT NULL, key TEXT NOT NULL, PRIMARY KEY (day, key))")
    return conn


def _get(conn, key):
    row = conn.execute(
        "SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    return row[0] if row else DEFAULTS[key]


def _set(key, value):
    with _connect() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)",
            (key, value))


def _clock(text):
    """'7 pm' or '19:30' -> 'HH:MM'. None if unclear (needs am/pm)."""
    text = text.lower().replace(".", "").strip()
    match = re.match(r"^(\d{1,2})(?::(\d{2}))?\s*(am|pm)?$", text)
    if not match:
        return None
    hour = int(match.group(1))
    minute = int(match.group(2) or 0)
    suffix = match.group(3)
    if minute > 59:
        return None
    if suffix:
        if not 1 <= hour <= 12:
            return None
        if suffix == "pm" and hour < 12:
            hour += 12
        elif suffix == "am" and hour == 12:
            hour = 0
    elif match.group(2) is None or hour <= 12:
        return None
    if hour > 23:
        return None
    return f"{hour:02d}:{minute:02d}"


def _fmt(hhmm):
    hour, minute = map(int, hhmm.split(":"))
    return f"{hour % 12 or 12}:{minute:02d} {'AM' if hour < 12 else 'PM'}"


def _parse_days(text):
    low = text.lower()
    if re.search(r"\b(?:every\s?day|daily|all days)\b", low):
        return list(range(7))
    days = set()
    if "weekday" in low:
        days.update(range(5))
    if "weekend" in low:
        days.update((5, 6))
    for number, name in enumerate(DAY_NAMES):
        if re.search(r"\b" + name + r"s?\b", low):
            days.add(number)
    return sorted(days)


def _days_label(days):
    nums = sorted(int(d) for d in days.split(","))
    if nums == list(range(7)):
        return "every day"
    if nums == [0, 1, 2, 3, 4]:
        return "weekdays"
    if nums == [5, 6]:
        return "weekends"
    return ", ".join(SHORT_DAYS[n] for n in nums)


def _slots_for(conn, weekday):
    rows = conn.execute(
        "SELECT id, days, start, end, title FROM timetable ORDER BY start"
    ).fetchall()
    return [r for r in rows if str(weekday) in r[1].split(",")]


# ---------- timetable ----------

def _show_timetable(today_only):
    with _connect() as conn:
        if today_only:
            rows = _slots_for(conn, datetime.now().weekday())
        else:
            rows = conn.execute(
                "SELECT id, days, start, end, title FROM timetable "
                "ORDER BY start").fetchall()

    if not rows:
        if today_only:
            return "Sir, you have nothing in your timetable for today."
        return ("Sir, your timetable is empty. Say add student timetable "
                "template to get a starter.")

    parts = []
    for sid, days, start, end, title in rows[:25]:
        when = f"{_fmt(start)} to {_fmt(end)}"
        if today_only:
            parts.append(f"{when}: {title}")
        else:
            parts.append(f"number {sid}: {_days_label(days)} {when}, {title}")

    head = "today's timetable" if today_only else "your timetable"
    return f"Sir, {head}: " + "; ".join(parts) + "."


def _add_slot(days_text, t1, t2, title):
    days = _parse_days(days_text)
    if not days:
        return ("Sir, which days? Say weekdays, weekends, every day, "
                "or day names.")

    start, end = _clock(t1), _clock(t2)
    if start is None or end is None:
        return "Sir, please say am or pm with both times."
    if end <= start:
        return "Sir, the end time must be after the start time."

    title = " ".join(title.split()).strip(" .,")[:80]
    if not title:
        return "Sir, what is the activity?"

    day_text = ",".join(map(str, days))

    with _connect() as conn:
        count = conn.execute("SELECT COUNT(*) FROM timetable").fetchone()[0]
        if count >= MAX_SLOTS:
            return "Sir, your timetable is full. Remove something first."
        conn.execute(
            "INSERT INTO timetable (days, start, end, title) "
            "VALUES (?, ?, ?, ?)", (day_text, start, end, title))

    log_action("timetable_add", title, f"{start}-{end}")
    return (f"Added, sir: {title}, {_days_label(day_text)} "
            f"{_fmt(start)} to {_fmt(end)}.")


def _add_template():
    added = 0
    with _connect() as conn:
        for days, start, end, title in TEMPLATE:
            exists = conn.execute(
                "SELECT 1 FROM timetable WHERE days=? AND start=? "
                "AND end=? AND title=?", (days, start, end, title)
            ).fetchone()
            if not exists:
                conn.execute(
                    "INSERT INTO timetable (days, start, end, title) "
                    "VALUES (?, ?, ?, ?)", (days, start, end, title))
                added += 1

    log_action("timetable_template", "student", f"{added} slots")
    if added == 0:
        return (
            "Sir, the starter timetable is already in place. "
            "Say show my timetable to hear it."
        )
    return (
        f"Sir, I added {added} starter slots: exercise, coding practice, "
        "meals and breaks, study, sleep, and on weekends project work, "
        "revision, placement prep and a weekly review. Say show my "
        "timetable to hear it. Add your college hours by saying, for "
        "example, add to timetable weekdays 9 am to 4 pm college classes."
    )


def _remove_slot(number):
    with _connect() as conn:
        cursor = conn.execute("DELETE FROM timetable WHERE id = ?", (number,))
    log_action("timetable_remove", str(number), f"rows={cursor.rowcount}")
    return "Removed, sir." if cursor.rowcount else \
        "Sir, I couldn't find that timetable number."


# ---------- plans ----------

def _project_lines():
    lines = []
    for name in _names():
        project = _load(name)
        pending = [t for _, t, done in project["steps"] if not done]
        if pending:
            lines.append(f"{name}: {pending[0]}")
    return lines[:5]


def _plan_for(day, label):
    iso = day.isoformat()

    with _connect() as conn:
        slots = _slots_for(conn, day.weekday())
        items = conn.execute(
            "SELECT id, text, at FROM day_plan "
            "WHERE plan_date = ? AND done = 0 "
            "ORDER BY COALESCE(at, '99:99'), id", (iso,)).fetchall()

    parts = []

    if items:
        parts.append(f"Planned work for {label}: " + "; ".join(
            f"item {i}: {t}" + (f" at {_fmt(a)}" if a else "")
            for i, t, a in items) + ".")

    if slots:
        parts.append(f"Timetable for {label}: " + "; ".join(
            f"{_fmt(s)} {t}" for _, _, s, _, t in slots[:12]) + ".")

    if label == "today":
        tasks = list_items("task")
        if "no pending" not in tasks:
            parts.append(tasks)

        projects = _project_lines()
        if projects:
            parts.append("Project work to do: " + "; ".join(projects) + ".")

    if not parts:
        return (f"Sir, nothing is planned for {label} yet. Say plan "
                "tomorrow tonight, or add to your timetable.")

    return f"Sir, here is your plan for {label}. " + " ".join(parts)


def _complete_item(number):
    today = datetime.now().date().isoformat()
    with _connect() as conn:
        cursor = conn.execute(
            "UPDATE day_plan SET done = 1 "
            "WHERE id = ? AND plan_date = ? AND done = 0", (number, today))
    return "Marked as done, sir." if cursor.rowcount else \
        "Sir, I couldn't find that plan item for today."


# ---------- the "plan tomorrow" session ----------

def _reset_session():
    _session["active"] = False
    _session["items"] = []


def _item_time(text):
    t = re.sub(r"\b([ap])\.m\.?", r"\1m", text, flags=re.IGNORECASE)
    t = re.sub(r"\b(\d{1,2})\.(\d{2})\s*(am|pm)\b", r"\1:\2 \3",
               t, flags=re.IGNORECASE)
    match = re.search(r"\b(?:at\s+)?(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b",
                      t, re.IGNORECASE)
    if not match:
        return t, None

    minutes = f":{match.group(2)}" if match.group(2) else ""
    clock = _clock(f"{match.group(1)}{minutes} {match.group(3)}")

    if clock is None:
        return t, None

    return t[:match.start()] + " " + t[match.end():], clock


def _add_item(text):
    if len(_session["items"]) >= MAX_ITEMS:
        return "Sir, that is plenty for one day. Say done to save the plan."

    title, at = _item_time(text)
    title = " ".join(title.split()).strip(" ,.-")[:120]

    if not title:
        return "Sir, I didn't catch that item."

    _session["items"].append((title, at))
    when = f" at {_fmt(at)}" if at else ""
    return f"Added: {title}{when}. Anything else, or say done."


def _finish_session():
    items = list(_session["items"])
    _reset_session()

    if not items:
        return "Sir, nothing was added, so I saved no plan."

    tomorrow = (datetime.now() + timedelta(days=1)).date()

    with _connect() as conn:
        for title, at in items:
            conn.execute(
                "INSERT INTO day_plan (plan_date, text, at) "
                "VALUES (?, ?, ?)", (tomorrow.isoformat(), title, at))

    timed = 0
    for title, at in items:
        if at:
            due = datetime.combine(tomorrow, dtime.fromisoformat(at))
            add_reminder(title, due)
            timed += 1

    log_action("plan_tomorrow", f"{len(items)} items", "saved")

    listing = "; ".join(
        t + (f" at {_fmt(a)}" if a else "") for t, a in items[:8])
    extra = " I'll remind you at the times you gave." if timed else ""
    return (f"Tomorrow's plan is saved, sir. {len(items)} items: "
            f"{listing}.{extra}")


# ---------- alerts (called by the background checker) ----------

def _claim(conn, day, key):
    cursor = conn.execute(
        "INSERT OR IGNORE INTO fired (day, key) VALUES (?, ?)", (day, key))
    return cursor.rowcount == 1


def _due_now(now, hhmm):
    start = datetime.combine(now.date(), dtime.fromisoformat(hhmm))
    return start <= now <= start + timedelta(minutes=LATE_MINUTES)


def due_daily_events():
    now = datetime.now()
    today = now.date().isoformat()
    events = []

    with _connect() as conn:
        conn.execute("DELETE FROM fired WHERE day < ?", (today,))

        for sid, _, start, end, title in _slots_for(conn, now.weekday()):
            if _due_now(now, start) and _claim(conn, today, f"slot{sid}"):
                events.append(
                    f"Sir, it's time for {title}, "
                    f"{_fmt(start)} to {_fmt(end)}.")

        night = _get(conn, "night_time")
        if night != "off" and _due_now(now, night) \
                and _claim(conn, today, "night"):
            events.append(
                "Sir, it's time to plan tomorrow. Say Okay Friday, "
                "then plan tomorrow.")

        morning = _get(conn, "morning_time")
        if morning != "off" and _due_now(now, morning) \
                and _claim(conn, today, "morning"):
            events.append("Good morning, sir. " + _plan_for(now.date(), "today"))

    return events


# ---------- command router ----------

def handle_daily_command(text, plain):
    # An active "plan tomorrow" session takes over until done or cancelled.
    if _session["active"]:
        if time.time() - _session["last"] > SESSION_TIMEOUT:
            _reset_session()
        else:
            _session["last"] = time.time()
            if plain in DONE_WORDS:
                return _finish_session()
            if plain in CANCEL_WORDS:
                _reset_session()
                return "Planning cancelled, sir. Nothing was saved."
            return _add_item(text)

    t = re.sub(r"\b([ap])\.m\.?", r"\1m", text, flags=re.IGNORECASE)
    t = re.sub(r"\b(\d{1,2})\.(\d{2})\s*(am|pm)\b", r"\1:\2 \3",
               t, flags=re.IGNORECASE)

    if re.match(r"^plan\s+(?:for\s+|my\s+)?tomorrow(?:\s+s)?"
                r"(?:\s+(?:plan|work|day))?$", plain):
        _session.update(active=True, items=[], last=time.time())
        return ("Of course, sir. Tell me one thing at a time for tomorrow, "
                "with a time if you like, for example study DBMS at 6 pm. "
                "Say done when you're finished.")

    if TODAY_RE.match(plain):
        return _plan_for(datetime.now().date(), "today")

    if TOMORROW_RE.match(plain):
        return _plan_for((datetime.now() + timedelta(days=1)).date(),
                         "tomorrow")

    if TIMETABLE_RE.match(plain):
        return _show_timetable("today" in plain)

    if re.match(r"^add\s+(?:the\s+|a\s+|my\s+)?(?:student\s+)?timetable"
                r"(?:\s+template)?$", plain) and "student" in plain:
        return _add_template()

    match = ADD_SLOT_RE.match(t.strip())
    if match:
        return _add_slot(match.group(1), match.group(2),
                         match.group(3), match.group(4))

    match = re.match(r"^(?:remove|delete)\s+timetable\s+"
                     r"(?:item\s+|slot\s+|number\s+)?(\w+)$", plain)
    if match:
        number = _to_int(match.group(1))
        return _remove_slot(number) if number else \
            "Sir, which timetable number?"

    match = re.match(r"^(?:complete|finish|mark)\s+plan\s+(?:item\s+)?"
                     r"(?:number\s+)?(\w+)(?:\s+(?:as\s+)?done)?$", plain)
    if match:
        number = _to_int(match.group(1))
        return _complete_item(number) if number else \
            "Sir, which plan item number?"

    match = re.match(r"^set\s+(?:the\s+)?(?:night|nightly|evening)\s+"
                     r"planning\s+time\s+(?:to\s+)?(.+)$", t, re.IGNORECASE)
    if match:
        clock = _clock(match.group(1))
        if clock is None:
            return "Sir, please say the time with am or pm."
        _set("night_time", clock)
        return f"Night planning is now at {_fmt(clock)}, sir."

    match = re.match(r"^set\s+(?:the\s+)?morning\s+(?:briefing|plan|summary)"
                     r"\s+time\s+(?:to\s+)?(.+)$", t, re.IGNORECASE)
    if match:
        clock = _clock(match.group(1))
        if clock is None:
            return "Sir, please say the time with am or pm."
        _set("morning_time", clock)
        return f"The morning summary is now at {_fmt(clock)}, sir."

    if plain in ("turn off night planning", "turn off nightly planning"):
        _set("night_time", "off")
        return "Night planning is off, sir."

    if plain in ("turn off morning briefing", "turn off morning summary"):
        _set("morning_time", "off")
        return "The morning summary is off, sir."

    if plain in ("turn on night planning", "turn on nightly planning"):
        _set("night_time", DEFAULTS["night_time"])
        return "Night planning is on at 10 PM, sir."

    if plain in ("turn on morning briefing", "turn on morning summary"):
        _set("morning_time", DEFAULTS["morning_time"])
        return "The morning summary is on at 7:30 AM, sir."

    return None