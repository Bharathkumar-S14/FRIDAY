# ptt_test.py
# Prints when the push-to-talk key is held or released. Nothing else.

import time

from ptt import PushToTalk

ptt = PushToTalk()
print("Hold and release the RIGHT Option key. Ctrl+C to stop.")
was_held = False

try:
    while True:
        now_held = ptt.held.is_set()
        if now_held != was_held:
            print("Key held" if now_held else "Key released")
            was_held = now_held
        time.sleep(0.05)
except KeyboardInterrupt:
    print("Stopped.")