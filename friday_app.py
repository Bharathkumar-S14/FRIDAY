# friday_app.py
# Runs FRIDAY in the background with a menu bar icon. No Terminal needed.

import os
import threading
import webbrowser

import rumps

import ui_state
import voice_main

ICONS = {
    "standby": "🎙",
    "listening": "🟢",
    "thinking": "🟡",
    "speaking": "🔵",
}


class FridayMenuApp(rumps.App):
    def __init__(self):
        super().__init__("FRIDAY", title="🎙", quit_button=None)
        self.menu = [
            rumps.MenuItem("Open dashboard", callback=self.open_dashboard),
            rumps.MenuItem("Pause push-to-talk", callback=self.toggle_pause),
            None,
            rumps.MenuItem("Quit FRIDAY", callback=self.quit_friday),
        ]
        self.worker = threading.Thread(target=voice_main.main, daemon=True)
        self.worker.start()
        self.timer = rumps.Timer(self.refresh, 0.5)
        self.timer.start()

    def refresh(self, _):
        if not self.worker.is_alive():
            rumps.quit_application()
            return

        ptt = voice_main.PTT
        if ptt is not None and not ptt.enabled:
            self.title = "⏸"
            return

        state = ui_state.snapshot()["state"]
        self.title = ICONS.get(state, "🎙")

    def open_dashboard(self, _):
        webbrowser.open("http://localhost:8000")

    def toggle_pause(self, item):
        ptt = voice_main.PTT
        if ptt is None:
            return
        ptt.enabled = not ptt.enabled
        item.title = (
            "Resume push-to-talk" if not ptt.enabled else "Pause push-to-talk"
        )

    def quit_friday(self, _):
        os._exit(0)


if __name__ == "__main__":
    try:
        from AppKit import (
            NSApplication,
            NSApplicationActivationPolicyAccessory,
        )

        NSApplication.sharedApplication().setActivationPolicy_(
            NSApplicationActivationPolicyAccessory
        )
    except Exception:
        pass

    FridayMenuApp().run()