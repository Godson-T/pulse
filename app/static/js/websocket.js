// One room socket at a time. Reports events through handlers and never touches the DOM.
let socket = null;
let handshakeTimer;

// Detach callbacks before closing so stale socket events cannot change views.
export function closeSocket() {
  clearTimeout(handshakeTimer);
  const previous = socket;
  socket = null;
  if (previous) {
    previous.onopen = previous.onmessage = previous.onerror = previous.onclose = null;
    previous.close();
  }
}

export function sendMessage(message) {
  if (socket?.readyState !== WebSocket.OPEN) return false;
  socket.send(JSON.stringify({ message }));
  return true;
}

export function openSocket(room, { token, username }, handlers) {
  closeSocket();
  // The FastAPI route accepts exactly one path parameter: room_id.
  const url = new URL(`/ws/${encodeURIComponent(room)}`, location.origin);
  url.protocol = location.protocol === "https:" ? "wss:" : "ws:";
  let ws;
  try { ws = new WebSocket(url); }
  catch { handlers.onFail(); return; }
  socket = ws;
  let accepted = false;
  let mounted = false;
  const pending = [];
  const connection = {
    isCurrent: () => socket === ws,
    // Deliver the frames held during the loader, then stream new ones directly.
    flush() {
      mounted = true;
      pending.splice(0).forEach(handlers.onFrame);
    }
  };
  handshakeTimer = setTimeout(handlers.onFail, 10000);
  // websocket.receive_text() expects the JWT itself as the first frame.
  ws.onopen = () => ws.send(token);
  ws.onmessage = event => {
    if (socket !== ws) return;
    let frame;
    try { frame = JSON.parse(event.data); } catch { return; }
    if (!frame || typeof frame !== "object") return;
    if (frame.type !== "error" && frame.room !== room) return;
    if (mounted) return handlers.onFrame(frame);
    pending.push(frame);
    // Wait for the server's own-user join broadcast before revealing chat.
    const ownJoin = frame.type === "join" &&
      typeof frame.username === "string" &&
      frame.username.toLowerCase() === username.toLowerCase();
    if (accepted || !ownJoin) return;
    accepted = true;
    clearTimeout(handshakeTimer);
    handlers.onAccepted(connection);
  };
  // Code 1008 means the server rejected the session or membership.
  ws.onclose = event => {
    if (socket !== ws) return;
    if (event.code === 1008) return handlers.onRejected();
    if (!mounted) return handlers.onFail();
    handlers.onLost();
  };
}
