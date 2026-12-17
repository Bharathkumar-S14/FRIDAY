# agent/executor.py
# Runs a previewed plan step by step, with approvals, retries and a report.
# Progress is reported to the dashboard through ui_state.

import time

import ui_state
from tools.registry import TOOLS
from tools.safety import log_action

EXECUTE = {
    "execute", "execute plan", "execute the plan", "carry out the plan",
    "carry it out", "run the plan", "start the plan",
}
CONFIRM = {"confirm", "yes", "yes confirm", "proceed", "go ahead",
           "confirmed", "do it"}
CANCEL = {"cancel", "no", "stop"}
DISCARD = {"discard plan", "discard the plan", "forget the plan"}
RETRY_TOOLS = {"web_search", "summarize_url"}


def _failed(result):
    head = result[:90].lower()
    return ("couldn't" in head or "can only" in head
            or "not on my approved" in head or "refus" in head)


def _label(step):
    tool = TOOLS[step["tool"]]
    args = ", ".join(str(v) for v in step["args"].values())
    return f"{tool['description']}: {args}" if args else tool["description"]


class AgentSession:
    def __init__(self):
        self.plan = None
        self.index = 0
        self.report = []
        self.awaiting = False
        self.dropped = []
        self.warned = False

    def store(self, plan, problems=None):
        self.dropped = list(problems or [])
        self.warned = False

        if plan and plan["steps"]:
            self.plan = plan
            self.index = 0
            self.report = []
            self.awaiting = False
            ui_state.set_plan(
                plan["goal"], [_label(s) for s in plan["steps"]]
            )
        else:
            self.plan = None

    def handle(self, plain):
        if self.plan is None:
            return None

        if self.awaiting:
            if plain in CONFIRM:
                self.awaiting = False
                ui_state.set_awaiting(None)
                return self._run(approved=True)
            if plain in CANCEL:
                return self._finish("stopped by you")
            return None

        if plain in EXECUTE:
            if self.dropped and not self.warned:
                self.warned = True
                return (
                    "Sir, some steps were dropped from this plan: "
                    + "; ".join(self.dropped)
                    + ". Say execute again to run only the remaining "
                    "steps, or discard the plan."
                )
            return self._run()

        if plain in DISCARD:
            self.plan = None
            ui_state.clear_plan()
            return "Plan discarded, sir."

        return None

    def _run_step(self, step):
        tool = TOOLS[step["tool"]]
        attempts = 2 if step["tool"] in RETRY_TOOLS else 1
        result = ""

        for attempt in range(attempts):
            try:
                result = str(tool["run"](step["args"]))
                if not _failed(result):
                    return True, result
            except Exception as error:
                result = f"error: {error}"
                log_action("agent_step", step["tool"], result)

            if attempt + 1 < attempts:
                time.sleep(2)

        return False, result

    def _run(self, approved=False):
        steps = self.plan["steps"]

        while self.index < len(steps):
            step = steps[self.index]
            tool = TOOLS[step["tool"]]
            number = self.index + 1

            if tool["risk"] == "confirm" and not approved:
                self.awaiting = True
                args = ", ".join(f"{k}={v}" for k, v in step["args"].items())
                ui_state.set_step(self.index, "waiting")
                ui_state.set_awaiting(
                    f"Step {number} needs your approval. "
                    "Say confirm or cancel."
                )
                return (
                    f"Sir, step {number} needs your approval: "
                    f"{tool['description']} ({args}). "
                    "Say confirm to run it, or cancel to stop the plan."
                )

            approved = False
            ui_state.set_step(self.index, "running")
            ok, result = self._run_step(step)
            ui_state.set_step(self.index, "done" if ok else "failed")
            log_action("agent_step", f"{step['tool']} {step['args']}",
                       "ok" if ok else f"failed: {result[:80]}")
            self.report.append((number, ok, result))
            self.index += 1

            if not ok:
                return self._finish(f"step {number} failed")

        return self._finish(None)

    def _finish(self, stopped):
        done = sum(1 for _, ok, _ in self.report if ok)
        total = len(self.plan["steps"])
        goal = self.plan["goal"]

        for i in range(len(self.report), total):
            ui_state.set_step(i, "skipped")

        short = f"{done} of {total} steps done"
        if stopped:
            short += f" ({stopped})"
        ui_state.finish_plan(short)

        lines = [
            f"step {n}: {'done' if ok else 'failed'}. {result[:150]}"
            for n, ok, result in self.report
        ]

        head = (
            f"Sir, plan for {goal} complete. {done} of {total} steps done."
            if stopped is None
            else f"Sir, I stopped the plan for {goal} ({stopped}). "
                 f"{done} of {total} steps were done."
        )

        log_action("agent_plan", goal, f"{done}/{total} {stopped or 'complete'}")
        self.plan = None
        self.awaiting = False
        return head + " " + " ".join(lines)


agent_session = AgentSession()