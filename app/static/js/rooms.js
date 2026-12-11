// Room directory. The server is the source of truth for room IDs.
import { $ } from "./ui.js";

let rooms = [];
let roomRequest = 0;
let roomTimer;

export const hasRoom = name => rooms.includes(name);

export function selectRoom() {
  const choice = $("roomName").value.trim().toLowerCase();
  for (const button of $("rooms").children) {
    const selected = button.dataset.room === choice;
    button.setAttribute("aria-pressed", String(selected));
    button.lastElementChild.textContent = selected ? "Selected" : "Select";
  }
}

function drawRooms(names) {
  $("rooms").replaceChildren();
  for (const name of names) {
    const button = document.createElement("button");
    const label = document.createElement("strong");
    const action = document.createElement("span");
    button.type = "button";
    button.className = "room-row";
    button.dataset.room = name;
    button.setAttribute("aria-label", `Select ${name}`);
    label.textContent = name.charAt(0).toUpperCase() + name.slice(1);
    button.append(label, action);
    button.onclick = () => {
      $("roomName").value = name;
      selectRoom();
      $("roomName").focus();
    };
    $("rooms").append(button);
  }
  selectRoom();
}

export function stopRoomPolling() {
  clearTimeout(roomTimer);
  roomRequest++;
}

export async function loadRooms() {
  stopRoomPolling();
  if (document.hidden || $("lobby").hidden || !$("stage").hidden) return;
  const request = roomRequest;
  try {
    const response = await fetch("/get_rooms", { cache: "no-store" });
    if (!response.ok) throw new Error();
    const names = await response.json();
    if (!Array.isArray(names) || !names.every(name => typeof name === "string")) {
      throw new Error();
    }
    if (request !== roomRequest) return;
    if (JSON.stringify(names) !== JSON.stringify(rooms)) drawRooms(names);
    rooms = names;
    $("directoryStatus").textContent = names.length ? "" : "No rooms are available.";
    $("retryRooms").hidden = true;
  } catch {
    if (request !== roomRequest) return;
    $("directoryStatus").textContent = "Couldn’t refresh the room list.";
    $("retryRooms").hidden = false;
  } finally {
    if (request === roomRequest) roomTimer = setTimeout(loadRooms, 8000);
  }
}
