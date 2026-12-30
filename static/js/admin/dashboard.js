import { apiRequest } from "/js/api.js";
import { initProtectedPage } from "/js/app.js";
import { badge, escapeHtml, formatDateIST, renderIcons, showError, showLoading } from "/js/components.js";

const root = document.getElementById("page-root");

async function loadDashboard() {
  showLoading(root, "Loading admin dashboard...");
  try {
    const res = await apiRequest("/manage/dashboard/");
    render(res.data);
  } catch (err) {
    showError(root, err.message, loadDashboard);
  }
}

function render(data) {
  const u = data.users || {};
  const m = data.master_data || {};
  const ai = data.ai_health || {};
  const logs = data.recent_audit_logs || [];

  root.innerHTML = `
    <div class="page-header">
      <div>
        <h1>Admin Dashboard</h1>
        <p>Account verification, institutional hierarchy, master data, system configuration, and audit trail.</p>
      </div>
      <a href="/manage/users" class="btn btn-primary btn-sm"><i data-lucide="user-check"></i> Pending Approvals (${u.pending ?? 0})</a>
    </div>

    <div class="grid grid-4 mb-6">
      <div class="kpi-card">
        <div class="kpi-label">Pending Approvals</div>
        <div class="kpi-value" style="color:${(u.pending ?? 0) > 0 ? "var(--color-warning)" : "var(--color-text)"};">${u.pending ?? 0}</div>
        <div class="kpi-meta"><a href="/manage/users">Review queue →</a></div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Active Users</div>
        <div class="kpi-value">${u.active ?? 0}</div>
        <div class="kpi-meta">${u.students ?? 0} Students · ${u.faculty ?? 0} Faculty · ${u.tpos ?? 0} TPO</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Master Data</div>
        <div class="kpi-value">${m.skills ?? 0} <span class="text-sm text-muted">skills</span></div>
        <div class="kpi-meta">${m.job_roles ?? 0} roles · ${m.departments ?? 0} depts · ${m.batches ?? 0} batches</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">AI Calls & Feedback</div>
        <div class="kpi-value">${ai.total ?? 0}</div>
        <div class="kpi-meta">${ai.fallbacks ?? 0} fallbacks · ${ai.errors ?? 0} errors · ${data.open_ai_feedback ?? 0} open flags</div>
      </div>
    </div>

    <div class="card">
      <div class="card-header">
        <div class="card-title">Recent Audit Logs</div>
        <a href="/manage/audit-logs" class="btn btn-secondary btn-sm">View All</a>
      </div>
      ${logs.length ? `
        <div class="table-wrap">
          <table class="table">
            <thead><tr><th>Action</th><th>Actor</th><th>Entity</th><th>Description</th><th>Time (IST)</th></tr></thead>
            <tbody>
              ${logs.map((l) => `
                <tr>
                  <td>${badge(l.action, "info")}</td>
                  <td class="fw-600">${escapeHtml(l.actor)}</td>
                  <td class="text-xs mono">${escapeHtml(l.entity_type)}</td>
                  <td class="text-sm">${escapeHtml(l.description)}</td>
                  <td class="text-xs text-muted">${formatDateIST(l.timestamp, true)}</td>
                </tr>`).join("")}
            </tbody>
          </table>
        </div>` : `<p class="text-sm text-muted">No audit log entries recorded yet.</p>`}
    </div>`;
  renderIcons();
}

initProtectedPage({ roles: ["ADMIN"], title: "Admin Dashboard", onReady: loadDashboard });
