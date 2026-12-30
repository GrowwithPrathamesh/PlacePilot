import { apiRequest } from "/js/api.js";
import { initProtectedPage } from "/js/app.js";
import { renderBarChart } from "/js/charts.js";
import { badge, escapeHtml, formatDateIST, renderIcons, showError, showLoading, statusBadge } from "/js/components.js";

const root = document.getElementById("page-root");

async function loadDashboard() {
  showLoading(root, "Loading faculty mentor dashboard...");
  try {
    const res = await apiRequest("/faculty/dashboard/");
    render(res.data);
  } catch (err) {
    showError(root, err.message, loadDashboard);
  }
}

function render(data) {
  if (!data.has_assigned_batches) {
    root.innerHTML = `
      <div class="page-header"><div><h1>Faculty Dashboard</h1><p>Mentor assigned batches using shared student progress data.</p></div></div>
      <div class="card">
        <div class="state-box">
          <h3>No batch assigned yet</h3>
          <p>${escapeHtml(data.message || "Contact your college administrator to assign your mentoring batches.")}</p>
        </div>
      </div>`;
    renderIcons();
    return;
  }

  const gaps = data.top_skill_gaps || [];
  const suggestions = data.suggestions || [];

  root.innerHTML = `
    <div class="page-header">
      <div>
        <h1>Faculty Dashboard</h1>
        <p>Assigned batches: ${data.batches.map((b) => escapeHtml(b.batch_name)).join(", ")}</p>
      </div>
      <a href="/faculty/suggestions" class="btn btn-primary btn-sm"><i data-lucide="lightbulb"></i> Submit Training Suggestion</a>
    </div>

    <div class="grid grid-3 mb-6">
      <div class="kpi-card">
        <div class="kpi-label">Assigned Batches</div>
        <div class="kpi-value">${data.batches.length}</div>
        <div class="kpi-meta">${data.batches.map((b) => escapeHtml(b.department_code)).join(", ")}</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Students in Scope</div>
        <div class="kpi-value">${data.student_count ?? 0}</div>
        <div class="kpi-meta">${data.not_sharing_assessment ?? 0} keeping assessments private</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">My Suggestions</div>
        <div class="kpi-value">${suggestions.length}</div>
        <div class="kpi-meta"><a href="/faculty/suggestions">View status →</a></div>
      </div>
    </div>

    <div class="grid grid-2">
      <div class="card">
        <div class="card-header">
          <div class="card-title">Top Skill Gaps (Assigned Batches)</div>
          <a href="/faculty/skill-gaps" class="btn btn-secondary btn-sm">Details</a>
        </div>
        ${gaps.length ? `<div class="chart-box"><canvas id="fac-gap-chart"></canvas></div>` : `<p class="text-sm text-muted">No shared skill gap data yet.</p>`}
      </div>

      <div class="card">
        <div class="card-header">
          <div class="card-title">Recent Training Suggestions</div>
          <a href="/faculty/suggestions" class="btn btn-secondary btn-sm">New</a>
        </div>
        ${suggestions.length ? `
          <div class="table-wrap">
            <table class="table">
              <thead><tr><th>Topic</th><th>Priority</th><th>Status</th><th>Date</th></tr></thead>
              <tbody>
                ${suggestions.map((s) => `
                  <tr>
                    <td class="fw-600">${escapeHtml(s.topic)}</td>
                    <td>${statusBadge(s.priority)}</td>
                    <td>${statusBadge(s.status)}</td>
                    <td class="text-xs text-muted">${formatDateIST(s.created_at)}</td>
                  </tr>`).join("")}
              </tbody>
            </table>
          </div>` : `<p class="text-sm text-muted">You haven't submitted any training suggestions yet.</p>`}
      </div>
    </div>`;

  if (gaps.length) {
    renderBarChart("fac-gap-chart", {
      labels: gaps.map((g) => g.skill),
      datasets: [{ label: "Gap %", data: gaps.map((g) => g.gap_percentage ?? 0), backgroundColor: "#1e40af", borderRadius: 6 }],
      horizontal: true,
      maxVal: 100,
    });
  }
  renderIcons();
}

initProtectedPage({ roles: ["FACULTY"], title: "Faculty Dashboard", onReady: loadDashboard });
