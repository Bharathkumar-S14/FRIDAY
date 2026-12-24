# dashboard_data.py
# Read-only snapshot of today's data for the dashboard.

import sqlite3
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PLANNER_DB = ROOT / "friday_planner.db"
TASKS_DB = ROOT / "friday_tasks.db"


def _rows(db, sql, params=()):
    if not db.exists():
        return []
    try:
        conn = sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)
        try:
            return conn.execute(sql, params).fetchall()
        finally:
            conn.close()
    except sqlite3.Error:
        return []


def _ollama_online():
    try:
        urllib.request.urlopen("http://localhost:11434", timeout=0.5).close()
        return True
    except Exception:
        return False


def today_data():
    now = datetime.now()
    hhmm = now.strftime("%H:%M")
    weekday = str(now.weekday())
    today = now.date().isoformat()

    slots = []
    for days, start, end, title in _rows(
        PLANNER_DB,
        "SELECT days, start, end, title FROM timetable ORDER BY start",
    ):
        if weekday not in days.split(","):
            continue
        if end <= hhmm:
            status = "done"
        elif start <= hhmm:
            status = "now"
        else:
            status = "later"
        slots.append(
            {"start": start, "end": end, "title": title, "status": status}
        )

    for slot in slots:
        if slot["status"] == "later":
            slot["status"] = "next"
            break

    plan = [
        {"id": i, "text": text, "at": at, "done": bool(done)}
        for i, text, at, done in _rows(
            PLANNER_DB,
            "SELECT id, text, at, done FROM day_plan WHERE plan_date = ? "
            "ORDER BY COALESCE(at, '99:99'), id",
            (today,),
        )
    ]

    tasks = [
        {"id": i, "text": text}
        for i, text in _rows(
            TASKS_DB,
            "SELECT id, text FROM items WHERE kind = 'task' AND done = 0 "
            "ORDER BY id LIMIT 8",
        )
    ]

    reminders = [
        {"id": i, "text": text, "due": due}
        for i, text, due in _rows(
            TASKS_DB,
            "SELECT id, text, due_at FROM items WHERE kind = 'reminder' "
            "AND done = 0 ORDER BY due_at LIMIT 6",
        )
    ]

    return {
        "slots": slots,
        "plan": plan,
        "tasks": tasks,
        "reminders": reminders,
        "progress": {
            "done": sum(1 for p in plan if p["done"]),
            "total": len(plan),
        },
        "tools": {"ollama": _ollama_online()},
    }