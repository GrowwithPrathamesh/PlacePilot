import { apiRequest } from "/js/api.js";
import { initProtectedPage } from "/js/app.js";
import { badge, escapeHtml, formatDateIST, renderIcons, showError, showLoading } from "/js/components.js";
import { showToast } from "/js/notifications.js";
import { createLiveSearch, setResultsBusy } from "/js/search.js";

const root = document.getElementById("page-root");
let actionFilter = "";

async function loadLogs() {
  showLoading(root, "Loading immutable audit logs...");
  try {
    const qs = actionFilter ? `?action=${encodeURIComponent(actionFilter)}` : "";
    const res = await apiRequest(`/manage/audit-logs/${qs}`);
    render(res.data.results || []);
  } catch (err) {
    showError(root, err.message, loadLogs);
  }
}

function formatDiff(before, after) {
  if (!before && !after) return "—";
  const b = before ? `Before: ${JSON.stringify(before)}` : "";
  const a = after ? `After: ${JSON.stringify(after)}` : "";
  return [b, a].filter(Boolean).join(" → ");
}

function render(logs) {
  root.innerHTML = `
    <div class="page-header">
      <div>
        <h1>Audit Logs</h1>
        <p>Append-only security trail tracking approvals, role changes, privacy updates, criteria edits, and configuration changes.</p>
      </div>
    </div>

    <div class="card mb-4">
      <form id="audit-filter-form" class="flex gap-2 flex-wrap">
        <input type="search" id="af-action" class="form-control" style="max-width:280px;" placeholder="Filter by action (e.g. VERIFY_USER, CONFIG_CHANGE)" value="${escapeHtml(actionFilter)}" />
        <button type="submit" class="btn btn-primary btn-sm">Filter</button>
        <button type="button" class="btn btn-secondary btn-sm" id="af-clear" ${actionFilter ? "" : "hidden"}>Clear</button>
      </form>
    </div>

    <div id="audit-results">${logsCard(logs)}</div>`;

  bindFilters();
  renderIcons();
}

function bindFilters() {
  const input = root.querySelector("#af-action");
  const clearBtn = root.querySelector("#af-clear");
  const results = root.querySelector("#audit-results");
  const live = createLiveSearch({
    elements: [input],
    getParams: () => ({ action: input.value.trim() }),
    fetchResults: (params, signal) =>
      apiRequest(`/manage/audit-logs/${params.action ? `?action=${encodeURIComponent(params.action)}` : ""}`, { signal }),
    render: (res) => {
      actionFilter = input.value.trim();
      clearBtn.hidden = !actionFilter;
      results.innerHTML = logsCard(res.data.results || []);
    },
    setBusy: (busy) => setResultsBusy(results, busy),
    onError: (err) => showToast(err.message || "Search failed.", "error"),
  });
  live.setBaseline();
  root.querySelector("#audit-filter-form").addEventListener("submit", (e) => {
    e.preventDefault();
    live.run();
  });
  clearBtn.addEventListener("click", () => {
    input.value = "";
    clearBtn.hidden = true;
    live.run();
    input.focus();
  });
}

function logsCard(logs) {
  return `
    <div class="card">
      ${logs.length ? `
        <div class="table-wrap">
          <table class="table">
            <thead><tr><th>Timestamp (IST)</th><th>Action</th><th>Actor</th><th>Entity</th><th>Description</th><th>Diff</th></tr></thead>
            <tbody>
              ${logs.map((l) => `
                <tr>
                  <td class="text-xs text-muted" style="white-space:nowrap;">${formatDateIST(l.timestamp, true)}</td>
                  <td>${badge(l.action, "info")}</td>
                  <td>
                    <div class="fw-600 text-sm">${escapeHtml(l.actor)}</div>
                    <div class="text-xs text-muted">${escapeHtml(l.actor_email || "")}</div>
                  </td>
                  <td class="mono text-xs">${escapeHtml(l.entity_type)}<div class="text-muted">${escapeHtml(String(l.entity_id || "").slice(0, 12))}</div></td>
                  <td class="text-sm">${escapeHtml(l.description)}</td>
                  <td class="mono text-xs text-muted" style="max-width:260px;word-break:break-word;">${escapeHtml(formatDiff(l.before, l.after))}</td>
                </tr>`).join("")}
            </tbody>
          </table>
        </div>` : `<div class="state-box"><p class="text-sm text-muted">No matching audit logs found.</p></div>`}
    </div>`;
}

initProtectedPage({ roles: ["ADMIN"], title: "Audit Logs", onReady: loadLogs });
