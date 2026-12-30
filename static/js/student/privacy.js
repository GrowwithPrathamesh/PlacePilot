import { apiRequest } from "/js/api.js";
import { initProtectedPage } from "/js/app.js";
import { badge, escapeHtml, formatDateIST, renderIcons, showError, showLoading } from "/js/components.js";
import { showToast } from "/js/notifications.js";

const root = document.getElementById("page-root");

async function loadPrivacy() {
  showLoading(root, "Loading privacy controls...");
  try {
    const [permRes, histRes] = await Promise.all([
      apiRequest("/privacy/permissions/"),
      apiRequest("/privacy/data-access-history/"),
    ]);
    render(permRes.data.permissions || [], permRes.data.ai_disclosure || "", histRes.data.results || []);
  } catch (err) {
    showError(root, err.message, loadPrivacy);
  }
}

function render(permissions, aiDisclosure, history) {
  root.innerHTML = `
    <div class="page-header">
      <div>
        <h1>Privacy & Sharing Settings</h1>
        <p>You own your data. Turning a switch OFF immediately hides that category from TPO and faculty views and future aggregate charts.</p>
      </div>
    </div>

    <div class="banner banner-info mb-4">
      <i data-lucide="sparkles"></i>
      <span><strong>AI Data Disclosure:</strong> ${escapeHtml(aiDisclosure)}</span>
    </div>

    <div class="card mb-6">
      <h3 class="mb-1">Institutional Sharing Controls</h3>
      <p class="text-sm text-muted mb-4">Default for new students: OFF for everything except Basic Profile. Academic Marks must be ON to apply to a drive.</p>
      <div class="flex-col gap-3">
        ${permissions.map((p) => `
          <div class="card-flat flex items-center justify-between flex-wrap gap-3" style="padding:14px 16px;">
            <div style="flex:1;min-width:220px;">
              <div class="flex items-center gap-2 flex-wrap">
                <span class="fw-600">${escapeHtml(p.label)}</span>
                ${p.granted ? badge("Shared", "success") : badge("Private", "neutral")}
              </div>
              <p class="text-sm text-muted mt-1">${escapeHtml(p.description)}</p>
              <div class="text-xs text-muted mt-1">
                ${p.granted && p.granted_at ? `Shared since ${formatDateIST(p.granted_at, true)}` : (!p.granted && p.revoked_at ? `Revoked on ${formatDateIST(p.revoked_at, true)}` : "Default setting")}
              </div>
            </div>
            <label class="switch" aria-label="Toggle ${escapeHtml(p.label)}">
              <input type="checkbox" data-perm="${escapeHtml(p.permission_type)}" ${p.granted ? "checked" : ""} />
              <span class="switch-slider"></span>
            </label>
          </div>`).join("")}
      </div>
    </div>

    <div class="card">
      <h3 class="mb-1">Who Viewed My Data</h3>
      <p class="text-sm text-muted mb-4">Audit history logged whenever a TPO or faculty member opens your detailed record.</p>
      ${history.length ? `
        <div class="table-wrap">
          <table>
            <thead><tr><th>Viewer</th><th>Role</th><th>Category Accessed</th><th>Date & Time (IST)</th></tr></thead>
            <tbody>
              ${history.map((h) => `
                <tr>
                  <td class="fw-600">${escapeHtml(h.viewer_name)}</td>
                  <td>${badge(h.viewer_role, "info")}</td>
                  <td>${badge(h.category, "neutral")}</td>
                  <td class="text-xs text-muted">${formatDateIST(h.timestamp, true)}</td>
                </tr>`).join("")}
            </tbody>
          </table>
        </div>` : `<p class="text-sm text-muted">No institutional viewer has accessed your detailed record yet.</p>`}
    </div>`;

  root.querySelectorAll("[data-perm]").forEach((input) => {
    input.addEventListener("change", async () => {
      const cat = input.dataset.perm;
      const granted = input.checked;
      try {
        await apiRequest("/privacy/permissions/", {
          method: "PATCH",
          body: { permission_type: cat, granted },
        });
        showToast(`${cat} sharing turned ${granted ? "ON" : "OFF"}.`, "success");
        await loadPrivacy();
      } catch (err) {
        input.checked = !granted;
        showToast(err.message || "Could not update setting.", "error");
      }
    });
  });

  renderIcons();
}

initProtectedPage({ roles: ["STUDENT"], title: "Privacy Settings", onReady: loadPrivacy });
