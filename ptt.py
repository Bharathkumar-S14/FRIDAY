# ptt.py
# Global push-to-talk. Watches ONE key only (PTT_KEY).
# It never records, stores or logs any other key.

import threading

from pynput import keyboard

PTT_KEY = keyboard.Key.alt_r  # right Option key


class PushToTalk:
    def __init__(self, key=PTT_KEY):
        self.key = key
        self.held = threading.Event()
        self.enabled = True
        self.listener = keyboard.Listener(
            on_press=self._on_press, on_release=self._on_release
        )
        self.listener.daemon = True
        self.listener.start()

    def _on_press(self, key):
        if key == self.key and self.enabled:
            self.held.set()

    def _on_release(self, key):
        if key == self.key:
            self.held.clear()

    def wait_for_press(self):
        while not self.held.wait(0.5):
            pass