// Toast Notifications & Student Notification Bell Dropdown
import { apiRequest } from "./api.js";
import { escapeHtml, formatDateIST } from "./components.js";

function ensureToastRoot() {
  let root = document.getElementById("pp-toast-root");
  if (!root) {
    root = document.createElement("div");
    root.id = "pp-toast-root";
    root.className = "toast-container";
    root.setAttribute("aria-live", "polite");
    document.body.appendChild(root);
  }
  return root;
}

export function showToast(message, type = "info", durationMs = 3800) {
  const root = ensureToastRoot();
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  const span = document.createElement("span");
  span.textContent = String(message || "");
  const closeBtn = document.createElement("button");
  closeBtn.type = "button";
  closeBtn.className = "btn-ghost btn-sm";
  closeBtn.style.color = "#fff";
  closeBtn.style.padding = "0 4px";
  closeBtn.textContent = "×";
  closeBtn.addEventListener("click", () => el.remove());
  el.append(span, closeBtn);
  root.appendChild(el);
  if (durationMs > 0) {
    setTimeout(() => el.remove(), durationMs);
  }
}

export async function mountNotificationBell(container) {
  if (!container) return;
  container.innerHTML = `
    <div class="notif-wrap">
      <button type="button" class="notif-btn" id="pp-notif-btn" aria-label="Notifications">
        <i data-lucide="bell"></i>
        <span class="notif-dot hidden" id="pp-notif-count">0</span>
      </button>
      <div class="notif-panel hidden" id="pp-notif-panel">
        <div class="flex items-center justify-between" style="padding:0.7rem 0.9rem;border-bottom:1px solid var(--color-border);">
          <strong class="text-sm">Notifications</strong>
          <button type="button" class="btn btn-ghost btn-sm" id="pp-notif-markall">Mark all read</button>
        </div>
        <div id="pp-notif-list" style="max-height:280px;overflow-y:auto;"></div>
      </div>
    </div>`;
  if (window.lucide) window.lucide.createIcons();

  const btn = container.querySelector("#pp-notif-btn");
  const panel = container.querySelector("#pp-notif-panel");
  const list = container.querySelector("#pp-notif-list");
  const countBadge = container.querySelector("#pp-notif-count");
  const markAll = container.querySelector("#pp-notif-markall");

  async function refresh() {
    try {
      const res = await apiRequest("/students/notifications/", { skipAuthRedirect: true });
      const items = res.data.results || [];
      const unread = res.data.unread_count || 0;
      if (unread > 0) {
        countBadge.textContent = unread > 9 ? "9+" : String(unread);
        countBadge.classList.remove("hidden");
      } else {
        countBadge.classList.add("hidden");
      }
      if (!items.length) {
        list.innerHTML = `<div class="notif-item text-muted">No notifications yet.</div>`;
        return;
      }
      list.innerHTML = items
        .map(
          (n) => `
          <div class="notif-item ${n.is_read ? "" : "unread"}">
            <div class="fw-600">${escapeHtml(n.title)}</div>
            <div class="text-secondary mt-1">${escapeHtml(n.body)}</div>
            <div class="text-xs text-muted mt-1">${escapeHtml(formatDateIST(n.created_at))}</div>
          </div>`
        )
        .join("");
    } catch {
      list.innerHTML = `<div class="notif-item text-muted">Unable to load notifications.</div>`;
    }
  }

  btn.addEventListener("click", (e) => {
    e.stopPropagation();
    const opening = panel.classList.contains("hidden");
    panel.classList.toggle("hidden");
    if (opening) refresh();
  });

  markAll.addEventListener("click", async () => {
    try {
      await apiRequest("/students/notifications/", { method: "POST", body: {} });
      await refresh();
    } catch {
      // silent
    }
  });

  document.addEventListener("click", () => panel.classList.add("hidden"));
  panel.addEventListener("click", (e) => e.stopPropagation());
  refresh();
}
