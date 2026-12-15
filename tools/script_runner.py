# tools/script_runner.py
# Runs Python scripts from one approved folder, after confirmation.

import subprocess
import sys
from pathlib import Path

from tools.file_manager import WORKSPACE
from tools.safety import log_action

SCRIPTS = WORKSPACE / "scripts"
TIMEOUT_SECONDS = 20
MAX_OUTPUT = 800


def _find(name):
    SCRIPTS.mkdir(parents=True, exist_ok=True)
    name = name.strip().strip("\"'")

    if not name.endswith(".py"):
        name += ".py"

    candidate = (SCRIPTS / name).resolve()

    if SCRIPTS.resolve() not in candidate.parents:
        return None

    return candidate if candidate.is_file() else None


def list_scripts():
    SCRIPTS.mkdir(parents=True, exist_ok=True)
    names = sorted(p.name for p in SCRIPTS.glob("*.py"))

    if not names:
        return "Sir, there are no scripts in my scripts folder yet."

    return "Sir, I can run: " + ", ".join(names) + "."


def prepare_run(name):
    path = _find(name)

    if path is None:
        log_action("run_script", name, "refused or not found")
        return None, "Sir, I couldn't find that script in my scripts folder."

    return path.name, (
        f"Sir, you want me to run {path.name}. "
        "Say confirm to proceed, or cancel."
    )


def run_script(name):
    path = _find(name)

    if path is None:
        return "Sir, I couldn't find that script."

    try:
        result = subprocess.run(
            [sys.executable, str(path)],
            cwd=SCRIPTS,
            capture_output=True,
            text=True,
            timeout=TIMEOUT_SECONDS,
            env={"PATH": "/usr/bin:/bin", "HOME": str(Path.home())},
            check=False,
        )
    except subprocess.TimeoutExpired:
        log_action("run_script", path.name, "stopped: timeout")
        return (
            f"Sir, {path.name} ran longer than {TIMEOUT_SECONDS} "
            "seconds, so I stopped it."
        )

    output = (result.stdout or "").strip()[:MAX_OUTPUT]
    errors = (result.stderr or "").strip()[-MAX_OUTPUT:]

    if result.returncode != 0:
        log_action("run_script", path.name, f"error code {result.returncode}")
        return f"Sir, the script failed. {errors or 'No error details.'}"

    log_action("run_script", path.name, "ok")
    return f"Sir, the script finished. {output or 'It printed nothing.'}"