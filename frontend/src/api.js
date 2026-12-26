// All server access goes through here.
// The access token lives in memory. The refresh token is in sessionStorage, so a page
// reload keeps the session and closing the tab ends it.

const BASE = "/api/v1";
const KEY = "crm.refresh";

let access = null;
let refreshing = null;
let onSignedOut = () => {};

export const setSignedOutHandler = (handler) => {
  onSignedOut = handler;
};
export const hasSession = () => sessionStorage.getItem(KEY) !== null;

export class ApiError extends Error {
  constructor(status, error = {}) {
    super(error.message || "The server could not complete the request. Try again.");
    this.status = status;
    this.code = error.code;
    this.fields = error.code === "validation_error" ? error.details || {} : {};
  }
}

async function send(path, { method = "GET", body, signal } = {}) {
  const headers = {};
  if (access) headers.Authorization = `Bearer ${access}`;
  if (body) headers["Content-Type"] = "application/json";
  let response;
  try {
    response = await fetch(BASE + path, {
      method,
      headers,
      signal,
      body: body && JSON.stringify(body),
    });
  } catch (error) {
    if (error.name === "AbortError") throw error;
    throw new ApiError(0, { message: "Can't reach the server. Check that it is running." });
  }
  const data = await response.json().catch(() => null);
  if (!response.ok) throw new ApiError(response.status, data?.error);
  return data;
}

function store(tokens) {
  access = tokens.access;
  sessionStorage.setItem(KEY, tokens.refresh);
}

function clear(message) {
  access = null;
  sessionStorage.removeItem(KEY);
  onSignedOut(message);
}

// Each refresh token works once, so parallel requests must share a single refresh.
function refresh() {
  refreshing ??= (async () => {
    access = null;
    store(
      await send("/auth/refresh/", {
        method: "POST",
        body: { refresh: sessionStorage.getItem(KEY) },
      }),
    );
  })().finally(() => {
    refreshing = null;
  });
  return refreshing;
}

export async function api(path, options) {
  try {
    if (!access && hasSession()) await refresh();
    try {
      return await send(path, options);
    } catch (error) {
      if (error.status !== 401 || !hasSession()) throw error;
      await refresh();
      return await send(path, options);
    }
  } catch (error) {
    if (error.status === 401) error.message = "Your session has ended. Sign in again.";
    if (error.code === "tenant_inactive") error.message = "This company's account is deactivated.";
    if (error.status === 401 || error.code === "tenant_inactive") clear(error.message);
    throw error;
  }
}

export async function signIn(credentials) {
  access = null;
  store(await send("/auth/login/", { method: "POST", body: credentials }));
}

export async function signOut() {
  if (!hasSession()) {
    clear();
    return;
  }
  try {
    // Refresh before reading the token so we revoke the current key after rotation.
    if (!access) await refresh();
    const logout = () =>
      send("/auth/logout/", { method: "POST", body: { refresh: sessionStorage.getItem(KEY) } });
    try {
      await logout();
    } catch (error) {
      if (error.status !== 401 || !hasSession()) throw error;
      await refresh();
      await logout();
    }
  } catch {
    // Sign out here even if the server cannot be told.
  } finally {
    clear();
  }
}

export function query(params) {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) if (value) search.set(key, value);
  return `?${search}`;
}
