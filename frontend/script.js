// script.js - FRIDAY Study Hub. Reads live data from the local FRIDAY server.

const $ = (id) => document.getElementById(id);
const NS = "http://www.w3.org/2000/svg";
const GOAL_MIN = 90; // daily focus goal in minutes: a target you can change here
const FOCUS_SECONDS = 25 * 60;
const BREAK_SECONDS = 5 * 60;

let errorUntil = 0;
let lastId = 0;
let lastYou = "";
let lastBot = "";
let voiceState = "standby";
let micOn = null;
let memoryList = [];
const seen = {};

/* ---------- helpers ---------- */

function el(tag, cls, text) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text !== undefined) node.textContent = text;
  return node;
}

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

async function postJSON(path, body) {
  const response = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body || {}),
  });
  if (!response.ok) throw new Error(String(response.status));
  return response.json();
}

async function send(text) {
  text = String(text || "").trim();
  if (!text) return;

  try {
    await postJSON("/api/chat", { text });
  } catch (error) {
    errorUntil = Date.now() + 3000;
  }

  loadToday();
  loadOverview();
}

function greeting() {
  const hour = new Date().getHours();
  const part = hour < 12 ? "Good morning" : hour < 18 ? "Good afternoon" : "Good evening";
  return part + ", sir.";
}

function toast(text) {
  const box = $("toast");
  box.textContent = text;
  box.classList.remove("hidden");
  setTimeout(() => box.classList.add("hidden"), 5000);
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

/* ---------- header ---------- */

function tickClock() {
  const now = new Date();
  $("clock").textContent = now.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  $("date").textContent = now.toLocaleDateString([], {
    weekday: "short", day: "numeric", month: "short", year: "numeric",
  });
  $("br-date").textContent = now.toLocaleDateString([], {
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
  const div = el("div", "msg " + who);
  div.appendChild(el("small", "", who.toUpperCase()));
  div.appendChild(document.createTextNode(text));
  box.appendChild(div);
  box.scrollTop = box.scrollHeight;
}

/* ---------- voice strip ---------- */

function updateVoiceBar() {
  const labels = {
    standby: "PUSH-TO-TALK READY: HOLD RIGHT OPTION",
    listening: "LISTENING...",
    thinking: "THINKING...",
    speaking: "SPEAKING...",
    error: "SOMETHING WENT WRONG",
  };

  let text = labels[voiceState] || "READY";
  if (micOn === false) text = "MICROPHONE MUTED";
  if (micOn === null) text = "VOICE ENGINE OFFLINE";

  $("vb-mode").textContent = text;
  $("vb-dot").className = "dot " + (micOn === true ? "on" : "off");
  $("vb-mute").textContent = micOn === false ? "Unmute" : "Mute";
  $("vb-you").textContent = lastYou ? lastYou.slice(0, 120) : "-";
  $("vb-bot").textContent = lastBot ? lastBot.slice(0, 160) : "-";
  $("vb-bot").title = lastBot;
}

async function setMic(enabled) {
  try {
    const data = await postJSON("/api/mic", { enabled });
    if (data.enabled === null) throw new Error("voice not running");
    micOn = data.enabled;
    toast(micOn ? "Push-to-talk is on." : "Push-to-talk is muted.");
  } catch (error) {
    toast("Could not change the microphone setting.");
  }
  $("t-mic").checked = micOn === true;
  updateVoiceBar();
}

/* ---------- live state: messages and agent plan ---------- */

function renderPlan(plan) {
  const key = JSON.stringify(plan);
  if (key === seen.plan) return;
  seen.plan = key;

  const box = $("agent-plan");
  box.textContent = "";
  if (!plan) return;

  box.appendChild(el("div", "plan-goal", "Plan: " + plan.goal));

  const icons = { pending: "○", running: "●", done: "✓", failed: "✕", waiting: "?", skipped: "–" };

  plan.steps.forEach((step) => {
    const row = el("div", "plan-step " + step.status);
    row.appendChild(el("span", "step-icon", icons[step.status] || "○"));
    row.appendChild(el("span", "", step.label));
    box.appendChild(row);
  });

  if (plan.awaiting) box.appendChild(el("div", "plan-await", plan.awaiting));
  if (plan.finished) box.appendChild(el("div", "plan-summary", "Finished: " + plan.summary));
}

async function refreshState() {
  try {
    const data = await getJSON("/api/state");
    $("net-dot").className = "dot on";
    $("net-text").textContent = "ONLINE";

    voiceState = Date.now() < errorUntil ? "error" : data.state;
    document.body.dataset.state = voiceState;

    const last = data.messages.length ? data.messages[data.messages.length - 1].id : 0;
    if (last < lastId) {
      $("messages").textContent = "";
      lastId = 0;
    }

    for (const message of data.messages) {
      if (message.id > lastId) {
        addMessage(message.who, message.text);
        if (message.who === "you") lastYou = message.text;
        else lastBot = message.text;
        lastId = message.id;
      }
    }

    renderPlan(data.plan);

    const working = voiceState !== "standby" ||
      (data.plan && !data.plan.finished);
    $("ag-state").textContent = working ? "WORKING" : "IDLE";
    $("ag-state").className = "state-pill " + (working ? "warn" : "ok");

    updateVoiceBar();
  } catch (error) {
    $("net-dot").className = "dot off";
    $("net-text").textContent = "OFFLINE";
  }
}

/* ---------- today: briefing and schedule ---------- */

function categoryOf(title) {
  const t = title.toLowerCase();
  if (t.includes("cricket")) return "orange";
  if (t.includes("college") || t.includes("class")) return "blue";
  if (t.includes("study")) return "purple";
  if (t.includes("coding") || t.includes("data science") || t.includes("ai and")) return "green";
  if (t.includes("sleep") || t.includes("wind down")) return "indigo";
  if (["dinner", "lunch", "break", "rest", "quality", "wake"].some((w) => t.includes(w))) return "teal";
  return "blue";
}

function renderSchedule(slots) {
  const key = JSON.stringify(slots);
  if (key === seen.sched) return;
  seen.sched = key;

  const box = $("schedule");
  box.textContent = "";

  if (!slots.length) {
    box.appendChild(el("p", "dim", "Nothing scheduled today."));
    return;
  }

  slots.forEach((slot) => {
    const row = el("div", "blk c-" + categoryOf(slot.title) + " " + slot.status);
    const left = el("div", "bt");
    const head = slot.title.split(":");
    left.appendChild(el("div", "bt-title", head[0]));
    if (head.length > 1) left.appendChild(el("div", "bt-sub", head.slice(1).join(":").trim()));
    row.appendChild(left);

    if (slot.status === "now") row.appendChild(el("span", "badge", "ON NOW"));
    else if (slot.status === "next") row.appendChild(el("span", "badge next", "NEXT"));
    else if (slot.status === "done") row.appendChild(el("span", "tick", "✓"));

    row.appendChild(el("div", "btime", slot.start + " - " + slot.end));
    box.appendChild(row);
  });

  const current = box.querySelector(".now");
  if (current) box.scrollTop = Math.max(0, current.offsetTop - box.clientHeight / 3);
}

function renderBriefing(data) {
  const slots = data.slots;
  const done = slots.filter((s) => s.status === "done").length;
  const now = slots.find((s) => s.status === "now");
  const next = slots.find((s) => s.status === "next");

  $("br-greet").textContent = greeting();

  let line = slots.length
    ? "You have " + slots.length + " blocks today, " + done + " done."
    : "Nothing is scheduled today.";
  if (now) line += " Now: " + now.title.split(":")[0] + ".";
  $("br-line").textContent = line;

  const chips = $("br-chips");
  chips.textContent = "";

  chips.appendChild(el("div", "chip blue", next
    ? "NEXT " + next.start + "  " + next.title.split(":")[0]
    : "NO MORE BLOCKS TODAY"));

  chips.appendChild(el("div", "chip " + (data.tasks.length ? "red" : "blue"),
    data.tasks.length + " TASKS PENDING"));

  chips.appendChild(el("div", "chip orange", data.progress.total
    ? data.progress.done + "/" + data.progress.total + " PLAN ITEMS DONE"
    : "NO PLAN ITEMS TODAY"));
}

function renderTasks(data) {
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

async function loadToday() {
  try {
    const data = await getJSON("/api/today");
    renderSchedule(data.slots);
    renderBriefing(data);
    renderTasks(data);

    const ok = data.tools && data.tools.ollama;
    $("sys").textContent = ok ? "ALL SYSTEMS NOMINAL" : "AI ENGINE OFFLINE";
    $("sys").className = ok ? "ok" : "bad";
  } catch (error) {
    $("sys").textContent = "CHECKING SYSTEMS";
    $("sys").className = "";
  }
}

/* ---------- overview: documents, memory, agent activity ---------- */

function agentOf(action) {
  if (action.startsWith("agent_")) return ["FRIDAY Core", "core"];
  if (/search|summar|research|ask_notes/.test(action)) return ["Research Agent", "research"];
  if (/task|reminder|plan|timetable|daily|project|study/.test(action)) return ["Planner Agent", "planner"];
  if (/file|folder|delete|script/.test(action)) return ["File Agent", "files"];
  if (/open_app|volume|mute|music|routine|microphone|login|model/.test(action)) return ["Desktop Agent", "desktop"];
  return ["FRIDAY Core", "core"];
}

function renderActivity(items) {
  const key = JSON.stringify(items);
  if (key === seen.act) return;
  seen.act = key;

  const box = $("agent-list");
  box.textContent = "";

  if (!items.length) {
    box.appendChild(el("p", "dim small", "No actions yet. Ask FRIDAY to do something."));
    return;
  }

  items.forEach((item) => {
    const [label, kind] = agentOf(item.action);
    const bad = /fail|error|refus|blocked|no results|not found|timeout|stopped/i.test(item.result);
    const text = item.action.replace(/_/g, " ") + (item.detail ? ": " + item.detail : "");

    const row = el("div", "arow");
    row.appendChild(el("span", "tm", item.time));
    row.appendChild(el("span", "tx", text));
    row.appendChild(el("span", "atag " + kind, label.toUpperCase()));
    row.appendChild(el("span", "astat " + (bad ? "bad" : "good"), bad ? "Attention" : "Completed"));
    box.appendChild(row);
  });
}

function renderDocs(names) {
  const key = JSON.stringify(names);
  if (key === seen.docs) return;
  seen.docs = key;

  const box = $("docs-list");
  box.textContent = "";

  if (!names.length) {
    box.appendChild(el("p", "dim small",
      "No files yet. Copy PDFs, text or markdown files into the notes folder inside FRIDAY_workspace."));
    return;
  }

  names.forEach((name) => {
    const chip = el("button", "chip", name);
    chip.title = "Summarize this file";
    chip.addEventListener("click", () => openDrawer("Summarize file notes/" + name));
    box.appendChild(chip);
  });
}

function renderMemories() {
  const query = $("mem-search").value.trim().toLowerCase();
  const box = $("mem-list");
  box.textContent = "";

  const items = memoryList.filter((m) => !query || m.toLowerCase().includes(query));

  if (!items.length) {
    box.appendChild(el("p", "dim small", memoryList.length ? "No match." : "No memories saved yet."));
    return;
  }

  items.forEach((text) => {
    const row = el("div", "mem");
    row.appendChild(el("span", "mt", text));

    const del = el("button", "mdel");
    del.title = "Forget this";
    del.appendChild(icon("trash"));
    del.addEventListener("click", () => {
      if (confirm("Forget this memory?\n\n" + text)) send("Forget: " + text);
    });

    row.appendChild(del);
    box.appendChild(row);
  });
}

function renderLearning(learning) {
  const key = JSON.stringify(learning);
  if (key === seen.learn) return;
  seen.learn = key;
  if (!learning) return;
  // DIAL_FROM_LOG: the dial shows today's logged study time.
  const mins = learning.today;
  const dpct = Math.min(100, (mins / GOAL_MIN) * 100);
  $("lr-fg").style.strokeDashoffset = String(100 - dpct);
  $("lr-text").textContent = mins >= 60
    ? Math.floor(mins / 60) + "h " + (mins % 60) + "m"
    : mins + "m";
  $("lr-sub").textContent = "of " + GOAL_MIN + " min study goal today";

  $("lr-meta").textContent = "THIS WEEK: " + learning.week_total +
    " min logged   |   STREAK: " + learning.streak +
    (learning.streak === 1 ? " day" : " days");

  const box = $("subjects");
  box.textContent = "";

  learning.subjects.forEach((s, i) => {
    const pct = Math.min(100, Math.round((s.minutes / s.target) * 100));
    const row = el("div", "subj s" + (i % 6));
    row.appendChild(el("span", "sn", s.name));

    const track = el("div", "strack");
    const fill = el("i", "sfill");
    fill.style.width = pct + "%";
    track.appendChild(fill);
    row.appendChild(track);

    row.appendChild(el("span", "sp", s.minutes + "/" + s.target + "m"));
    box.appendChild(row);
  });
}

async function loadOverview() {
  try {
    const data = await getJSON("/api/overview");
    renderActivity(data.activity);
    renderDocs(data.docs);
    renderLearning(data.learning);

    if (JSON.stringify(data.memories) !== seen.mem) {
      seen.mem = JSON.stringify(data.memories);
      memoryList = data.memories;
      renderMemories();
    }
  } catch (error) {
    /* the panels keep their last content */
  }
}

/* ---------- system, model, privacy ---------- */

function setGauge(id, percent, text, sub) {
  const root = $(id);
  const value = Math.max(0, Math.min(100, percent));
  const fg = root.querySelector(".gfg");
  fg.style.strokeDashoffset = String(100 - value);
  fg.classList.toggle("warn", value >= 85);
  root.querySelector(".gval").textContent = text;
  root.querySelector(".gsub").textContent = sub;
}

function renderSystem(s) {
  setGauge("g-cpu", s.cpu, Math.round(s.cpu) + "%", "All cores");
  setGauge("g-mem", s.memory.percent, Math.round(s.memory.percent) + "%",
    s.memory.used_gb + " / " + s.memory.total_gb + " GB");
  setGauge("g-disk", s.disk.percent, Math.round(s.disk.percent) + "%", s.disk.free_gb + " GB free");

  if (s.battery) {
    setGauge("g-bat", s.battery.percent, s.battery.percent + "%",
      s.battery.plugged ? "Plugged in" : "On battery");
  } else {
    setGauge("g-bat", 0, "--", "No battery");
  }

  $("proc").textContent = s.processes + " processes";

  $("sys-ollama").textContent = !s.ollama.online ? "Offline"
    : s.ollama.loaded.length ? "Running" : "Online, idle";
  $("sys-voice").textContent = s.voice === "ready" ? "Ready"
    : s.voice === "paused" ? "Muted" : "Not running";

  $("model-name").textContent = s.ollama.active;
  const pill = $("model-pill");
  pill.textContent = !s.ollama.online ? "OFFLINE" : s.ollama.loaded.length ? "RUNNING" : "ACTIVE";
  pill.className = "state-pill " + (s.ollama.online ? "ok" : "bad");

  micOn = s.voice === "ready" ? true : s.voice === "paused" ? false : null;
  $("t-mic").disabled = micOn === null;
  $("t-mic").checked = micOn === true;
  updateVoiceBar();
}

async function loadSystem() {
  try {
    renderSystem(await getJSON("/api/system"));
  } catch (error) {
    /* keep the last readings */
  }
}

/* ---------- focus timer ---------- */

let tMode = "focus";
let tTotal = FOCUS_SECONDS;
let tRemain = FOCUS_SECONDS;
let tEnd = null;
let tId = null;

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
  $("mt-time").textContent = fmt(tRemain);
  $("mt-label").textContent = tMode === "focus" ? "FOCUS TIMER" : "BREAK";
  $("mt-toggle").textContent = tEnd ? "❚❚" : "▶";

  const focus = loadFocus();
  const minutes = Math.round(focus.seconds / 60);
  const percent = Math.min(100, (minutes / GOAL_MIN) * 100);
  $("lr-fg").style.strokeDashoffset = String(100 - percent);
  $("lr-text").textContent = minutes + "m";
  $("lr-sub").textContent = "of " + GOAL_MIN + " min focus goal";
  $("lr-sessions").textContent = focus.sessions + " focus sessions today";
}

function setTimerMode(mode) {
  clearInterval(tId);
  tEnd = null;
  tMode = mode;
  tTotal = mode === "focus" ? FOCUS_SECONDS : BREAK_SECONDS;
  tRemain = tTotal;
  renderTimer();
}

function timerTick() {
  tRemain = Math.max(0, Math.round((tEnd - Date.now()) / 1000));
  if (tRemain <= 0) {
    finishTimer();
    return;
  }
  renderTimer();
}

function toggleTimer() {
  if (tEnd) {
    tRemain = Math.max(0, Math.round((tEnd - Date.now()) / 1000));
    tEnd = null;
    clearInterval(tId);
  } else {
    tEnd = Date.now() + tRemain * 1000;
    tId = setInterval(timerTick, 250);
  }
  renderTimer();
}

function finishTimer() {
  clearInterval(tId);
  tEnd = null;
  beep();

  if (tMode === "focus") {
    const focus = loadFocus();
    focus.sessions += 1;
    focus.seconds += tTotal;
    saveFocus(focus);
    toast("Focus session complete. Take a break.");
    setTimerMode("break");
  } else {
    toast("Break over. Ready to focus?");
    setTimerMode("focus");
  }
}

/* ---------- wiring ---------- */

function init() {
  const wave = $("vb-wave");
  for (let i = 0; i < 36; i++) {
    const bar = document.createElement("span");
    bar.style.animationDelay = (i % 7) * 0.08 + "s";
    wave.appendChild(bar);
  }

  document.querySelectorAll("[data-cmd]").forEach((button) => {
    button.addEventListener("click", () => {
      openDrawer();
      send(button.dataset.cmd);
    });
  });

  $("btn-askdocs").addEventListener("click", () => openDrawer("Ask my notes "));

  const command = $("cmd");
  command.addEventListener("keydown", (event) => {
    if (event.key !== "Enter") return;
    const text = command.value.trim();
    if (!text) return;
    command.value = "";
    openDrawer();
    send(text);
  });

  document.addEventListener("keydown", (event) => {
    if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
      event.preventDefault();
      command.focus();
    }
  });

  $("vb-mute").addEventListener("click", () => {
    if (micOn === null) {
      toast("The voice engine is not running.");
      return;
    }
    setMic(micOn === false);
  });

  $("t-mic").addEventListener("change", (event) => setMic(event.target.checked));

  $("vb-listen").addEventListener("click", async () => {
    try {
      const data = await postJSON("/api/listen");
      toast(data.ok ? "Listening for 6 seconds. Speak now." : "Voice is muted or not running.");
    } catch (error) {
      toast("Could not start listening.");
    }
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

  $("mem-search").addEventListener("input", renderMemories);
  $("task-input").addEventListener("keydown", (event) => {
    if (event.key !== "Enter") return;
    const text = event.target.value.trim();
    if (!text) return;
    event.target.value = "";
    send("Add task " + text);
  });
  $("mt-toggle").addEventListener("click", toggleTimer);
  $("mt-reset").addEventListener("click", () => setTimerMode(tMode));

  tickClock();
  setInterval(tickClock, 1000);
  initWifi();
  initBattery();
  renderTimer();
  updateVoiceBar();

  refreshState();
  setInterval(refreshState, 500);
  loadToday();
  setInterval(loadToday, 15000);
  loadOverview();
  setInterval(loadOverview, 6000);
  loadSystem();
  setInterval(loadSystem, 3000);
}

/* ---------- live learning dial (these replace the earlier timer functions) ---------- */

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

  const focusMin = Math.floor(liveFocus.seconds / 60);
  $("lr-sessions").textContent = "Focus timer today: " + focusMin + " min, " +
    liveFocus.sessions + (liveFocus.sessions === 1 ? " session" : " sessions") +
    (tEnd && tMode === "focus" ? " (running)" : "");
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

init();
