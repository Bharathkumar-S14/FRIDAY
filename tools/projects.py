# tools/projects.py
# Persistent project notes: goal, status and next steps per project.

import re
import sqlite3
from datetime import datetime
from pathlib import Path

from tools.safety import log_action

DB_PATH = Path(__file__).resolve().parent.parent / "friday_projects.db"
MAX_NAME = 60
MAX_TEXT = 200
MAX_STEPS = 20


def _connect():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS projects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE COLLATE NOCASE,
            goal TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'just started',
            updated_at TEXT NOT NULL
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS project_steps (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL,
            text TEXT NOT NULL,
            done INTEGER NOT NULL DEFAULT 0
        )
    """)
    return conn


def _norm(text):
    return " ".join(re.sub(r"[^a-z0-9\s]", " ", text.lower()).split())


def _names():
    with _connect() as conn:
        return [row[0] for row in conn.execute("SELECT name FROM projects")]


def _clip(text):
    return " ".join(text.split()).strip(" .,:;\"'")[:MAX_TEXT]


def _load(name):
    with _connect() as conn:
        row = conn.execute(
            "SELECT id, name, goal, status FROM projects WHERE name = ?",
            (name,),
        ).fetchone()
        if row is None:
            return None
        steps = conn.execute(
            "SELECT id, text, done FROM project_steps "
            "WHERE project_id = ? ORDER BY id",
            (row[0],),
        ).fetchall()
    return {"id": row[0], "name": row[1], "goal": row[2],
            "status": row[3], "steps": steps}


def _summary(project):
    pending = [
        f"{i}. {text}"
        for i, (_, text, done) in enumerate(project["steps"], start=1)
        if not done
    ]
    steps = ("Next steps: " + "; ".join(pending) + ".") if pending \
        else "No pending next steps."
    return (
        f"Project {project['name']}. Goal: {project['goal'] or 'not set'}. "
        f"Status: {project['status']}. {steps}"
    )


def project_context(user_text):
    """Notes for projects named in a message that also says 'project'."""
    low = user_text.lower()

    if "project" not in low:
        return ""

    parts = []
    for name in _names():
        if re.search(r"\b" + re.escape(name.lower()) + r"\b", low):
            project = _load(name)
            if project:
                parts.append(_summary(project))

    if not parts:
        return ""

    return ("Project notes saved by the user. Use only when relevant:\n"
            + "\n".join(parts))


def _split_name(remainder):
    """Find a known project name at the start. Returns (name, rest)."""
    best, best_end = None, 0

    for name in _names():
        tokens = _norm(name).split()
        if not tokens:
            continue
        pattern = r"^\W*" + r"\W+".join(map(re.escape, tokens)) + r"\b\W*"
        match = re.match(pattern, remainder, re.IGNORECASE)
        if match and len(tokens) > best_end:
            best, best_end = name, len(tokens)
            rest = remainder[match.end():]

    return (best, rest.strip()) if best else (None, None)


def _touch(conn, project_id):
    conn.execute(
        "UPDATE projects SET updated_at = ? WHERE id = ?",
        (datetime.now().isoformat(), project_id),
    )


def _start(name, goal):
    name = _clip(name)[:MAX_NAME]

    if not name:
        return "Sir, what is the project called?"

    try:
        with _connect() as conn:
            conn.execute(
                "INSERT INTO projects (name, goal, updated_at) "
                "VALUES (?, ?, ?)",
                (name, _clip(goal or ""), datetime.now().isoformat()),
            )
    except sqlite3.IntegrityError:
        return f"Sir, I already have a project called {name}."

    log_action("project_start", name, "ok")
    return f"Project {name} created, sir."


def _update(project, rest):
    pid = project["id"]

    match = re.match(
        r"^(?:update\s+|set\s+)?(?:the\s+)?status\s+(?:to\s+|is\s+)?(.+)$",
        rest, re.IGNORECASE)
    if match:
        with _connect() as conn:
            conn.execute("UPDATE projects SET status = ? WHERE id = ?",
                         (_clip(match.group(1)), pid))
            _touch(conn, pid)
        log_action("project_status", project["name"], "ok")
        return "Status updated, sir."

    match = re.match(
        r"^(?:set\s+|update\s+)?(?:the\s+)?goal\s+(?:to\s+|is\s+)?(.+)$",
        rest, re.IGNORECASE)
    if match:
        with _connect() as conn:
            conn.execute("UPDATE projects SET goal = ? WHERE id = ?",
                         (_clip(match.group(1)), pid))
            _touch(conn, pid)
        log_action("project_goal", project["name"], "ok")
        return "Goal updated, sir."

    match = re.match(
        r"^(?:complete|finish|done with|mark)\s+(?:next\s+)?step\s+"
        r"(?:number\s+)?(\d+)(?:\s+(?:as\s+)?done)?$",
        rest, re.IGNORECASE)
    if match:
        return _change_step(project, int(match.group(1)), "done")

    match = re.match(
        r"^(?:remove|delete)\s+(?:next\s+)?step\s+(?:number\s+)?(\d+)$",
        rest, re.IGNORECASE)
    if match:
        return _change_step(project, int(match.group(1)), "remove")

    match = re.match(
        r"^(?:add\s+)?(?:a\s+)?(?:next\s+)?step\s+(?:to\s+)?(.+)$",
        rest, re.IGNORECASE)
    if match:
        if len(project["steps"]) >= MAX_STEPS:
            return "Sir, that project already has the maximum number of steps."
        text = _clip(match.group(1))
        with _connect() as conn:
            conn.execute(
                "INSERT INTO project_steps (project_id, text) VALUES (?, ?)",
                (pid, text))
            _touch(conn, pid)
        log_action("project_step", project["name"], text)
        return "Next step added, sir."

    if _norm(rest) in ("", "status", "summary", "show", "progress"):
        return "Sir, " + _summary(project)

    return None


def _change_step(project, number, action):
    if not 1 <= number <= len(project["steps"]):
        return "Sir, I couldn't find that step number."

    step_id = project["steps"][number - 1][0]

    with _connect() as conn:
        if action == "done":
            conn.execute("UPDATE project_steps SET done = 1 WHERE id = ?",
                         (step_id,))
        else:
            conn.execute("DELETE FROM project_steps WHERE id = ?", (step_id,))
        _touch(conn, project["id"])

    log_action("project_step", project["name"], f"{action} {number}")
    return "Marked as done, sir." if action == "done" else "Step removed, sir."


def handle_project_command(text):
    plain = _norm(text)

    if plain in ("list projects", "show projects", "my projects",
                 "what projects do i have"):
        names = _names()
        if not names:
            return "Sir, I have no projects saved yet."
        return "Sir, your projects are: " + ", ".join(names) + "."

    match = re.match(
        r"^(?:start|create|new|begin)\s+(?:a\s+)?(?:new\s+)?project\s+"
        r"(?:called\s+|named\s+)?(.+?)"
        r"(?:\s+with\s+(?:the\s+)?goal\s+(?:to\s+|of\s+)?(.+))?$",
        text, re.IGNORECASE)
    if match:
        return _start(match.group(1), match.group(2))

    match = re.match(
        r"^(?:what(?:'s|s| is)\s+)?(?:the\s+)?(?:status|summary|progress)\s+"
        r"(?:of|on)\s+(?:the\s+)?project\s+(.+)$",
        text, re.IGNORECASE)
    if not match:
        match = re.match(r"^(?:show|open)\s+project\s+(.+)$",
                         text, re.IGNORECASE)
    if match:
        name, rest = _split_name(match.group(1))
        if name and rest == "":
            return "Sir, " + _summary(_load(name))
        return "Sir, I don't have a project with that name."

    match = re.match(r"^project\s+(.+)$", text, re.IGNORECASE)
    if match:
        name, rest = _split_name(match.group(1))
        if name:
            return _update(_load(name), rest)

    return None