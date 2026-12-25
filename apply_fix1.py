# apply_fix1.py - adds the Priority Tasks panel and a live learning dial.
from pathlib import Path

html_p = Path("frontend/index.html")
js_p = Path("frontend/script.js")
css_p = Path("frontend/hub.css")

html, js, css = html_p.read_text(), js_p.read_text(), css_p.read_text()

if 'id="tasks"' in html or "function renderTasks" in js:
    raise SystemExit("Already patched.")

sym = '<symbol id="i-trash"'
panel_anchor = '<section class="panel a-green">'
js_a = "    renderBriefing(data);\n"
js_b = "async function loadToday() {\n"
js_c = '  $("mem-search").addEventListener("input", renderMemories);\n'

for text, needle, name in (
    (html, sym, "index.html: trash icon"),
    (html, panel_anchor, "index.html: project panel"),
    (js, js_a, "script.js: renderBriefing call"),
    (js, js_b, "script.js: loadToday"),
    (js, js_c, "script.js: memory search"),
):
    if text.count(needle) != 1:
        raise SystemExit("PROBLEM, no changes made: " + name)

if not js.rstrip().endswith("init();"):
    raise SystemExit("PROBLEM, no changes made: script.js does not end with init();")

check_icon = (
    '<symbol id="i-check" viewBox="0 0 24 24"><path d="M9 11l3 3L22 4M21 12v7'
    'a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/></symbol>\n      '
)

tasks_panel = '''<section class="panel a-orange">
        <h2><span class="ttl"><svg class="ic"><use href="#i-check"/></svg>Priority Tasks</span><span id="task-progress" class="dim"></span></h2>
        <div id="tasks" class="tasklist"></div>
        <div class="addrow"><input id="task-input" maxlength="120" placeholder="+ Add a task and press Enter"></div>
      </section>

      '''

render_tasks_js = '''function renderTasks(data) {
  const key = JSON.stringify([data.plan, data.tasks]);
  if (key === seen.tasks) return;
  seen.tasks = key;

  const box = $("tasks");
  box.textContent = "";

  const items = [];
  data.plan.forEach((p) => items.push({ kind: "plan", id: p.id, text: p.text, at: p.at, done: p.done }));
  data.tasks.forEach((t) => items.push({ kind: "task", id: t.id, text: t.text, at: null, done: false }));

  if (!items.length) {
    box.appendChild(el("p", "dim small", "No tasks yet. Add one below, or say: plan tomorrow."));
  }

  items.forEach((item) => {
    const row = el("div", "task" + (item.done ? " done" : ""));

    const check = document.createElement("input");
    check.type = "checkbox";
    check.checked = item.done;
    check.disabled = item.done;
    check.addEventListener("change", () => {
      send(item.kind === "plan" ? "Complete plan item " + item.id : "Complete task " + item.id);
    });

    row.appendChild(check);
    row.appendChild(el("span", "t", item.text));
    if (item.at) row.appendChild(el("span", "tag-time", item.at));
    row.appendChild(el("span", "kind" + (item.kind === "task" ? " task-k" : ""),
      item.kind === "plan" ? "PLAN" : "TASK"));

    if (item.kind === "task") {
      const del = el("button", "mdel");
      del.title = "Remove this task";
      del.appendChild(icon("trash"));
      del.addEventListener("click", () => send("Remove task " + item.id));
      row.appendChild(del);
    }

    box.appendChild(row);
  });

  const total = data.progress.total + data.tasks.length;
  $("task-progress").textContent = data.progress.done + "/" + total + " done";
}
'''

task_input_js = '''  $("task-input").addEventListener("keydown", (event) => {
    if (event.key !== "Enter") return;
    const text = event.target.value.trim();
    if (!text) return;
    event.target.value = "";
    send("Add task " + text);
  });
'''

timer_block = '''/* ---------- live learning dial (these replace the earlier timer functions) ---------- */

let counted = 0;
let lastSave = 0;
let focusDay = new Date().toLocaleDateString("en-CA");
let liveFocus = loadFocus();

function syncDay() {
  const today = new Date().toLocaleDateString("en-CA");
  if (focusDay !== today) {
    focusDay = today;
    liveFocus = loadFocus();
    counted = 0;
  }
}

function persistFocus(force) {
  const now = Date.now();
  if (!force && now - lastSave < 5000) return;
  lastSave = now;
  saveFocus(liveFocus);
}

function countFocus() {
  if (tMode !== "focus") return;
  const elapsed = tTotal - tRemain;
  const delta = elapsed - counted;
  if (delta > 0) {
    if (delta <= 120) liveFocus.seconds += delta;
    counted = elapsed;
  }
}

function renderTimer() {
  syncDay();
  $("mt-time").textContent = fmt(tRemain);
  $("mt-label").textContent = tMode === "focus" ? "FOCUS TIMER" : "BREAK";
  $("mt-toggle").textContent = tEnd ? "❚❚" : "▶";

  const minutes = Math.floor(liveFocus.seconds / 60);
  const percent = Math.min(100, (liveFocus.seconds / 60 / GOAL_MIN) * 100);
  $("lr-fg").style.strokeDashoffset = String(100 - percent);
  $("lr-text").textContent = minutes + "m";
  $("lr-sub").textContent = "of " + GOAL_MIN + " min focus goal";

  if (liveFocus.seconds < 1 && !tEnd) {
    $("lr-sessions").textContent = "Press play on the focus timer to start tracking";
  } else {
    $("lr-sessions").textContent = liveFocus.sessions + " focus sessions today" +
      (tEnd && tMode === "focus" ? " (running)" : "");
  }
}

function setTimerMode(mode) {
  if (tEnd) tRemain = Math.max(0, Math.round((tEnd - Date.now()) / 1000));
  countFocus();
  clearInterval(tId);
  tEnd = null;
  tMode = mode;
  tTotal = mode === "focus" ? FOCUS_SECONDS : BREAK_SECONDS;
  tRemain = tTotal;
  counted = 0;
  persistFocus(true);
  renderTimer();
}

function timerTick() {
  tRemain = Math.max(0, Math.round((tEnd - Date.now()) / 1000));
  countFocus();
  persistFocus(false);
  if (tRemain <= 0) {
    finishTimer();
    return;
  }
  renderTimer();
}

function toggleTimer() {
  if (tEnd) {
    tRemain = Math.max(0, Math.round((tEnd - Date.now()) / 1000));
    countFocus();
    tEnd = null;
    clearInterval(tId);
    persistFocus(true);
  } else {
    tEnd = Date.now() + tRemain * 1000;
    tId = setInterval(timerTick, 250);
  }
  renderTimer();
}

function finishTimer() {
  clearInterval(tId);
  tEnd = null;
  tRemain = 0;
  countFocus();
  beep();

  if (tMode === "focus") {
    liveFocus.sessions += 1;
    persistFocus(true);
    toast("Focus session complete. Take a break.");
    setTimerMode("break");
  } else {
    toast("Break over. Ready to focus?");
    setTimerMode("focus");
  }
}
'''

css_add = '''
.tasklist { max-height: 240px; overflow-y: auto; min-height: 40px; }
.hub .task { border-bottom-color: rgba(255, 154, 61, 0.2); }
.hub .task input { accent-color: var(--acc); }
'''

html = html.replace(sym, check_icon + sym)
html = html.replace(panel_anchor, tasks_panel + panel_anchor)

js = js.replace(js_a, js_a + "    renderTasks(data);\n")
js = js.replace(js_b, render_tasks_js + "\n" + js_b)
js = js.replace(js_c, js_c + task_input_js)

body = js.rstrip()
cut = body.rfind("init();")
js = body[:cut] + timer_block + "\n" + body[cut:] + "\n"

css = css.rstrip("\n") + "\n" + css_add

html_p.write_text(html)
js_p.write_text(js)
css_p.write_text(css)

print("Done. Hard refresh the dashboard.")