// All communication with the backend goes through this module.
//
// Token storage (decision in docs/PROGRESS.md, phase F):
//   access  — only in memory (this variable): gone on page reload, never readable from storage;
//   refresh — sessionStorage: survives a reload, erased when the tab is closed. Never localStorage.

const REFRESH_KEY = "arin.refresh";
let accessToken = null;
let refreshInFlight = null;          // one shared refresh for all requests that hit 401 together
let sessionExpiredHandler = () => {};

const STATUS_MESSAGES = {
  0: "Server bilan aloqa yo'q. Internetni tekshiring.",
  401: "Sessiya tugadi. Qaytadan kiring.",
  403: "Bu amal uchun ruxsatingiz yo'q.",
  404: "Ma'lumot topilmadi.",
  409: "Bu ariza allaqachon ko'rib chiqilgan.",
  413: "Fayl juda katta.",
  429: "Juda ko'p urinish. Birozdan keyin qayta urinib ko'ring.",
  500: "Serverda xatolik. Keyinroq urinib ko'ring.",
};

export class ApiError extends Error {
  /** fields: {"company_tin": ["..."]} — server validation errors keyed by form field name.
   *  body: the server's JSON as sent, for answers that carry more than messages (e.g. a list to choose from). */
  constructor(status, message, fields = {}, body = null) {
    super(message);
    this.status = status;
    this.fields = fields;
    this.body = body;
  }
}

export function onSessionExpired(handler) {
  sessionExpiredHandler = handler;
}

export function hasSession() {
  return Boolean(sessionStorage.getItem(REFRESH_KEY));
}

function storeTokens({ access, refresh }) {
  accessToken = access;
  if (refresh) sessionStorage.setItem(REFRESH_KEY, refresh);
}

function clearTokens() {
  accessToken = null;
  sessionStorage.removeItem(REFRESH_KEY);
}

async function readJson(response) {
  const text = await response.text();
  if (!text) return null;
  try { return JSON.parse(text); } catch { return null; }
}

function toError(status, body) {
  let message = STATUS_MESSAGES[status] || STATUS_MESSAGES[500];
  const fields = {};
  if (body && typeof body === "object" && !Array.isArray(body)) {
    for (const [key, value] of Object.entries(body)) {
      if (key === "detail" || key === "non_field_errors" || key === "code") continue;   // code: not a form field
      fields[key] = Array.isArray(value) ? value.map(String) : [String(value)];
    }
    // Our own Uzbek messages from the server are more precise than the generic ones;
    // statuses whose server text is Django/DRF English keep the Uzbek message above.
    const serverText = body.non_field_errors?.[0] ?? body.detail;
    // 404: Django/DRF answer "No ConstructionSite matches the given query." — never shown (14.7)
    if (serverText && ![401, 404, 429, 500].includes(status)) message = String(serverText);
    if (status === 401 && body.detail && /noto'g'ri/.test(body.detail)) message = body.detail;
    if (Object.keys(fields).length && !body.detail && !body.non_field_errors) {
      message = "Formada xatolar bor. Belgilangan maydonlarni tekshiring.";
    }
  }
  return new ApiError(status, message, fields, body);
}

async function send(path, { method = "GET", json, form } = {}) {
  const headers = { Accept: "application/json" };
  if (accessToken) headers.Authorization = `Bearer ${accessToken}`;
  let body;
  if (json !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(json);
  } else if (form) {
    body = form;  // FormData: the browser sets multipart Content-Type with its boundary
  }
  try {
    return await fetch(path, { method, headers, body });
  } catch {
    throw new ApiError(0, STATUS_MESSAGES[0]);
  }
}

function refreshTokens() {
  if (!refreshInFlight) {
    refreshInFlight = (async () => {
      const refresh = sessionStorage.getItem(REFRESH_KEY);
      if (!refresh) throw new ApiError(401, STATUS_MESSAGES[401]);
      const response = await send("/api/auth/token/refresh/", { method: "POST", json: { refresh } });
      if (!response.ok) {
        clearTokens();
        throw new ApiError(401, STATUS_MESSAGES[401]);
      }
      storeTokens(await readJson(response));  // rotation: a new refresh token replaces the old one
    })().finally(() => { refreshInFlight = null; });
  }
  return refreshInFlight;
}

async function authorizedFetch(path, options) {
  try {
    if (!accessToken && hasSession()) await refreshTokens();   // e.g. right after a page reload
    let response = await send(path, options);
    if (response.status === 401 && hasSession()) {
      await refreshTokens();
      response = await send(path, options);
    }
    if (response.status === 401) {
      clearTokens();
      sessionExpiredHandler();
    }
    return response;
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) sessionExpiredHandler();
    throw error;
  }
}

let passwordChangeHandler = () => {};

/** What to do when the server says the temporary password must be changed first (phase 18): the router opens the form. */
export function onPasswordChangeRequired(handler) {
  passwordChangeHandler = handler;
}

/** JSON API call with the access token; refreshes it once on 401. Throws ApiError on failure. */
export async function api(path, options = {}) {
  const response = await authorizedFetch(path, options);
  const data = await readJson(response);
  if (!response.ok) {
    if (response.status === 403 && data?.code === "password_change_required") passwordChangeHandler();
    throw toError(response.status, data);
  }
  return data;
}

/** The user's own password. Every other session ends on the server, so this client keeps the fresh tokens it gets. */
export async function changePassword(fields) {
  storeTokens(await api("/api/auth/password/", { method: "POST", json: fields }));
}

/** Downloads a protected file (e.g. a permit PDF) with the token. Returns {blob, filename}. */
export async function apiBlob(path) {
  const response = await authorizedFetch(path, {});
  if (!response.ok) throw toError(response.status, await readJson(response));
  const disposition = response.headers.get("Content-Disposition") || "";
  const filename = /filename="([^"]+)"/.exec(disposition)?.[1] || "hujjat";
  return { blob: await response.blob(), filename };
}

/** Public endpoints (login, register) — no token involved. */
export async function publicPost(path, { json, form }) {
  const response = await send(path, { method: "POST", json, form });
  const data = await readJson(response);
  if (!response.ok) throw toError(response.status, data);
  return data;
}

export async function login(username, password) {
  const data = await publicPost("/api/auth/login/", { json: { username, password } });
  storeTokens(data);
  return { role: data.role };
}

export async function logout() {
  const refresh = sessionStorage.getItem(REFRESH_KEY);
  clearTokens();
  if (refresh) {
    try { await send("/api/auth/logout/", { method: "POST", json: { refresh } }); } catch { /* already logged out locally */ }
  }
}
