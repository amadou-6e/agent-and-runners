const backend = document.querySelector("#backend");
const transcript = document.querySelector("#transcript");
const form = document.querySelector("#composer");
const prompt = document.querySelector("#prompt");
const send = document.querySelector("#send");
const reset = document.querySelector("#new");
const status = document.querySelector("#status");
const fragment = location.hash.slice(1);
if (fragment) {
  sessionStorage.setItem("chat-capability", fragment);
  history.replaceState(null, "", "/");
}
const token = sessionStorage.getItem("chat-capability");
let connected = false;
let failed = false;
let selectedBackend;
const drafts = new Map();

async function request(path, data) {
  const headers = { Authorization: "Bearer " + token };
  const options = { headers };
  if (data !== undefined) {
    headers["Content-Type"] = "application/json";
    options.method = "POST";
    options.body = JSON.stringify(data);
  }
  const response = await fetch(path, options);
  const body = await response.json();
  if (!response.ok) throw new Error(body.error);
  return body;
}

function busy(value, message = "") {
  backend.disabled = reset.disabled = value || !connected;
  send.disabled = prompt.disabled = value || !connected || failed;
  status.textContent = message;
}

function render(state) {
  failed = state.failed;
  transcript.replaceChildren(...state.messages.map(message => {
    const row = document.createElement("article");
    const speaker = document.createElement("strong");
    const text = document.createElement("p");
    row.className = "message " + message.role;
    speaker.textContent = message.role === "user" ? "You" : backend.selectedOptions[0].textContent;
    text.textContent = message.text;
    row.append(speaker, text);
    return row;
  }));
}

async function loadChat() {
  render(await request("/api/chat?backend=" + encodeURIComponent(backend.value)));
}

function failureMessage(error) {
  return error instanceof Error ? error.message : "The request failed.";
}

async function selectChat() {
  busy(true, "Loading chat…");
  transcript.replaceChildren();
  try {
    await loadChat();
    busy(false, failed ? "The last turn was unconfirmed. Start a new chat to continue." : "");
  } catch (error) {
    failed = true;
    busy(false, failureMessage(error));
  }
}

backend.addEventListener("change", () => {
  drafts.set(selectedBackend, prompt.value);
  selectedBackend = backend.value;
  prompt.value = drafts.get(selectedBackend) || "";
  selectChat();
});
reset.addEventListener("click", async () => {
  busy(true, "Starting a new chat…");
  try {
    render(await request("/api/reset", { backend: backend.value }));
    form.reset();
    busy(false);
    prompt.focus();
  } catch (error) {
    busy(false, failureMessage(error));
  }
});

form.addEventListener("submit", async event => {
  event.preventDefault();
  const text = prompt.value;
  if (send.disabled || !text.trim()) return;
  busy(true, "Waiting for " + backend.selectedOptions[0].textContent + "…");
  try {
    render(await request("/api/turn", { backend: backend.value, prompt: text }));
    prompt.value = "";
    busy(false);
    prompt.focus();
    transcript.lastElementChild?.scrollIntoView({ block: "nearest" });
  } catch (error) {
    failed = true;
    busy(false, failureMessage(error));
  }
});

async function start() {
  try {
    const { backends } = await request("/api/backends");
    if (!backends.length) throw new Error("No backends are available.");
    backend.replaceChildren(...backends.map(item => new Option(item.label, item.id)));
    selectedBackend = backend.value;
    connected = true;
    await selectChat();
  } catch (error) {
    busy(false, failureMessage(error));
  }
}
start();
