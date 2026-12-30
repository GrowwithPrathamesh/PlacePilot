import { apiRequest } from "/js/api.js";
import { initProtectedPage } from "/js/app.js";
import { renderBarChart } from "/js/charts.js";
import { badge, escapeHtml, renderIcons, showError, showLoading, statusBadge } from "/js/components.js";

const root = document.getElementById("page-root");

async function loadAnalytics() {
  showLoading(root, "Loading batch analytics...");
  try {
    const res = await apiRequest("/tpo/analytics/");
    render(res.data);
  } catch (err) {
    showError(root, err.message, loadAnalytics);
  }
}

function render(data) {
  const dist = data.readiness_distribution || {};
  const gaps = data.skill_gaps || [];
  const activities = data.training_effectiveness || [];

  root.innerHTML = `
    <div class="page-header">
      <div>
        <h1>Batch Analytics</h1>
        <p>Readiness distribution bands, skill gaps, and training effectiveness across ${data.total_in_scope ?? 0} students in scope.</p>
      </div>
    </div>

    <div class="grid grid-2 mb-5">
      <div class="card">
        <div class="card-header">
          <div class="card-title">Readiness Band Distribution</div>
          <div class="card-subtitle">Students who keep Readiness private are listed separately</div>
        </div>
        <div class="chart-box"><canvas id="band-dist-chart"></canvas></div>
      </div>

      <div class="card">
        <div class="card-header">
          <div class="card-title">Skill Gap Breakdown (${data.not_sharing_assessment ?? 0} not sharing)</div>
        </div>
        ${gaps.length ? `
          <div class="table-wrap">
            <table class="table">
              <thead><tr><th>Skill</th><th>Assessed</th><th>Gap Count</th><th>Gap %</th><th>Priority</th></tr></thead>
              <tbody>
                ${gaps.map((g) => `
                  <tr>
                    <td class="fw-600">${escapeHtml(g.skill)} ${g.small_group_note ? `<div class="text-xs text-muted">${escapeHtml(g.small_group_note)}</div>` : ""}</td>
                    <td class="mono">${g.assessed}</td>
                    <td class="mono">${g.gap_count}</td>
                    <td class="mono fw-700">${g.gap_percentage !== null ? `${g.gap_percentage}%` : "—"}</td>
                    <td>${g.recommended_priority ? statusBadge(g.recommended_priority) : badge("Monitor", "neutral")}</td>
                  </tr>`).join("")}
              </tbody>
            </table>
          </div>` : `<p class="text-sm text-muted">No shared skill gap data yet.</p>`}
      </div>
    </div>

    <div class="card">
      <div class="card-header">
        <div class="card-title">Training Effectiveness</div>
        <div class="card-subtitle">Baseline vs follow-up gap percentages after scheduled training activities</div>
      </div>
      ${activities.length ? `
        <div class="table-wrap">
          <table class="table">
            <thead><tr><th>Training Activity</th><th>Status</th><th>Baseline Gap %</th><th>Follow-up Gap %</th><th>Delta</th></tr></thead>
            <tbody>
              ${activities.map((a) => {
                const delta = a.baseline_gap_percentage !== null && a.followup_gap_percentage !== null
                  ? (a.followup_gap_percentage - a.baseline_gap_percentage).toFixed(1)
                  : null;
                return `
                  <tr>
                    <td class="fw-600">${escapeHtml(a.title)}</td>
                    <td>${statusBadge(a.status)}</td>
                    <td class="mono">${a.baseline_gap_percentage !== null ? `${a.baseline_gap_percentage}%` : "—"}</td>
                    <td class="mono">${a.followup_gap_percentage !== null ? `${a.followup_gap_percentage}%` : "—"}</td>
                    <td class="mono fw-700">${delta !== null ? `${delta > 0 ? "+" : ""}${delta}%` : "Pending"}</td>
                  </tr>`;
              }).join("")}
            </tbody>
          </table>
        </div>` : `<p class="text-sm text-muted">Approve a training recommendation to begin tracking effectiveness.</p>`}
    </div>`;

  renderBarChart("band-dist-chart", {
    labels: Object.keys(dist).map((k) => k.split(" (")[0]),
    datasets: [
      {
        label: "Students",
        data: Object.values(dist),
        backgroundColor: "#1e40af",
        borderRadius: 6,
      },
    ],
  });
  renderIcons();
}

initProtectedPage({ roles: ["TPO"], title: "Batch Analytics", onReady: loadAnalytics });
