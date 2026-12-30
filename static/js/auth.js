// Frontend Authentication State & Role Guards
import { apiRequest } from "./api.js";
import { APP_CONFIG } from "./config.js";

let _currentUser = null;

export async function getCurrentUser(force = false) {
  if (_currentUser && !force) return _currentUser;
  const res = await apiRequest("/auth/me/", { skipAuthRedirect: true });
  _currentUser = res.data.user;
  return _currentUser;
}

export async function requireRole(allowedRoles = []) {
  try {
    const user = await getCurrentUser(true);
    if (user.account_status === "PENDING") {
      window.location.href = "/pending";
      return null;
    }
    if (allowedRoles.length && !allowedRoles.includes(user.role)) {
      window.location.href = APP_CONFIG.ROLE_HOME[user.role] || "/login";
      return null;
    }
    return user;
  } catch {
    const next = encodeURIComponent(window.location.pathname);
    window.location.href = `/login?next=${next}`;
    return null;
  }
}

export async function logoutUser() {
  try {
    await apiRequest("/auth/logout/", { method: "POST", skipAuthRedirect: true });
  } finally {
    _currentUser = null;
    window.location.replace("/login");
  }
}
