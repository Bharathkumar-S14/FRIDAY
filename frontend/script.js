// script.js - FRIDAY dashboard. Reads live data from the local FRIDAY server.

const $ = (id) => document.getElementById(id);
const NS = "http://www.w3.org/2000/svg";

const TOOLS = [
  ["Notes", "Open Notes", "edit"],
  ["Terminal", "Open Terminal", "terminal"],
  ["VS Code", "Open VS Code", "code"],
  ["Safari", "Open Safari", "compass"],
  ["Calendar", "Open Calendar", "calendar"],
  ["Calculator", "Open Calculator", "calc"],
  ["Finder", "Open Finder", "folder"],
  ["Settings", "Open Settings", "sliders"],
];

const MODES = {
  focus: { label: "FOCUS", min: 25 },
  short: { label: "SHORT BREAK", min: 5 },
  long: { label: "LONG BREAK", min: 15 },
};

let errorUntil = 0;
let lastId = 0;
let lastScheduleKey = "";
let lastPlanKey = "";

/* ---------- helpers ---------- */

function icon(name) {
  const svg = document.createElementNS(NS, "svg");
  svg.setAttribute("class", "ic");
  const use = document.createElementNS(NS, "use");
  use.setAttribute("href", "#i-" + name);
  svg.appendChild(use);
  return svg;
}

async function getJSON(path) {
  const response = await fetch(path);
  if (!response.ok) throw new Error(String(response.status));
  return response.json();
}

async function send(text) {
  text = String(text || "").trim();
  if (!text) return;

  try {
    const response = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text }),
    });
    if (!response.ok) throw new Error(String(response.status));
  } catch (error) {
    errorUntil = Date.now() + 3000;
  }

  loadToday();
}

function greeting() {
  const hour = new Date().getHours();
  const part = hour < 12 ? "Good morning" : hour < 18 ? "Good afternoon" : "Good evening";
  return part + ", sir.";
}

function setNet(online) {
  $("net-dot").className = "dot " + (online ? "on" : "off");
  $("net-text").textContent = online ? "ONLINE" : "OFFLINE";
  $("status").textContent = online ? "• ONLINE" : "• OFFLINE";
  $("status").className = "status" + (online ? "" : " off");
}

function showToast(text) {
  const toast = $("toast");
  toast.textContent = text;
  toast.classList.remove("hidden");
  setTimeout(() => toast.classList.add("hidden"), 5000);
}

function beep() {
  try {
    const ctx = new (window.AudioContext || window.webkitAudioContext)();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.frequency.value = 880;
    gain.gain.value = 0.05;
    osc.start();
    osc.stop(ctx.currentTime + 0.4);
  } catch (error) {
    /* sound is optional */
  }
}

/* ---------- header: clock, battery, internet ---------- */

function tickClock() {
  const now = new Date();
  $("clock").textContent = now.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  $("date").textContent = now.toLocaleDateString([], {
    weekday: "short", day: "numeric", month: "short", year: "numeric",
  });
  $("sched-day").textContent = now.toLocaleDateString([], {
    weekday: "short", day: "numeric", month: "short",
  });
}

function initWifi() {
  const update = () => $("wifi").classList.toggle("off", !navigator.onLine);
  window.addEventListener("online", update);
  window.addEventListener("offline", update);
  update();
}

async function initBattery() {
  if (!navigator.getBattery) {
    $("bat").style.display = "none";
    return;
  }

  try {
    const battery = await navigator.getBattery();
    const update = () => {
      const percent = Math.round(battery.level * 100);
      $("bat-text").textContent = percent + "%" + (battery.charging ? " ⚡" : "");
      $("bat-fill").style.width = percent + "%";
      $("bat-fill").style.background = percent <= 20 && !battery.charging ? "#ff5c5c" : "#2bff9a";
    };
    update();
    battery.addEventListener("levelchange", update);
    battery.addEventListener("chargingchange", update);
  } catch (error) {
    $("bat").style.display = "none";
  }
}

/* ---------- chat drawer ---------- */

function openDrawer(prefill) {
  $("drawer").classList.remove("hidden");
  const input = $("chat-input");
  if (prefill) input.value = prefill;
  input.focus();
}

function addMessage(who, text) {
  const box = $("messages");
  const div = document.createElement("div");
  div.className = "msg " + who;
  const label = document.createElement("small");
  label.textContent = who.toUpperCase();
  div.appendChild(label);
  div.appendChild(document.createTextNode(text));
  box.appendChild(div);
  box.scrollTop = box.scrollHeight;

  if (who === "friday") {
    $("bubble-text").textContent = text.length > 170 ? text.slice(0, 170) + "..." : text;
  }
}

/* ---------- live state: orb, messages, agent plan ---------- */

function renderPlan(plan) {
  const key = JSON.stringify(plan);
  if (key === lastPlanKey) return;
  lastPlanKey = key;

  const box = $("task-monitor");
  box.textContent = "";
  if (!plan) return;

  const title = document.createElement("div");
  title.className = "plan-goal";
  title.textContent = "Agent plan: " + plan.goal;
  box.appendChild(title);

  const icons = { pending: "○", running: "●", done: "✓", failed: "✕", waiting: "?", skipped: "–" };

  plan.steps.forEach((step) => {
    const row = document.createElement("div");
    row.className = "plan-step " + step.status;
    const mark = document.createElement("span");
    mark.className = "step-icon";
    mark.textContent = icons[step.status] || "○";
    const label = document.createElement("span");
    label.textContent = step.label;
    row.appendChild(mark);
    row.appendChild(label);
    box.appendChild(row);
  });

  if (plan.awaiting) {
    const warn = document.createElement("div");
    warn.className = "plan-await";
    warn.textContent = plan.awaiting;
    box.appendChild(warn);
  }

  if (plan.finished) {
    const sum = document.createElement("div");
    sum.className = "plan-summary";
    sum.textContent = "Finished: " + plan.summary;
    box.appendChild(sum);
  }
}

async function refreshState() {
  try {
    const data = await getJSON("/api/state");
    setNet(true);

    const state = Date.now() < errorUntil ? "error" : data.state;
    $("orb-wrap").className = state;
    $("state-label").textContent = state.toUpperCase();

    const last = data.messages.length ? data.messages[data.messages.length - 1].id : 0;
    if (last < lastId) {
      $("messages").textContent = "";
      lastId = 0;
    }

    for (const message of data.messages) {
      if (message.id > lastId) {
        addMessage(message.who, message.text);
        lastId = message.id;
      }
    }

    renderPlan(data.plan);
  } catch (error) {
    setNet(false);
  }
}

/* ---------- today's data: schedule, tasks, stats ---------- */

function renderSchedule(slots) {
  const key = JSON.stringify(slots);
  if (key === lastScheduleKey) return;
  lastScheduleKey = key;

  const box = $("schedule");
  box.textContent = "";

  if (!slots.length) {
    const empty = document.createElement("p");
    empty.className = "dim";
    empty.textContent = "Nothing scheduled today.";
    box.appendChild(empty);
    return;
  }

  slots.forEach((slot) => {
    const row = document.createElement("div");
    row.className = "slot " + slot.status;

    const time = document.createElement("div");
    time.className = "time";
    time.textContent = slot.start + " - " + slot.end;

    const dotcol = document.createElement("div");
    dotcol.className = "dotcol";
    dotcol.appendChild(document.createElement("i"));

    const title = document.createElement("div");
    title.className = "title";
    const head = slot.title.split(":");
    title.appendChild(document.createTextNode(head[0]));
    if (head.length > 1) {
      const sub = document.createElement("div");
      sub.className = "sub";
      sub.textContent = head.slice(1).join(":").trim();
      title.appendChild(sub);
    }

    row.appendChild(time);
    row.appendChild(dotcol);
    row.appendChild(title);

    if (slot.status === "now" || slot.status === "next") {
      const badge = document.createElement("span");
      badge.className = "badge" + (slot.status === "next" ? " next" : "");
      badge.textContent = slot.status === "now" ? "ON NOW" : "NEXT";
      row.appendChild(badge);
    } else if (slot.status === "done") {
      const tick = document.createElement("span");
      tick.className = "check";
      tick.textContent = "✓";
      row.appendChild(tick);
    }

    box.appendChild(row);
  });

  const current = box.querySelector(".now");
  if (current) current.scrollIntoView({ block: "center" });
}

function renderTasks(data) {
  const box = $("tasks");
  box.textContent = "";

  const items = [];
  data.plan.forEach((p) => items.push({ kind: "plan", id: p.id, text: p.text, at: p.at, done: p.done }));
  data.tasks.forEach((t) => items.push({ kind: "task", id: t.id, text: t.text, at: null, done: false }));

  if (!items.length) {
    const empty = document.createElement("p");
    empty.className = "dim";
    empty.textContent = "No tasks. Add one below, or say: plan tomorrow.";
    box.appendChild(empty);
  }

  items.forEach((item) => {
    const row = document.createElement("div");
    row.className = "task" + (item.done ? " done" : "");

    const check = document.createElement("input");
    check.type = "checkbox";
    check.checked = item.done;
    check.disabled = item.done;
    check.addEventListener("change", () => {
      send(item.kind === "plan" ? "Complete plan item " + item.id : "Complete task " + item.id);
    });

    const text = document.createElement("span");
    text.className = "t";
    text.textContent = item.text;

    const kind = document.createElement("span");
    kind.className = "kind" + (item.kind === "task" ? " task-k" : "");
    kind.textContent = item.kind === "plan" ? "PLAN" : "TASK";

    row.appendChild(check);
    row.appendChild(text);

    if (item.at) {
      const when = document.createElement("span");
      when.className = "tag-time";
      when.textContent = item.at;
      row.appendChild(when);
    }

    row.appendChild(kind);
    box.appendChild(row);
  });

  const total = data.progress.total + data.tasks.length;
  $("task-progress").textContent = data.progress.done + "/" + total + " done";
  $("st-plan").textContent = data.progress.done + "/" + data.progress.total;
  $("st-tasks").textContent = String(data.tasks.length);
}

async function loadToday() {
  try {
    const data = await getJSON("/api/today");
    renderSchedule(data.slots);
    renderTasks(data);

    const ok = data.tools && data.tools.ollama;
    $("sys").textContent = ok ? "ALL SYSTEMS NOMINAL" : "AI ENGINE OFFLINE";
    $("sys").className = ok ? "ok" : "bad";
  } catch (error) {
    $("sys").textContent = "CHECKING SYSTEMS";
    $("sys").className = "";
  }
}

/* ---------- focus timer (sessions are saved in this window for now) ---------- */

let mode = "focus";
let total = MODES.focus.min * 60;
let remaining = total;
let endAt = null;
let timerId = null;
let cycle = 0;

function buildTicks() {
  const group = $("ticks");
  for (let i = 0; i < 60; i++) {
    const angle = (i * 6 * Math.PI) / 180;
    const major = i % 5 === 0;
    const r1 = major ? 93 : 95.5;
    const r2 = 99;
    const line = document.createElementNS(NS, "line");
    line.setAttribute("x1", (100 + r1 * Math.sin(angle)).toFixed(2));
    line.setAttribute("y1", (100 - r1 * Math.cos(angle)).toFixed(2));
    line.setAttribute("x2", (100 + r2 * Math.sin(angle)).toFixed(2));
    line.setAttribute("y2", (100 - r2 * Math.cos(angle)).toFixed(2));
    if (major) line.setAttribute("class", "major");
    group.appendChild(line);
  }
}

function focusKey() {
  return "friday_focus_" + new Date().toLocaleDateString("en-CA");
}

function loadFocus() {
  try {
    return JSON.parse(localStorage.getItem(focusKey())) || { sessions: 0, seconds: 0 };
  } catch (error) {
    return { sessions: 0, seconds: 0 };
  }
}

function saveFocus(value) {
  try {
    localStorage.setItem(focusKey(), JSON.stringify(value));
  } catch (error) {
    /* storage can be unavailable */
  }
}

function fmt(seconds) {
  const m = Math.floor(seconds / 60);
  const s = seconds % 60;
  return String(m).padStart(2, "0") + ":" + String(s).padStart(2, "0");
}

function renderTimer() {
  $("timer-time").textContent = fmt(remaining);
  $("timer-label").textContent = MODES[mode].label;
  const fraction = total ? remaining / total : 0;
  $("ring-fg").style.strokeDashoffset = String(100 * (1 - fraction));
  $("btn-toggle").textContent = endAt ? "❚❚" : "▶";

  document.querySelectorAll("#tabs button").forEach((button) => {
    button.classList.toggle("active", button.dataset.mode === mode);
  });

  const focus = loadFocus();
  $("pomo-count").textContent = "Sessions today: " + focus.sessions;
  $("st-sessions").textContent = String(focus.sessions);
  $("st-focus").textContent = Math.round(focus.seconds / 60) + "m";
}

function setMode(next) {
  clearInterval(timerId);
  endAt = null;
  mode = next;
  total = MODES[next].min * 60;
  remaining = total;
  renderTimer();
}

function tick() {
  remaining = Math.max(0, Math.round((endAt - Date.now()) / 1000));
  if (remaining <= 0) {
    finishSession();
    return;
  }
  renderTimer();
}

function startTimer() {
  if (endAt) return;
  endAt = Date.now() + remaining * 1000;
  timerId = setInterval(tick, 250);
  renderTimer();
}

function pauseTimer() {
  if (!endAt) return;
  remaining = Math.max(0, Math.round((endAt - Date.now()) / 1000));
  endAt = null;
  clearInterval(timerId);
  renderTimer();
}

function finishSession() {
  clearInterval(timerId);
  endAt = null;
  beep();

  if (mode === "focus") {
    const focus = loadFocus();
    focus.sessions += 1;
    focus.seconds += total;
    saveFocus(focus);
    cycle += 1;
    showToast("Focus session complete. Take a break.");
    setMode(cycle % 4 === 0 ? "long" : "short");
  } else {
    showToast("Break over. Ready to focus?");
    setMode("focus");
  }
}

/* ---------- wiring ---------- */

function init() {
  $("greet").textContent = greeting();
  buildTicks();

  const toolsBox = $("tools");
  TOOLS.forEach(([name, command, iconName]) => {
    const button = document.createElement("button");
    button.appendChild(icon(iconName));
    const label = document.createElement("span");
    label.textContent = name;
    button.appendChild(label);
    button.addEventListener("click", () => send(command));
    toolsBox.appendChild(button);
  });

  document.querySelectorAll(".quick button").forEach((button) => {
    button.addEventListener("click", () => {
      const act = button.dataset.act;
      if (act === "ask") openDrawer();
      if (act === "summarize") openDrawer("Summarize this: ");
      if (act === "solve") openDrawer("Solve: ");
      if (act === "plan") send("What's my plan today?");
      if (act === "motivate") send("Give me a short motivating message for my studies.");
    });
  });

  $("drawer-close").addEventListener("click", () => $("drawer").classList.add("hidden"));

  const submitChat = () => {
    const input = $("chat-input");
    const text = input.value.trim();
    if (!text) return;
    input.value = "";
    send(text);
  };
  $("chat-send").addEventListener("click", submitChat);
  $("chat-input").addEventListener("keydown", (event) => {
    if (event.key === "Enter") submitChat();
    if (event.key === "Escape") $("drawer").classList.add("hidden");
  });

  $("task-input").addEventListener("keydown", (event) => {
    if (event.key !== "Enter") return;
    const text = event.target.value.trim();
    if (!text) return;
    event.target.value = "";
    send("Add task " + text);
  });

  document.querySelectorAll("#tabs button").forEach((button) => {
    button.addEventListener("click", () => setMode(button.dataset.mode));
  });
  $("btn-toggle").addEventListener("click", () => (endAt ? pauseTimer() : startTimer()));
  $("btn-reset").addEventListener("click", () => setMode(mode));
  $("btn-skip").addEventListener("click", () => finishSession());

  tickClock();
  setInterval(tickClock, 1000);
  initWifi();
  initBattery();
  renderTimer();
  refreshState();
  setInterval(refreshState, 500);
  loadToday();
  setInterval(loadToday, 15000);
}

init();