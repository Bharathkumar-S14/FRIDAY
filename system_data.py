# system_data.py
# Real Mac and FRIDAY status for the System & Control page.
# Read-only, except the few switches that page offers.

import json
import shutil
import sqlite3
import subprocess
import sys
import urllib.request
from pathlib import Path

import psutil

from tools.safety import log_action

ROOT = Path(__file__).resolve().parent
MODEL_FILE = ROOT / "friday_model.txt"
LOGIN_FILE = ROOT / "friday_background.command"
LOGIN_NAME = "friday_background.command"
DATABASES = {
    "memory": "friday_memory.db",
    "tasks": "friday_tasks.db",
    "planner": "friday_planner.db",
    "projects": "friday_projects.db",
}

psutil.cpu_percent(interval=None)  # the first call only primes the counter


def _ollama(path):
    url = "http://localhost:11434" + path
    with urllib.request.urlopen(url, timeout=1) as response:
        return json.loads(response.read().decode("utf-8"))


def installed_models():
    try:
        data = _ollama("/api/tags")
    except Exception:
        return None
    names = [m.get("name", "") for m in data.get("models", [])]
    return sorted(n for n in names if n and "cloud" not in n.lower())


def loaded_models():
    try:
        return [m.get("name", "") for m in _ollama("/api/ps").get("models", [])]
    except Exception:
        return []


def active_model():
    from config.settings import MODEL_NAME

    return MODEL_NAME


def _ptt():
    for name in ("voice_main", "__main__"):
        module = sys.modules.get(name)
        ptt = getattr(module, "PTT", None) if module else None
        if ptt is not None:
            return ptt
    return None


def _voice_state():
    ptt = _ptt()
    if ptt is None:
        return "not running"
    return "ready" if ptt.enabled else "paused"


def _db_ok(filename):
    path = ROOT / filename
    if not path.exists():
        return None
    try:
        conn = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
        try:
            conn.execute("SELECT 1")
        finally:
            conn.close()
        return True
    except sqlite3.Error:
        return False


def _disk():
    for target in ("/System/Volumes/Data", "/"):
        try:
            usage = shutil.disk_usage(target)
            break
        except OSError:
            continue
    else:
        return {"percent": 0, "free_gb": 0}

    return {
        "percent": round((usage.total - usage.free) / usage.total * 100, 1),
        "free_gb": round(usage.free / 1e9, 1),
    }


def status():
    memory = psutil.virtual_memory()
    battery = psutil.sensors_battery()
    models = installed_models()

    return {
        "cpu": psutil.cpu_percent(interval=None),
        "memory": {
            "percent": memory.percent,
            "used_gb": round(memory.used / 1e9, 1),
            "total_gb": round(memory.total / 1e9, 1),
        },
        "disk": _disk(),
        "battery": (
            {"percent": round(battery.percent),
             "plugged": bool(battery.power_plugged)}
            if battery else None
        ),
        "processes": len(psutil.pids()),
        "ollama": {
            "online": models is not None,
            "models": models or [],
            "loaded": loaded_models() if models is not None else [],
            "active": active_model(),
        },
        "voice": _voice_state(),
        "databases": {name: _db_ok(file) for name, file in DATABASES.items()},
    }


# ---------- switches ----------

def _osa(lines, *args):
    command = ["osascript"]
    for line in lines:
        command += ["-e", line]
    command += list(args)
    return subprocess.run(
        command, capture_output=True, text=True, timeout=20, check=False
    )


def login_item_enabled():
    result = _osa([
        'tell application "System Events" to get the name of every login item'
    ])
    if result.returncode != 0:
        return None
    names = [n.strip() for n in result.stdout.split(",")]
    return LOGIN_NAME in names


def set_login_item(enabled):
    current = login_item_enabled()
    if current is None:
        return None

    if enabled and not current:
        _osa([
            "on run argv",
            'tell application "System Events"',
            "make login item at end with properties "
            "{path:(item 1 of argv), hidden:true}",
            "end tell",
            "end run",
        ], str(LOGIN_FILE))
    elif not enabled and current:
        _osa([
            'tell application "System Events" to delete '
            '(every login item whose name is "' + LOGIN_NAME + '")'
        ])

    log_action("login_item", "on" if enabled else "off", "ok")
    return login_item_enabled()


def set_mic(enabled):
    ptt = _ptt()
    if ptt is None:
        return None

    ptt.enabled = bool(enabled)
    if not ptt.enabled:
        ptt.held.clear()

    log_action("microphone", "on" if enabled else "off", "ok")
    return ptt.enabled


def choose_model(name):
    available = installed_models()

    if not available or name not in available:
        return {"ok": False, "error": "That model is not installed."}

    MODEL_FILE.write_text(name + "\n")
    log_action("model_choice", name, "saved")
    return {"ok": True, "restart": name != active_model()}