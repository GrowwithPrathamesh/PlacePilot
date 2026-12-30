import { apiRequest } from "/js/api.js";
import { initProtectedPage } from "/js/app.js";
import { escapeHtml, renderIcons, showError, showLoading } from "/js/components.js";
import { showToast } from "/js/notifications.js";

const root = document.getElementById("page-root");

async function loadConfig() {
  showLoading(root, "Loading system configuration...");
  try {
    const res = await apiRequest("/manage/config/");
    render(res.data.config || {});
  } catch (err) {
    showError(root, err.message, loadConfig);
  }
}

function render(cfg) {
  const keys = Object.keys(cfg);
  root.innerHTML = `
    <div class="page-header">
      <div>
        <h1>System Configuration</h1>
        <p>Edit scoring weights, thresholds, and readiness bands stored in <code>SystemConfig</code>. Every change is audit-logged.</p>
      </div>
    </div>

    <div class="banner banner-info mb-4">
      <i data-lucide="info"></i>
      <span>For <code>readiness_weights</code>, all numeric values must sum to exactly <strong>1.0</strong>.</span>
    </div>

    <div class="flex-col gap-4">
      ${keys.map((key) => `
        <div class="card">
          <div class="card-header">
            <div class="card-title mono">${escapeHtml(key)}</div>
            <button type="button" class="btn btn-primary btn-sm" data-save-cfg="${escapeHtml(key)}">Save</button>
          </div>
          <textarea class="form-control mono text-xs" rows="6" data-cfg-text="${escapeHtml(key)}">${escapeHtml(JSON.stringify(cfg[key], null, 2))}</textarea>
        </div>`).join("")}
    </div>`;

  root.querySelectorAll("[data-save-cfg]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const key = btn.dataset.saveCfg;
      const raw = root.querySelector(`[data-cfg-text="${key}"]`).value;
      let parsed;
      try {
        parsed = JSON.parse(raw);
      } catch (_) {
        showToast(`Invalid JSON syntax in ${key}.`, "error");
        return;
      }
      if (key === "readiness_weights") {
        const sum = Object.values(parsed).reduce((acc, v) => acc + Number(v), 0);
        if (Math.abs(sum - 1.0) > 0.001) {
          showToast(`Readiness weights must sum to 1.0 (currently ${sum.toFixed(3)}).`, "error");
          return;
        }
      }
      try {
        const res = await apiRequest("/manage/config/", { method: "PATCH", body: { key, value: parsed } });
        showToast(res.message || `${key} saved.`, "success");
      } catch (err) {
        showToast(err.message || "Could not save configuration.", "error");
      }
    });
  });

  renderIcons();
}

initProtectedPage({ roles: ["ADMIN"], title: "System Configuration", onReady: loadConfig });
