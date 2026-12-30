// Common Authenticated Page Bootstrapper
import { requireRole } from "./auth.js";
import { mountShell } from "./navigation.js";

// A page restored from the back/forward cache must be re-validated by the server.
window.addEventListener("pageshow", (event) => {
  if (event.persisted) window.location.reload();
});

export async function initProtectedPage({ roles, title, onReady }) {
  const user = await requireRole(roles);
  if (!user) return;
  mountShell(user, title);
  if (typeof onReady === "function") {
    await onReady(user);
  }
}
