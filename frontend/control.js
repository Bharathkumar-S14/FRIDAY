// control.js - System & Control page. Reads real status from the local server.

const $ = (id) => document.getElementById(id);

let modelKey = "";
let busy = false;

async function getJSON(path) {
  const response = await fetch(path);
  if (!response.ok) throw new Error(String(response.status));
  return response.json();
}

async function postJSON(path, body) {
  const response = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!response.ok) throw new Error(String(response.status));
  return response.json();
}

function toast(text) {
  const box = $("toast");
  box.textContent = text;
  box.classList.remove("hidden");
  setTimeout(() => box.classList.add("hidden"), 6000);
}

function setGauge(id, percent, text, sub) {
  const root = $(id);
  const value = Math.max(0, Math.min(100, percent));
  const fg = root.querySelector(".gfg");
  fg.style.strokeDashoffset = String(100 - value);
  fg.classList.toggle("warn", value >= 85);
  root.querySelector(".gval").textContent = text;
  root.querySelector(".gsub").textContent = sub;
}

function addService(box, label, text, level) {
  const row = document.createElement("div");
  row.className = "srow2";
  const name = document.createElement("span");
  name.textContent = label;
  const pill = document.createElement("span");
  pill.className = "state-pill " + level;
  pill.textContent = text;
  row.appendChild(name);
  row.appendChild(pill);
  box.appendChild(row);
}

function renderModels(ollama) {
  const key = JSON.stringify([ollama.models, ollama.active]);
  if (key === modelKey) return;
  modelKey = key;

  const select = $("model-select");
  select.textContent = "";

  if (!ollama.models.length) {
    const option = document.createElement("option");
    option.textContent = "No models found";
    select.appendChild(option);
    return;
  }

  ollama.models.forEach((name) => {
    const option = document.createElement("option");
    option.value = name;
    option.textContent = name + (name === ollama.active ? "  (active)" : "");
    option.selected = name === ollama.active;
    select.appendChild(option);
  });
}

function render(s) {
  setGauge("g-cpu", s.cpu, Math.round(s.cpu) + "%", "All cores");
  setGauge("g-mem", s.memory.percent, Math.round(s.memory.percent) + "%",
    s.memory.used_gb + " / " + s.memory.total_gb + " GB");
  setGauge("g-disk", s.disk.percent, Math.round(s.disk.percent) + "%",
    s.disk.free_gb + " GB free");

  if (s.battery) {
    setGauge("g-bat", s.battery.percent, s.battery.percent + "%",
      s.battery.plugged ? "Plugged in" : "On battery");
  } else {
    setGauge("g-bat", 0, "--", "No battery found");
  }

  $("proc").textContent = s.processes + " processes";

  const box = $("services");
  box.textContent = "";

  if (!s.ollama.online) {
    addService(box, "Ollama engine", "OFFLINE", "bad");
  } else if (s.ollama.loaded.length) {
    addService(box, "Ollama engine", "RUNNING: " + s.ollama.loaded[0], "ok");
  } else {
    addService(box, "Ollama engine", "ONLINE, IDLE", "ok");
  }

  const voiceLevel = s.voice === "ready" ? "ok" : s.voice === "paused" ? "warn" : "bad";
  addService(box, "Voice (push-to-talk)", s.voice.toUpperCase(), voiceLevel);

  Object.entries(s.databases).forEach(([name, ok]) => {
    if (ok === null) addService(box, "Database: " + name, "NOT CREATED YET", "warn");
    else addService(box, "Database: " + name, ok ? "CONNECTED" : "ERROR", ok ? "ok" : "bad");
  });

  renderModels(s.ollama);

  if (!busy) {
    const mic = $("t-mic");
    mic.disabled = s.voice === "not running";
    mic.checked = s.voice === "ready";
  }
}

async function refresh() {
  try {
    render(await getJSON("/api/system"));
    $("net-dot").className = "dot on";
    $("net-text").textContent = "ONLINE";
  } catch (error) {
    $("net-dot").className = "dot off";
    $("net-text").textContent = "OFFLINE";
  }
}

async function loadLogin() {
  try {
    const data = await getJSON("/api/login");
    const box = $("t-login");
    if (data.enabled === null) {
      box.disabled = true;
      toast("Could not read login items. Allow Terminal to control System Events if macOS asks.");
    } else {
      box.checked = data.enabled;
    }
  } catch (error) {
    $("t-login").disabled = true;
  }
}

function tickClock() {
  const now = new Date();
  $("clock").textContent = now.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  $("date").textContent = now.toLocaleDateString([], {
    weekday: "short", day: "numeric", month: "short", year: "numeric",
  });
}

function init() {
  $("t-login").addEventListener("change", async (event) => {
    busy = true;
    try {
      const data = await postJSON("/api/login", { enabled: event.target.checked });
      if (data.enabled === null) throw new Error("no access");
      event.target.checked = data.enabled;
      toast(data.enabled ? "FRIDAY will start when you log in." : "FRIDAY will no longer start at login.");
    } catch (error) {
      event.target.checked = !event.target.checked;
      toast("Could not change the login item. Allow Terminal to control System Events, then try again.");
    }
    busy = false;
  });

  $("t-mic").addEventListener("change", async (event) => {
    busy = true;
    try {
      const data = await postJSON("/api/mic", { enabled: event.target.checked });
      if (data.enabled === null) throw new Error("voice not running");
      event.target.checked = data.enabled;
      toast(data.enabled ? "Push-to-talk is on." : "Push-to-talk is paused.");
    } catch (error) {
      event.target.checked = !event.target.checked;
      toast("Could not change the microphone setting.");
    }
    busy = false;
  });

  $("model-use").addEventListener("click", async () => {
    const name = $("model-select").value;
    if (!name) return;

    try {
      const data = await postJSON("/api/model", { name });
      if (!data.ok) {
        $("model-note").textContent = data.error;
      } else if (data.restart) {
        $("model-note").textContent =
          "Saved. To apply it: menu bar icon, Quit FRIDAY, then open FRIDAY again.";
      } else {
        $("model-note").textContent = "That model is already active.";
      }
    } catch (error) {
      $("model-note").textContent = "Could not save the choice.";
    }
  });

  tickClock();
  setInterval(tickClock, 1000);
  loadLogin();
  refresh();
  setInterval(refresh, 2000);
}

init();