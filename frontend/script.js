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