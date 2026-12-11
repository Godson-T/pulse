// App entry point: view flow and event wiring.
import * as ui from "./ui.js";
import * as auth from "./auth.js";
import { hasRoom, selectRoom, loadRooms, invalidateRoomRequest } from "./rooms.js";
import { openSocket, closeSocket, sendMessage } from "./websocket.js";

const { $ } = ui;
let mode = "login";
let submitting = false;
let activeRoom = "";

const sessionExpired = () => logout("Your session expired. Log in again.");

function actionLabel() {
  if (mode === "member") return "Join room";
  return mode === "register" ? "Create account" : "Log in & join";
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
  $("roomField").hidden = $("roomName").disabled = register;
  $("password").autocomplete = register ? "new-password" : "current-password";
  $("submitText").textContent = actionLabel();
  $("switchPrompt").textContent = member ? "Not you?" :
    register ? "Already have an account?" : "New to Pulse?";
  $("switchMode").textContent = member ? "Log out" :
    register ? "Log in" : "Create account";
  ui.formError();
}

function disconnect() {
  closeSocket();
  ui.setConnected(false);
}

function showLobby() {
  $("chat").hidden = true;
  $("lobby").hidden = false;
  ui.status("Disconnected");
  document.title = "Pulse";
  // A stored session keeps room selection available after leaving chat.
  setMode(auth.getSession() ? "member" : "login");
  loadRooms();
}

function leaveRoom() {
  disconnect();
  ui.clearStage();
  showLobby();
  $("roomName").focus();
}

// Manual logout and server policy closes remove the JWT and close the socket.
function logout(message = "") {
  disconnect();
  auth.clearSession();
  ui.clearStage();
  $("password").value = "";
  ui.clearDraft();
  $("log").replaceChildren();
  ui.showPassword(false);
  showLobby();
  ui.formError(message);
  $("username").focus();
}

function joinFailed(room, reconnecting) {
  disconnect();
  ui.clearStage();
  ui.status("Disconnected");
  if (reconnecting) return ui.showBanner("Couldn’t reconnect.");
  ui.showStage(`Couldn’t join #${room}. Check your connection.`);
  $("stageActions").hidden = false;
  $("retryJoin").focus();
}

function ready() {
  ui.setConnected(true);
  $("draft").focus();
}

function join(room, reconnecting = false) {
  const session = auth.getSession();
  // Check local token expiry before opening a fresh room socket.
  if (!session || session.expires <= Date.now()) return sessionExpired();
  invalidateRoomRequest();
  disconnect();
  ui.clearStage();
  activeRoom = room;
  $("banner").hidden = true;
  ui.status("Connecting…");
  if (!reconnecting) ui.beginJoin(room);
  openSocket(room, session, {
    onFrame: frame => ui.renderFrame(frame, session.username),
    onFail: () => joinFailed(room, reconnecting),
    onRejected: () => logout("Your session ended. Log in again."),
    onLost() {
      disconnect();
      ui.clearStage();
      ui.status("Disconnected");
      ui.showBanner("Connection lost.");
    },
    async onAccepted(connection) {
      const mount = () => {
        ui.enterRoom(room, reconnecting);
        connection.flush();
        ui.status("Connected");
      };
      if (reconnecting) {
        mount();
        return ready();
      }
      // The server confirmed the join, so start the transition right away.
      if (await ui.reveal(room, connection.isCurrent, mount)) ready();
    }
  });
}

$("authForm").onsubmit = async event => {
  event.preventDefault();
  if (submitting) return;
  ui.unlockAudio();
  ui.formError();
  const room = $("roomName").value.trim().toLowerCase();
  if (mode !== "register" && !hasRoom(room)) {
    return ui.formError("Choose a room from the directory.", "roomName");
  }
  if (mode === "member") return join(room);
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
      $("roomName").focus();
    } else {
      join(room);
    }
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
  if (!message || !ui.isConnected() || !sendMessage(message)) return;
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
document.addEventListener("visibilitychange", () => {
  if (document.hidden) invalidateRoomRequest();
  else loadRooms();
});
$("leave").onclick = $("back").onclick = leaveRoom;
$("logout").onclick = () => logout();
$("retryJoin").onclick = () => { ui.unlockAudio(); join(activeRoom); };
$("reconnect").onclick = () => { ui.unlockAudio(); join(activeRoom, true); };

auth.restore(sessionExpired);
ui.paintSound();
showLobby();
$(mode === "member" ? "roomName" : "username").focus();
