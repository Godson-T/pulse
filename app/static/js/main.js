// App entry point: view flow and event wiring.
import * as ui from "./ui.js";
import * as auth from "./auth.js";
import { hasRoom, selectRoom, loadRooms, directory } from "./rooms.js";
import { openSocket, closeSocket, sendFrame } from "./websocket.js";

const { $ } = ui;
let mode = "login";
let submitting = false;
let activeRoom = "";

const sessionExpired = () => logout("Your session expired. Log in again.");

function actionLabel() {
  if (mode === "member") return "Join room";
  return mode === "register" ? "Create account" : "Log in";
}

function setMode(next) {
  mode = next;
  const member = mode === "member";
  const register = mode === "register";
  $("heading").textContent = member ? "Pick a room." :
    register ? "Create your account." : "Join the chat.";
  $("intro").textContent = member ? `Signed in as ${auth.getSession().username}.` :
    register ? "Choose a username and a password." : "Log in and choose your room.";
  $("credentials").hidden = member;
  $("username").disabled = $("password").disabled = member;
  $("roomField").querySelector("label").textContent = member ? "Room name" : "Room name (optional)";
  $("roomField").hidden = $("roomName").disabled = register;
  $("password").autocomplete = register ? "new-password" : "current-password";
  $("submitText").textContent = actionLabel();
  $("switchPrompt").textContent = member ? "Not you?" :
    register ? "Already have an account?" : "New to Pulse?";
  $("switchMode").textContent = member ? "Log out" :
    register ? "Log in" : "Create account";
  ui.formError();
}

const joined = new Map();
let identity = "";
let pending;
let operationTimer;

function showLobby() {
  $("chat").hidden = true;
  $("lobby").hidden = false;
  document.title = "Pulse";
  setMode(auth.getSession() ? "member" : "login");
  loadRooms();
}

function reset() {
  clearTimeout(operationTimer);
  pending = null;
  identity = activeRoom = "";
  joined.clear();
  closeSocket();
  ui.clearStage();
  ui.setConnected(false);
  ui.clearDraft();
  $("log").replaceChildren();
  $("channels").replaceChildren();
  ui.status("Disconnected");
}

function logout(message = "") {
  reset();
  auth.clearSession();
  $("password").value = $("roomName").value = "";
  selectRoom();
  ui.showPassword(false);
  showLobby();
  ui.formError(message);
  $("username").focus();
}

function lost(code) {
  if (code === 1008) return sessionExpired();
  const previous = activeRoom || pending?.room || $("roomName").value;
  reset();
  $("roomName").value = previous;
  selectRoom();
  showLobby();
  ui.formError("Connection lost. Choose a room to reconnect.");
}

function drawChannels() {
  const nav = $("channels");
  nav.replaceChildren();
  const heading = document.createElement("h2");
  heading.textContent = "Your rooms";
  nav.append(heading);
  for (const room of new Set([...joined.keys(), ...directory()])) {
    const button = document.createElement("button");
    const member = joined.has(room);
    button.textContent = member ? "# " + room : "+ Join " + room;
    button.disabled = Boolean(pending);
    if (!member && nav.children.length === joined.size + 1) button.className = "available";
    if (room === activeRoom) button.setAttribute("aria-current", "page");
    button.onclick = () => member ? display(room) : request("join", room);
    nav.append(button);
  }
  $("leave").disabled = Boolean(pending);
}

function display(room) {
  if (joined.has(activeRoom)) joined.get(activeRoom).draft = $("draft").value;
  activeRoom = room;
  const state = joined.get(room);
  ui.enterRoom(room, false);
  for (const frame of state.frames) ui.renderFrame(frame, identity);
  $("log").scrollTop = $("log").scrollHeight;
  $("draft").value = state.draft;
  ui.resizeDraft();
  ui.setConnected(true);
  drawChannels();
  $("draft").focus();
}

function request(type, room) {
  if (!identity || pending) return;
  if (type === "join" && joined.has(room)) return display(room);
  ui.clearStage();
  pending = {type, room};
  if (type === "join") ui.beginJoin(room);
  if (type === "leave") ui.showStage("Leaving #" + room + "…");
  if (!sendFrame(pending)) return lost();
  operationTimer = setTimeout(lost, 10000);
}

function receive(frame) {
  const {type, room, username} = frame;
  if (type === "error") {
    clearTimeout(operationTimer);
    pending = null;
    ui.clearStage();
    ui.setConnected(Boolean(activeRoom));
    if (!activeRoom) return ui.formError(frame.message);
    $("reconnect").hidden = true;
    ui.showBanner(frame.message);
    return;
  }
  // The current protocol echoes operations without a request ID.
  if (pending && pending.room === room && pending.type === type && username === identity) {
    clearTimeout(operationTimer);
    pending = null;
    if (type === "join") {
      const state = {draft:"", frames:[frame]};
      joined.set(room, state);
      ui.reveal(room, () => joined.get(room) === state, () => display(room));
    } else {
      ui.clearStage();
      joined.delete(room);
      activeRoom = "";
      ui.clearDraft();
      $("log").replaceChildren();
      if (joined.size) display(joined.keys().next().value);
      else {
        ui.setConnected(false);
        $("roomName").value = "";
        selectRoom();
        showLobby();
      }
    }
    return;
  }
  if (!joined.has(room) || !["message","join","leave"].includes(type)) return;
  const frames = joined.get(room).frames;
  frames.push(frame);
  if (frames.length > 500) frames.shift();
  if (room === activeRoom) {
    ui.renderFrame(frame, identity);
    if ($("log").childElementCount > 500) $("log").firstElementChild.remove();
  }
}

function connect(room = "") {
  const session = auth.getSession();
  if (!session || session.expires <= Date.now()) return sessionExpired();
  if (identity) return request("join", room);
  ui.status("Connecting…");
  ui.showStage("Connecting…");
  openSocket(session.token, name => {
    identity = name;
    ui.status("Connected");
    ui.clearStage();
    if (room) request("join", room);
    else $("roomName").focus();
  }, receive, lost);
}

$("authForm").onsubmit = async event => {
  event.preventDefault();
  if (submitting) return;
  ui.unlockAudio();
  ui.formError();
  const room = $("roomName").value.trim().toLowerCase();
  if ((mode === "member" || (mode === "login" && room)) && !hasRoom(room)) {
    return ui.formError("Choose a room from the directory.", "roomName");
  }
  if (mode === "member") return connect(room);
  const username = $("username").value.trim();
  const password = $("password").value;
  const registering = mode === "register";
  if (username.length < 3 || username.length > 20) {
    return ui.formError("Use a username between 3 and 20 characters.", "username");
  }
  if (registering && password.length < 8) {
    return ui.formError("Use at least 8 characters.", "password");
  }
  submitting = true;
  $("submit").disabled = $("switchMode").disabled = true;
  $("submitText").textContent = registering ? "Creating account…" : "Logging in…";
  let created = false;
  try {
    if (registering) {
      await auth.register(username, password);
      created = true;
    }
    // The login route returns the JWT as access_token.
    const result = await auth.login(username, password);
    auth.remember(username, result.access_token, sessionExpired);
    $("password").value = "";
    ui.showPassword(false);
    setMode("member");
    if (registering) {
      $("intro").textContent = "Account created. Choose a room to join.";
    }
    connect(registering ? "" : room);
  } catch (error) {
    if (created) setMode("login");
    ui.formError(created ? `Account created. ${error.message}` : error.message);
  } finally {
    submitting = false;
    $("submit").disabled = $("switchMode").disabled = false;
    $("submitText").textContent = actionLabel();
  }
};

$("composer").onsubmit = event => {
  event.preventDefault();
  const message = $("draft").value.trim();
  if (!message || !ui.isConnected() || pending || !joined.has(activeRoom) || !sendFrame({type:"message", room:activeRoom, message})) return;
  // The server echo is displayed, so its username and timestamp are authoritative.
  ui.clearDraft();
  $("draft").focus();
};

$("draft").oninput = () => {
  ui.resizeDraft();
  ui.syncComposer();
};

$("draft").onkeydown = event => {
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    $("composer").requestSubmit();
  }
};

$("sound").onclick = ui.toggleSound;
$("showPassword").onclick = () => ui.showPassword($("password").type === "password");
$("switchMode").onclick = () => {
  if (submitting) return;
  if (mode === "member") return logout();
  setMode(mode === "login" ? "register" : "login");
  $("username").focus();
};
$("roomName").oninput = selectRoom;
$("retryRooms").onclick = loadRooms;
$("leave").onclick = () => request("leave", activeRoom);
$("logout").onclick = () => logout();
document.addEventListener("visibilitychange", () => {
  if (!document.hidden && !$("lobby").hidden) loadRooms();
});
auth.restore(sessionExpired);
ui.paintSound();
showLobby();
if (auth.getSession()) connect();
else $("username").focus();
