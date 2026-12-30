// Safe UI Components, Escaping, Badges, Modals, and State Helpers (XSS-safe)
import { apiRequest } from "./api.js";

export function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

export function formatDateIST(isoStr, includeTime = false) {
  if (!isoStr) return "—";
  const d = new Date(isoStr);
  if (Number.isNaN(d.getTime())) return String(isoStr);
  const opts = {
    timeZone: "Asia/Kolkata",
    day: "2-digit",
    month: "short",
    year: "numeric",
  };
  if (includeTime) {
    opts.hour = "2-digit";
    opts.minute = "2-digit";
  }
  return new Intl.DateTimeFormat("en-IN", opts).format(d);
}

export function badge(label, variant = "neutral") {
  return `<span class="badge badge-${escapeHtml(variant)}">${escapeHtml(label)}</span>`;
}

export function demoBadge(isDemo) {
  return isDemo ? `<span class="badge badge-demo">Demo data</span>` : "";
}

export function aiDisclaimerBanner(source = "ai") {
  const isOffline = source === "fallback" || source === "mock";
  const text = isOffline
    ? "Basic offline analysis (AI key not set or AI unavailable) — verify important points."
    : "AI-generated feedback — verify important points.";
  return `<div class="banner ${isOffline ? "banner-warning" : "banner-info"}"><i data-lucide="info"></i><span>${escapeHtml(text)}</span></div>`;
}

export function statusBadge(status) {
  const s = String(status || "").toUpperCase();
  const map = {
    ACTIVE: "success",
    ELIGIBLE: "success",
    PASS: "success",
    PASSED: "success",
    COMPLETED: "success",
    STRONG: "success",
    APPROVED: "success",
    CONFIRMED: "success",
    ASSESSED: "success",
    PENDING: "warning",
    CONDITIONALLY_ELIGIBLE: "warning",
    INSUFFICIENT_INFORMATION: "warning",
    MODERATE: "warning",
    MEDIUM: "warning",
    IN_PROGRESS: "info",
    UNVERIFIED: "warning",
    SUGGESTED: "info",
    PUBLISHED: "info",
    REGISTRATION_OPEN: "success",
    DRAFT: "neutral",
    NOT_STARTED: "neutral",
    SKIPPED: "neutral",
    NOT_ASSESSED: "neutral",
    NONE: "neutral",
    LOW: "neutral",
    REJECTED: "danger",
    SUSPENDED: "danger",
    NOT_ELIGIBLE: "danger",
    FAIL: "danger",
    FAILED: "danger",
    HIGH: "danger",
    NEEDS_IMPROVEMENT: "warning",
    MISSING: "warning",
    INCOMPLETE: "warning",
    WITHDRAWN: "neutral",
  };
  const label = s.replace(/_/g, " ");
  return badge(label || "—", map[s] || "neutral");
}

export function showLoading(container, message = "Loading...") {
  container.innerHTML = `<div class="state-box"><div class="spinner"></div><p>${escapeHtml(message)}</p></div>`;
}

export function showEmpty(container, title, message, ctaLabel = "", ctaHref = "") {
  const cta = ctaLabel && ctaHref ? `<a class="btn btn-primary btn-sm mt-2" href="${escapeHtml(ctaHref)}">${escapeHtml(ctaLabel)}</a>` : "";
  container.innerHTML = `<div class="state-box"><h4>${escapeHtml(title)}</h4><p>${escapeHtml(message)}</p>${cta}</div>`;
}

export function showError(container, message, onRetry = null) {
  container.innerHTML = `
    <div class="state-box">
      <div class="text-danger fw-700">Something went wrong</div>
      <p>${escapeHtml(message || "Unable to load data.")}</p>
      ${onRetry ? `<button type="button" class="btn btn-secondary btn-sm" id="pp-retry-btn">Try again</button>` : ""}
    </div>`;
  if (onRetry) {
    container.querySelector("#pp-retry-btn")?.addEventListener("click", onRetry);
  }
}

export function openModal({ title, bodyHtml, confirmLabel = "Confirm", cancelLabel = "Cancel", danger = false, onConfirm }) {
  const overlay = document.createElement("div");
  overlay.className = "modal-overlay";
  overlay.innerHTML = `
    <div class="modal-card" role="dialog" aria-modal="true">
      <div class="flex items-center justify-between mb-4">
        <h3>${escapeHtml(title)}</h3>
        <button type="button" class="btn btn-ghost btn-sm" data-close="1" aria-label="Close">×</button>
      </div>
      <div class="modal-body">${bodyHtml}</div>
      <div class="flex justify-end gap-2 mt-6">
        <button type="button" class="btn btn-secondary" data-close="1">${escapeHtml(cancelLabel)}</button>
        ${onConfirm ? `<button type="button" class="btn ${danger ? "btn-danger" : "btn-primary"}" id="pp-modal-confirm">${escapeHtml(confirmLabel)}</button>` : ""}
      </div>
    </div>`;
  document.body.appendChild(overlay);
  const close = () => overlay.remove();
  overlay.querySelectorAll("[data-close]").forEach((b) => b.addEventListener("click", close));
  overlay.addEventListener("click", (e) => {
    if (e.target === overlay) close();
  });
  if (onConfirm) {
    overlay.querySelector("#pp-modal-confirm").addEventListener("click", async () => {
      const result = await onConfirm(overlay);
      if (result !== false) close();
    });
  }
  return overlay;
}

export function openAiFlagModal(task, entityId = "") {
  openModal({
    title: "Report incorrect AI feedback",
    bodyHtml: `
      <p class="text-sm text-muted mb-3">Tell us what seemed inaccurate or unhelpful. Your report is logged for admin review.</p>
      <div class="form-group">
        <label class="form-label" for="pp-flag-reason">Reason</label>
        <textarea id="pp-flag-reason" class="form-control" placeholder="Describe the issue..."></textarea>
      </div>`,
    confirmLabel: "Submit report",
    onConfirm: async (modal) => {
      const reason = modal.querySelector("#pp-flag-reason").value.trim();
      if (!reason) return false;
      await apiRequest("/students/ai-feedback-report/", {
        method: "POST",
        body: { task, entity_id: String(entityId || ""), reason },
      });
      return true;
    },
  });
}

export function renderIcons() {
  if (window.lucide && typeof window.lucide.createIcons === "function") {
    window.lucide.createIcons();
  }
}
