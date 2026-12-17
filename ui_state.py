# ui_state.py
# Holds what the dashboard displays. Voice code writes, dashboard reads.

import copy
import threading

_lock = threading.Lock()
_data = {"state": "standby", "messages": [], "plan": None}


def set_state(state):
    with _lock:
        _data["state"] = state


def add_message(who, text):
    with _lock:
        _data["messages"].append(
            {"id": len(_data["messages"]) + 1, "who": who, "text": text}
        )


def set_plan(goal, labels):
    with _lock:
        _data["plan"] = {
            "goal": goal,
            "steps": [{"label": l, "status": "pending"} for l in labels],
            "awaiting": None,
            "finished": False,
            "summary": "",
        }


def set_step(index, status):
    with _lock:
        plan = _data["plan"]
        if plan and 0 <= index < len(plan["steps"]):
            plan["steps"][index]["status"] = status


def set_awaiting(text):
    with _lock:
        if _data["plan"]:
            _data["plan"]["awaiting"] = text


def finish_plan(summary):
    with _lock:
        plan = _data["plan"]
        if plan:
            plan["finished"] = True
            plan["awaiting"] = None
            plan["summary"] = summary


def clear_plan():
    with _lock:
        _data["plan"] = None


def snapshot():
    with _lock:
        return {
            "state": _data["state"],
            "messages": list(_data["messages"]),
            "plan": copy.deepcopy(_data["plan"]),
        }