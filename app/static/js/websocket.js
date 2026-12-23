let socket;
let timer;

export function closeSocket() {
  clearTimeout(timer);
  const previous = socket;
  socket = null;
  previous?.close();
}

export function sendFrame(frame) {
  if (socket?.readyState !== WebSocket.OPEN) return false;
  socket.send(JSON.stringify(frame));
  return true;
}

export function openSocket(token, onAuth, onFrame, onLost) {
  closeSocket();
  const url = new URL("/ws", location.origin);
  url.protocol = location.protocol === "https:" ? "wss:" : "ws:";
  let ws;
  try { ws = new WebSocket(url); }
  catch { onLost(); return; }
  socket = ws;
  let accepted = false;
  timer = setTimeout(() => {
    if (socket === ws) { closeSocket(); onLost(); }
  }, 10000);
  ws.onopen = () => { if (ws === socket) ws.send(token); };
  ws.onmessage = event => {
    if (ws !== socket) return;
    let frame;
    try { frame = JSON.parse(event.data); } catch { return; }
    if (!frame || typeof frame !== "object") return;
    if (accepted) return onFrame(frame);
    if (frame.type !== "auth_ok" || !frame.username) return;
    clearTimeout(timer);
    accepted = true;
    onAuth(frame.username);
  };
  ws.onclose = event => {
    if (ws !== socket) return;
    clearTimeout(timer);
    socket = null;
    onLost(event.code);
  };
}
