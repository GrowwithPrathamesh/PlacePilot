import { apiRequest } from "/js/api.js";
import { initProtectedPage } from "/js/app.js";
import { renderBarChart } from "/js/charts.js";
import {
  badge,
  demoBadge,
  escapeHtml,
  renderIcons,
  showError,
  showLoading,
  statusBadge,
} from "/js/components.js";

const root = document.getElementById("page-root");
let filterState = { department_id: "", batch_id: "", role_id: "", include_provisional: false };

let dashboardRequest = null;
let dashboardRendered = false;

async function loadDashboard() {
  // After the first paint, keep the page on screen (dimmed) while filters reload, and drop outdated requests.
  if (dashboardRendered) root.style.opacity = "0.6";
  else showLoading(root, "Loading placement cell dashboard...");
  if (dashboardRequest) dashboardRequest.abort();
  dashboardRequest = new AbortController();
  const mine = dashboardRequest;
  try {
    const qs = new URLSearchParams();
    if (filterState.department_id) qs.set("department_id", filterState.department_id);
    if (filterState.batch_id) qs.set("batch_id", filterState.batch_id);
    if (filterState.role_id) qs.set("role_id", filterState.role_id);
    if (filterState.include_provisional) qs.set("include_provisional", "true");
    const res = await apiRequest(`/tpo/dashboard/?${qs.toString()}`, { signal: mine.signal });
    render(res.data);
    dashboardRendered = true;
    root.style.opacity = "1";
  } catch (err) {
    if (err?.aborted) return;
    root.style.opacity = "1";
    showError(root, err.message, loadDashboard);
  }
}

function render(data) {
  const k = data.kpis || {};
  const filters = data.filters || { departments: [], batches: [], roles: [] };
  const gaps = data.top_skill_gaps || [];
  const drives = data.drives || [];
  const recs = data.pending_training || [];

  root.innerHTML = `
    <div class="page-header">
      <div>
        <div class="flex items-center gap-2 flex-wrap">
          <h1>TPO Dashboard</h1>
          ${data.is_demo_batch ? demoBadge(true) : ""}
        </div>
        <p>Institution-wide placement readiness, skill gaps, drives, and training plans (respecting student privacy toggles).</p>
      </div>
      <a href="/tpo/drives" class="btn btn-primary btn-sm"><i data-lucide="plus"></i> Manage Drives</a>
    </div>

    <div class="card mb-5">
      <div class="filter-bar">
        <select class="form-control" id="f-dept" aria-label="Filter by department" style="max-width:200px;">
          <option value="">All Departments</option>
          ${filters.departments.map((d) => `<option value="${d.id}" ${String(d.id) === String(filterState.department_id) ? "selected" : ""}>${escapeHtml(d.code)} — ${escapeHtml(d.name)}</option>`).join("")}
        </select>
        <select class="form-control" id="f-batch" aria-label="Filter by batch" style="max-width:190px;">
          <option value="">All Batches</option>
          ${filters.batches.map((b) => `<option value="${b.id}" ${String(b.id) === String(filterState.batch_id) ? "selected" : ""}>${escapeHtml(b.batch_name)}</option>`).join("")}
        </select>
        <select class="form-control" id="f-role" aria-label="Filter by target role" style="max-width:220px;">
          <option value="">All Target Roles</option>
          ${filters.roles.map((r) => `<option value="${r.id}" ${String(r.id) === String(filterState.role_id) ? "selected" : ""}>${escapeHtml(r.title)}</option>`).join("")}
        </select>
        <label class="flex items-center gap-2 text-sm" style="cursor:pointer;">
          <input type="checkbox" id="f-prov" ${filterState.include_provisional ? "checked" : ""} />
          <span>Include provisional readiness scores</span>
        </label>
      </div>
    </div>

    <div class="grid grid-4 mb-5">
      <div class="kpi-card">
        <div class="kpi-label">Verified Students</div>
        <div class="kpi-value">${k.verified_students ?? 0}</div>
        <div class="kpi-meta">${k.active_30d ?? 0} active in last 30 days</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Avg Readiness</div>
        <div class="kpi-value">${k.avg_readiness !== null && k.avg_readiness !== undefined ? `${k.avg_readiness}` : "—"}</div>
        <div class="kpi-meta">${k.readiness_sample_size ?? 0} shared · ${k.not_sharing_readiness ?? 0} private</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Active Drives</div>
        <div class="kpi-value">${k.active_drives ?? 0}</div>
        <div class="kpi-meta">${drives.length} published total</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Pending Training</div>
        <div class="kpi-value">${k.pending_recommendations ?? 0}</div>
        <div class="kpi-meta"><a href="/tpo/training">Review recommendations →</a></div>
      </div>
    </div>

    <div class="grid grid-2 mb-5">
      <div class="card">
        <div class="card-header">
          <div>
            <div class="card-title">Top Batch Skill Gaps</div>
            <div class="card-subtitle">% of assessed sharing students below required level (${data.not_sharing_assessment_count ?? 0} not sharing)</div>
          </div>
          <a href="/tpo/analytics" class="btn btn-secondary btn-sm">Full Analytics</a>
        </div>
        ${gaps.length ? `<div class="chart-box"><canvas id="tpo-gap-chart"></canvas></div>` : `<div class="state-box"><p class="text-sm text-muted">No shared skill gap evidence in this filter.</p></div>`}
      </div>

      <div class="card">
        <div class="card-header">
          <div>
            <div class="card-title">Published Placement Drives</div>
            <div class="card-subtitle">Eligible counts include only students sharing Academic Marks</div>
          </div>
          <a href="/tpo/bottlenecks" class="btn btn-secondary btn-sm">Bottleneck Funnel</a>
        </div>
        ${drives.length ? `
          <div class="table-wrap">
            <table class="table">
              <thead><tr><th>Drive</th><th>Status</th><th>Eligible</th><th>Applied</th></tr></thead>
              <tbody>
                ${drives.map((d) => `
                  <tr>
                    <td>
                      <div class="fw-600">${escapeHtml(d.title)} ${demoBadge(d.is_demo)}</div>
                      <div class="text-xs text-muted">${escapeHtml(d.company_name)}</div>
                    </td>
                    <td>${statusBadge(d.status)}</td>
                    <td class="mono fw-700">${d.eligible_count}</td>
                    <td class="mono">${d.applied_count}</td>
                  </tr>`).join("")}
              </tbody>
            </table>
          </div>` : `<div class="state-box"><p class="text-sm text-muted">No published drives yet.</p></div>`}
      </div>
    </div>

    <div class="card">
      <div class="card-header">
        <div>
          <div class="card-title">Pending Training Recommendations</div>
          <div class="card-subtitle">Rule-based and faculty-submitted proposals awaiting TPO approval</div>
        </div>
        <a href="/tpo/training" class="btn btn-secondary btn-sm">Approve / Reject</a>
      </div>
      ${recs.length ? `
        <div class="table-wrap">
          <table class="table">
            <thead><tr><th>Topic / Skill</th><th>Source</th><th>Priority</th><th>Gap %</th><th>Reason</th></tr></thead>
            <tbody>
              ${recs.map((r) => `
                <tr>
                  <td class="fw-600">${escapeHtml(r.topic)}</td>
                  <td>${badge(r.source, r.source === "FACULTY" ? "info" : "neutral")}</td>
                  <td>${statusBadge(r.priority)}</td>
                  <td class="mono">${r.gap_percentage !== null ? `${r.gap_percentage}%` : "—"}</td>
                  <td class="text-sm">${escapeHtml(r.reason)}</td>
                </tr>`).join("")}
            </tbody>
          </table>
        </div>` : `<p class="text-sm text-muted">No pending recommendations right now.</p>`}
    </div>`;

  if (gaps.length) {
    renderBarChart("tpo-gap-chart", {
      labels: gaps.map((g) => g.skill),
      datasets: [
        {
          label: "Students with gap (%)",
          data: gaps.map((g) => g.gap_percentage ?? 0),
          backgroundColor: "#d97706",
          borderRadius: 6,
        },
      ],
      horizontal: true,
      maxVal: 100,
    });
  }

  root.querySelector("#f-dept").addEventListener("change", (e) => { filterState.department_id = e.target.value; loadDashboard(); });
  root.querySelector("#f-batch").addEventListener("change", (e) => { filterState.batch_id = e.target.value; loadDashboard(); });
  root.querySelector("#f-role").addEventListener("change", (e) => { filterState.role_id = e.target.value; loadDashboard(); });
  root.querySelector("#f-prov").addEventListener("change", (e) => { filterState.include_provisional = e.target.checked; loadDashboard(); });
  renderIcons();
}

initProtectedPage({ roles: ["TPO"], title: "TPO Dashboard", onReady: loadDashboard });
