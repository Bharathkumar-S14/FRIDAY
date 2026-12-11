# ui_state.py
# Holds what the dashboard displays. Voice code writes, dashboard reads.

import threading

_lock = threading.Lock()
_data = {"state": "standby", "messages": []}


def set_state(state):
    with _lock:
        _data["state"] = state


def add_message(who, text):
    with _lock:
        _data["messages"].append(
            {"id": len(_data["messages"]) + 1, "who": who, "text": text}
        )


def snapshot():
    with _lock:
        return {
            "state": _data["state"],
            "messages": list(_data["messages"]),
        }