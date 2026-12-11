# tools/safety.py
# Action log. Every tool action FRIDAY takes is recorded here.

from datetime import datetime
from pathlib import Path

LOG_FILE = Path(__file__).resolve().parent.parent / "logs" / "actions.log"


def log_action(action, detail, result):
    LOG_FILE.parent.mkdir(exist_ok=True)
    line = f"{datetime.now().isoformat()} | {action} | {detail} | {result}\n"
    with open(LOG_FILE, "a") as file:
        file.write(line)
