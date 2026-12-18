# tools/reminder_alerts.py
# Background checker: notifies and speaks when a reminder is due.

import subprocess
import threading
import time

from tools.reminders import due_reminders
from tools.daily import due_daily_events
from tools.safety import log_action

CHECK_SECONDS = 20


def _notify(text):
    # The text is passed as an argument, never inserted into the script.
    subprocess.run(
        [
            "osascript",
            "-e", "on run argv",
            "-e", 'display notification (item 1 of argv) with title "FRIDAY reminder"',
            "-e", "end run",
            text,
        ],
        check=False,
    )


def start_reminder_alerts(speak):
    def loop():
        while True:
            try:
                for text in due_reminders():
                    log_action("reminder_alert", text, "fired")
                    _notify(text)
                    speak(f"Sir, a reminder: {text}")
                for text in due_daily_events():
                    log_action("daily_alert", text[:60], "fired")
                    _notify(text)
                    speak(text)
            except Exception as error:
                print("Reminder alert error:", error)
            time.sleep(CHECK_SECONDS)

    threading.Thread(target=loop, daemon=True).start()