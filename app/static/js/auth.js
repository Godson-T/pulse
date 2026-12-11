// Register, log in and keep the JWT for this tab only.
const sessionKey = "pulse.session";
let session = null;
let expiryTimer;

export const getSession = () => session;

export function clearSession() {
  clearTimeout(expiryTimer);
  session = null;
  try { sessionStorage.removeItem(sessionKey); } catch {}
}

// Read the JWT expiry for local logout. FastAPI verifies the signature.
function tokenExpiry(token) {
  try {
    const part = token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/");
    const padded = part.padEnd(Math.ceil(part.length / 4) * 4, "=");
    const { exp } = JSON.parse(atob(padded));
    return Number.isFinite(exp) ? exp * 1000 : 0;
  } catch { return 0; }
}

export function remember(username, token, onExpire) {
  const expires = tokenExpiry(token);
  if (expires <= Date.now()) throw new Error("Session expired. Log in again.");
  session = { username, token, expires };
  try { sessionStorage.setItem(sessionKey, JSON.stringify({ username, token })); }
  catch {}
  clearTimeout(expiryTimer);
  function schedule() {
    const remaining = expires - Date.now();
    if (remaining <= 0) return onExpire();
    expiryTimer = setTimeout(schedule, Math.min(remaining, 2147483647));
  }
  schedule();
}

// Restore a tab session, including the previous frontend's user field.
export function restore(onExpire) {
  try {
    const saved = JSON.parse(sessionStorage.getItem(sessionKey) || "null");
    if (!saved) return;
    const username = saved.username || saved.user;
    if (typeof username !== "string" || !username) throw new Error();
    remember(username, saved.token, onExpire);
  } catch {
    try { sessionStorage.removeItem(sessionKey); } catch {}
  }
}

async function authRequest(path, username, password) {
  const controller = new AbortController();
  let response;
  let data;
  const myTimeOut=setTimeout(() => controller.abort(), 10000);
  try {
    response = await fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username, password }),
      signal: controller.signal,
      
    });
    data = await response.json();
  }catch (error) {
    if (error.name === "AbortError") {
        throw new Error("Request timed out. Try again.");
    }
    throw new Error("Couldn’t reach Pulse. Check your connection.");
  }finally{
    clearTimeout(myTimeOut);

  }

  if (response.ok) return data;
  if (response.status === 401) throw new Error("Username or password is incorrect.");
  if (response.status === 409) throw new Error("That username is taken.");
  if (response.status === 429) throw new Error("Too many attempts. Try again later.");
  const detail = Array.isArray(data.detail) ? data.detail[0]?.msg : data.detail;
  throw new Error(typeof detail === "string" ? detail : "Request failed. Try again.");
}

export const register = (username, password) =>
  authRequest("/auth/register", username, password);

export const login = (username, password) =>
  authRequest("/auth/login", username, password);
