"use strict";

const system = document.querySelector("#system");
const refresh = document.querySelector("#refresh");
const feedback = document.querySelector("#feedback");
const statusCard = document.querySelector("#status");
const currentStatus = document.querySelector("#current-status");
const eventTime = document.querySelector("#event-time");

let activeRequest = 0;
let systemsLoaded = false;

function showFeedback(message, state = "") {
  feedback.textContent = message;
  feedback.dataset.state = state;
  feedback.hidden = !message;
  statusCard.hidden = true;
}

async function getJSON(path) {
  const response = await fetch(path, {cache: "no-store"});
  if (!response.ok) throw new Error(`Request failed (${response.status}).`);
  return response.json();
}

async function loadStatus() {
  const requestId = ++activeRequest;
  showFeedback("Loading status…");
  try {
    const data = await getJSON(`/api/systems/${encodeURIComponent(system.value)}/latest`);
    if (requestId !== activeRequest) return;
    if (!data.latest) {
      showFeedback("No events have been received for this system.");
      return;
    }
    const {status, event_time: time} = data.latest;
    currentStatus.textContent = {ok: "OK", warning: "Warning", offline: "Offline"}[status];
    currentStatus.dataset.status = status;
    eventTime.dateTime = time;
    eventTime.textContent = time.replace("T", " ").replace(/Z$|\+00:00$/, "");
    showFeedback("");
    statusCard.hidden = false;
  } catch {
    if (requestId === activeRequest) showFeedback("Could not load the status. Try refreshing.", "error");
  }
}

async function loadSystems() {
  refresh.disabled = true;
  showFeedback("Loading systems…");
  try {
    const systems = await getJSON("/api/systems");
    const options = systems.map((item) => new Option(item.name, item.system_id));
    system.replaceChildren(...options);
    system.disabled = false;
    systemsLoaded = true;
    void loadStatus();
  } catch {
    showFeedback("Could not load the system list. Try refreshing.", "error");
  } finally {
    refresh.disabled = false;
  }
}

system.addEventListener("change", () => void loadStatus());
refresh.addEventListener("click", () => void (systemsLoaded ? loadStatus() : loadSystems()));
void loadSystems();
