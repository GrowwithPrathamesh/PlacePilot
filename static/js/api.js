// Centralized Fetch API wrapper with Session Cookie + CSRF Protection
import { APP_CONFIG } from "./config.js";

export function getCsrfToken() {
  const m = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/);
  return m ? decodeURIComponent(m[1]) : "";
}

export async function ensureCsrfCookie() {
  if (!getCsrfToken()) {
    try {
      await fetch(`${APP_CONFIG.API_BASE}/auth/csrf/`, { credentials: "same-origin" });
    } catch {
      // ignore network error; caller will handle
    }
  }
}

export async function apiRequest(path, { method = "GET", body = null, isForm = false, headers = {}, skipAuthRedirect = false, signal = null } = {}) {
  const url = path.startsWith("http") || path.startsWith("/api/") ? path : `${APP_CONFIG.API_BASE}${path}`;
  const upperMethod = method.toUpperCase();
  if (!["GET", "HEAD", "OPTIONS"].includes(upperMethod)) {
    await ensureCsrfCookie();
  }

  const reqHeaders = { ...headers };
  if (!["GET", "HEAD", "OPTIONS"].includes(upperMethod)) {
    const token = getCsrfToken();
    if (token) reqHeaders["X-CSRFToken"] = token;
  }

  const opts = { method: upperMethod, credentials: "same-origin", headers: reqHeaders };
  if (signal) opts.signal = signal;
  if (body !== null && body !== undefined) {
    if (isForm) {
      opts.body = body;
    } else {
      reqHeaders["Content-Type"] = "application/json";
      opts.body = JSON.stringify(body);
    }
  }

  let res;
  try {
    res = await fetch(url, opts);
  } catch (error) {
    if (error?.name === "AbortError") throw { aborted: true };
    throw { success: false, status: 0, message: "Network problem. Please check your connection.", errors: {} };
  }

  const contentType = res.headers.get("content-type") || "";
  const data = contentType.includes("application/json")
    ? await res.json().catch(() => ({ success: false, message: "Unexpected server response.", errors: {} }))
    : { success: res.ok, message: res.ok ? "OK" : "Unexpected server response.", errors: {} };

  if (res.status === 401 && !skipAuthRedirect) {
    const next = encodeURIComponent(window.location.pathname + window.location.search);
    window.location.href = `/login?next=${next}`;
    throw { ...data, status: 401 };
  }

  if (!res.ok) {
    throw { ...data, status: res.status };
  }
  return data;
}
