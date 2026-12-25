# apply_fix2.py - dial shows today's logged study time; centres the dial text.
from pathlib import Path

js_p = Path("frontend/script.js")
css_p = Path("frontend/hub.css")
js, css = js_p.read_text(), css_p.read_text()

if "DIAL_FROM_LOG" in js:
    raise SystemExit("Already patched.")

start_marker = "  const minutes = Math.floor(liveFocus.seconds / 60);\n"
end_marker = '(tEnd && tMode === "focus" ? " (running)" : "");\n  }\n'
learn_marker = "  if (!learning) return;\n"
agent_old = "/task|reminder|plan|timetable|daily|project/.test(action)"

for needle, name in (
    (start_marker, "timer dial lines"),
    (end_marker, "timer text end"),
    (learn_marker, "renderLearning"),
    (agent_old, "agent mapping"),
):
    if js.count(needle) != 1:
        raise SystemExit("PROBLEM, no changes made: " + name)

a = js.index(start_marker)
b = js.index(end_marker) + len(end_marker)

if b <= a:
    raise SystemExit("PROBLEM, no changes made: marker order")

new_timer = '''  const focusMin = Math.floor(liveFocus.seconds / 60);
  $("lr-sessions").textContent = "Focus timer today: " + focusMin + " min, " +
    liveFocus.sessions + (liveFocus.sessions === 1 ? " session" : " sessions") +
    (tEnd && tMode === "focus" ? " (running)" : "");
'''

dial = '''  // DIAL_FROM_LOG: the dial shows today's logged study time.
  const mins = learning.today;
  const dpct = Math.min(100, (mins / GOAL_MIN) * 100);
  $("lr-fg").style.strokeDashoffset = String(100 - dpct);
  $("lr-text").textContent = mins >= 60
    ? Math.floor(mins / 60) + "h " + (mins % 60) + "m"
    : mins + "m";
  $("lr-sub").textContent = "of " + GOAL_MIN + " min study goal today";
'''

js = js[:a] + new_timer + js[b:]
js = js.replace(learn_marker, learn_marker + dial)
js = js.replace(
    agent_old,
    "/task|reminder|plan|timetable|daily|project|study/.test(action)",
)

css = css.rstrip("\n") + """
.learn { align-items: flex-start; }
.ringbox { text-align: center; }
"""

js_p.write_text(js)
css_p.write_text(css)
print("Done. Hard refresh the dashboard.")