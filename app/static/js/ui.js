// DOM helpers, sound, chat rendering and the join animation.
export const $ = id => document.getElementById(id);
export const wait = ms => new Promise(resolve => setTimeout(resolve, ms));

let connected = false;
let lastMessage = null;
let soundOn = true;
let audio;
try { soundOn = localStorage.getItem("pulse.sound") !== "off"; } catch {}

// ---- Sound ----
export function paintSound() {
  $("sound").textContent = soundOn ? "Sound on" : "Sound off";
  $("sound").setAttribute("aria-pressed", String(soundOn));
}

export function unlockAudio() {
  if (!soundOn) return;
  try {
    const Audio = window.AudioContext || window.webkitAudioContext;
    if (!Audio) return;
    audio ||= new Audio();
    if (audio.state === "suspended") audio.resume().catch(() => {});
  } catch {}
}

export function toggleSound() {
  soundOn = !soundOn;
  try { localStorage.setItem("pulse.sound", soundOn ? "on" : "off"); } catch {}
  paintSound();
  unlockAudio();
}

function chime() {
  if (!soundOn || audio?.state !== "running") return;
  const now = audio.currentTime;
  for (const [frequency, delay, duration] of [[880, 0, .22], [659.25, .12, .35]]) {
    const note = audio.createOscillator();
    const gain = audio.createGain();
    const start = now + delay;
    note.frequency.value = frequency;
    gain.gain.setValueAtTime(.0001, start);
    gain.gain.exponentialRampToValueAtTime(.055, start + .012);
    gain.gain.exponentialRampToValueAtTime(.0001, start + duration);
    note.connect(gain).connect(audio.destination);
    note.start(start);
    note.stop(start + duration);
  }
}

// ---- Status and forms ----
export function status(text) {
  $("status").textContent = text;
  $("status").classList.toggle("live", text === "Connected");
}

export function formError(message = "", field = "") {
  $("error").textContent = message;
  for (const id of ["username", "password", "roomName"]) {
    $(id).removeAttribute("aria-invalid");
  }
  if (field) {
    $(field).setAttribute("aria-invalid", "true");
    $(field).focus();
  }
}

export function showPassword(visible) {
  $("password").type = visible ? "text" : "password";
  $("showPassword").textContent = visible ? "Hide" : "Show";
  $("showPassword").setAttribute("aria-label", visible ? "Hide password" : "Show password");
}

// ---- Composer ----
export const isConnected = () => connected;

export function syncComposer() {
  $("draft").disabled = !connected;
  $("send").disabled = !connected || !$("draft").value.trim();
}

export function setConnected(value) {
  connected = value;
  syncComposer();
}

export function resizeDraft() {
  const field = $("draft");
  field.style.height = "auto";
  field.style.height = Math.min(field.scrollHeight + 2, 134) + "px";
}

export function clearDraft() {
  $("draft").value = "";
  $("draft").style.height = "";
  syncComposer();
}

// ---- Chat ----
export function showBanner(text) {
  $("bannerText").textContent = text;
  $("banner").hidden = false;
}

export function enterRoom(room, reconnecting) {
  $("lobby").hidden = true;
  $("chat").hidden = false;
  $("banner").hidden = true;
  $("roomTitle").textContent = "#" + room;
  document.title = `#${room} · Pulse`;
  if (!reconnecting) {
    $("log").replaceChildren();
    clearDraft();
    lastMessage = null;
  }
}

export function renderFrame(frame, ownName) {
  const log = $("log");
  const follow = log.scrollHeight - log.scrollTop - log.clientHeight < 90;
  if (frame.type === "message") {
    if (typeof frame.username !== "string" || typeof frame.message !== "string") return;
    const sent = new Date(frame.sent_at);
    const at = sent.getTime();
    if (!Number.isFinite(at)) return;
    const group = lastMessage && lastMessage.user === frame.username &&
      at >= lastMessage.at && at - lastMessage.at < 300000;
    const mine = frame.username.toLowerCase() === ownName.toLowerCase();
    const row = document.createElement("article");
    row.className = "message";
    row.classList.toggle("mine", mine);
    row.classList.toggle("continued", Boolean(group));
    const time = document.createElement("time");
    time.dateTime = sent.toISOString();
    time.title = sent.toLocaleString();
    time.textContent = sent.toLocaleTimeString([], {
      hour: "2-digit", minute: "2-digit", hour12: false
    });
    const sender = document.createElement("b");
    sender.textContent = group ? "" : mine ? "You" : frame.username;
    const body = document.createElement("p");
    body.textContent = frame.message;
    row.append(time, sender, body);
    log.append(row);
    lastMessage = { user: frame.username, at };
  } else {
    const line = document.createElement("p");
    line.className = "system";
    if (frame.type === "join") line.textContent = `${frame.username} joined.`;
    else if (frame.type === "leave") line.textContent = `${frame.username} left.`;
    else if (frame.type === "error") line.textContent = frame.message;
    else return;
    log.append(line);
    lastMessage = null;
  }
  if (follow) log.scrollTop = log.scrollHeight;
}

// ---- Join stage and flood animation ----
// The loader is drawn only if the server has not answered after STAGE_DELAY ms,
// so a quick join goes straight to the transition without a loader flash.
const STAGE_DELAY = 150;
const COVER_MS = 260; // the circle grows over the screen
const FADE_MS = 140;  // the cover fades out to show the chat
let stageTimer;

export function showStage(text) {
  clearTimeout(stageTimer);
  $("stage").hidden = false;
  $("stageText").textContent = text;
  $("stageText").focus();
  $("app").inert = true;
}

// Block the lobby at once, but draw the loader only if joining takes a moment.
export function beginJoin(room) {
  clearTimeout(stageTimer);
  $("app").inert = true;
  stageTimer = setTimeout(() => {
    showStage(`Joining #${room}…`);
    $("stage").classList.add("loading");
  }, STAGE_DELAY);
}

export function clearStage() {
  clearTimeout(stageTimer);
  for (const id of ["app", "chat", "loader", "flood", "floodDisc", "floodName"]) {
    for (const animation of $(id).getAnimations()) animation.cancel();
  }
  $("app").inert = false;
  $("stage").classList.remove("loading");
  $("stage").hidden = $("flood").hidden = true;
  $("flood").style.willChange = $("floodDisc").style.willChange = "";
  $("stageActions").hidden = true;
}

// Call after the server confirmed the join. Resolves to true once the chat is
// mounted and usable; the cover keeps fading out above it without blocking input.
// Resolves to false if the connection changed during the animation.
export async function reveal(room, isCurrent, mount) {
  clearTimeout(stageTimer);
  chime();
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) {
    mount();
    clearStage();
    $("chat").animate([{ opacity: 0 }, { opacity: 1 }], { duration: 120 });
    return true;
  }
  const flood = $("flood");
  const disc = $("floodDisc");
  navigator.vibrate?.(15);
  $("stage").classList.remove("loading");
  if (!$("stage").hidden) {
    $("loader").animate([{ transform: "scale(1)" }, { transform: "scale(1.08)" }],
      { duration: 120, fill: "forwards" });
  }
  $("floodName").textContent = "#" + room;
  flood.hidden = false;
  // Promote layers only for the length of the animation.
  disc.style.willChange = "transform";
  flood.style.willChange = "opacity";
  const grow = disc.animate([{ transform: "scale(0)" }, { transform: "scale(1)" }],
    { duration: COVER_MS, easing: "cubic-bezier(.5,0,.2,1)", fill: "forwards" });
  $("floodName").animate([{ opacity: 0 }, { opacity: 1 }],
    { delay: 90, duration: 120, fill: "both" });
  await grow.finished.catch(() => {});
  if (!isCurrent()) return false;
  // The cover hides the swap, so the layout change costs no visible flicker.
  mount();
  $("stage").hidden = true;
  $("app").inert = false;
  flood.animate([{ opacity: 1 }, { opacity: 0 }],
    { duration: FADE_MS, easing: "ease-out", fill: "forwards" })
    .finished.then(() => { if (isCurrent()) clearStage(); }, () => {});
  return true;
}
