import { apiRequest } from "/js/api.js";
import { initProtectedPage } from "/js/app.js";
import { renderBarChart } from "/js/charts.js";
import { badge, escapeHtml, renderIcons, showError, showLoading, statusBadge } from "/js/components.js";

const root = document.getElementById("page-root");

async function loadGaps() {
  showLoading(root, "Loading batch skill gaps...");
  try {
    const res = await apiRequest("/faculty/skill-gaps/");
    render(res.data);
  } catch (err) {
    showError(root, err.message, loadGaps);
  }
}

function render(data) {
  const skills = data.skills || [];
  root.innerHTML = `
    <div class="page-header">
      <div>
        <h1>Batch Skill Gaps</h1>
        <p>${data.total_in_scope ?? 0} students in scope · ${data.not_sharing_count ?? 0} keeping assessments private (never counted as weak).</p>
      </div>
      <a href="/faculty/suggestions" class="btn btn-primary btn-sm">Suggest Training</a>
    </div>

    ${skills.length ? `
      <div class="card mb-5">
        <div class="card-header"><div class="card-title">Gap Percentage by Skill</div></div>
        <div class="chart-box"><canvas id="fac-all-gaps-chart"></canvas></div>
      </div>

      <div class="card">
        <div class="card-header"><div class="card-title">Detailed Breakdown</div></div>
        <div class="table-wrap">
          <table class="table">
            <thead><tr><th>Skill</th><th>Category</th><th>Assessed</th><th>Gap Count</th><th>Not Assessed</th><th>Gap %</th><th>Priority</th></tr></thead>
            <tbody>
              ${skills.map((s) => `
                <tr>
                  <td class="fw-600">${escapeHtml(s.skill)} ${s.small_group_note ? `<div class="text-xs text-warning">${escapeHtml(s.small_group_note)}</div>` : ""}</td>
                  <td class="text-xs">${escapeHtml(s.category)}</td>
                  <td class="mono">${s.assessed}</td>
                  <td class="mono">${s.gap_count}</td>
                  <td class="mono">${s.not_assessed}</td>
                  <td class="mono fw-700">${s.gap_percentage !== null ? `${s.gap_percentage}%` : "—"}</td>
                  <td>${s.recommended_priority ? statusBadge(s.recommended_priority) : badge("Monitor", "neutral")}</td>
                </tr>`).join("")}
            </tbody>
          </table>
        </div>
      </div>` : `<div class="card"><div class="state-box"><p class="text-sm text-muted">No shared skill gap data available yet for your assigned batches.</p></div></div>`}`;

  if (skills.length) {
    renderBarChart("fac-all-gaps-chart", {
      labels: skills.map((s) => s.skill),
      datasets: [{ label: "Gap %", data: skills.map((s) => s.gap_percentage ?? 0), backgroundColor: "#d97706", borderRadius: 6 }],
      maxVal: 100,
    });
  }
  renderIcons();
}

initProtectedPage({ roles: ["FACULTY"], title: "Batch Skill Gaps", onReady: loadGaps });
