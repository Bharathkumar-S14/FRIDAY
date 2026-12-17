const core = document.getElementById("core");
const label = document.getElementById("state-label");
const bars = document.getElementById("bars");
const messages = document.getElementById("messages");
const clock = document.getElementById("clock");

for (let i = 0; i < 24; i++) {
  const bar = document.createElement("span");
  bar.style.animationDelay = (i * 0.05) + "s";
  bars.appendChild(bar);
}

function setState(state) {
  core.className = state;
  label.textContent = state.toUpperCase();
  bars.classList.toggle("active", state === "listening" || state === "speaking");
}

function addMessage(who, text) {
  const div = document.createElement("div");
  div.className = "msg " + who;
  div.innerHTML = "<small>" + who.toUpperCase() + "</small>";
  div.appendChild(document.createTextNode(text));
  messages.appendChild(div);
  messages.scrollTop = messages.scrollHeight;
}

let lastId = 0;

async function refresh() {
  try {
    const response = await fetch("/api/state");
    const data = await response.json();
    setState(data.state);
    renderPlan(data.plan);
    for (const m of data.messages) {
      if (m.id > lastId) {
        addMessage(m.who, m.text);
        lastId = m.id;
      }
    }
  } catch (error) {
    label.textContent = "OFFLINE";
  }
}

setInterval(refresh, 500);
refresh();

setInterval(() => { clock.textContent = new Date().toLocaleTimeString(); }, 1000);

let lastPlan = "";

function renderPlan(plan) {
  const key = JSON.stringify(plan);
  if (key === lastPlan) return;
  lastPlan = key;

  const box = document.getElementById("task-monitor");
  box.textContent = "";

  if (!plan) {
    const p = document.createElement("p");
    p.className = "muted";
    p.textContent = "No active tasks";
    box.appendChild(p);
    return;
  }

  const title = document.createElement("div");
  title.className = "plan-goal";
  title.textContent = plan.goal;
  box.appendChild(title);

  const icons = { pending: "○", running: "●", done: "✓",
                  failed: "✕", waiting: "?", skipped: "–" };

  plan.steps.forEach((step) => {
    const row = document.createElement("div");
    row.className = "plan-step " + step.status;
    const icon = document.createElement("span");
    icon.className = "step-icon";
    icon.textContent = icons[step.status] || "○";
    const label = document.createElement("span");
    label.textContent = step.label;
    row.appendChild(icon);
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
