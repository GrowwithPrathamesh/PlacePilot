import { apiRequest } from "/js/api.js";
import { initProtectedPage } from "/js/app.js";
import { renderBarChart } from "/js/charts.js";
import { badge, escapeHtml, formatDateIST, showEmpty, showError, showLoading, statusBadge } from "/js/components.js";
import { showToast } from "/js/notifications.js";

const root = document.getElementById("page-root");

async function loadGaps(refresh = false) {
  showLoading(root, refresh ? "Recalculating skill gaps..." : "Loading skill gap analysis...");
  try {
    const res = await apiRequest("/skills/gap-analysis/", { method: refresh ? "POST" : "GET" });
    const d = res.data;
    if (!d.has_target_role) {
      root.innerHTML = `<div class="card"></div>`;
      return showEmpty(root.querySelector(".card"), "Select a target role first", "Skill gap analysis compares your assessed levels against a target job role.", "Choose target role", "/student/career-goals");
    }
    const skills = d.skills || [];
    const sum = d.summary || {};

    root.innerHTML = `
      <div class="page-header">
        <div>
          <h1>Skill Gap Analysis</h1>
          <p>Target role: <strong>${escapeHtml(d.job_role)}</strong> · Run saved ${escapeHtml(formatDateIST(d.created_at, true))}</p>
        </div>
        <div class="flex gap-2 flex-wrap">
          <button type="button" class="btn btn-secondary btn-sm" id="refresh-gap-btn">Recalculate run</button>
          <a class="btn btn-primary btn-sm" href="/student/roadmap">Open roadmap</a>
        </div>
      </div>

      <section class="grid-4">
        <div class="kpi-card"><div class="kpi-label">Strong</div><div class="kpi-value text-success">${sum.strong || 0}</div><div class="kpi-meta">Gap = 0</div></div>
        <div class="kpi-card"><div class="kpi-label">Moderate</div><div class="kpi-value text-warning">${sum.moderate || 0}</div><div class="kpi-meta">Gap = 1</div></div>
        <div class="kpi-card"><div class="kpi-label">High Gap</div><div class="kpi-value text-danger">${sum.high || 0}</div><div class="kpi-meta">Gap ≥ 2</div></div>
        <div class="kpi-card"><div class="kpi-label">Not Assessed</div><div class="kpi-value">${sum.not_assessed || 0}</div><div class="kpi-meta">Never counted as 0</div></div>
      </section>

      <div class="card">
        <div class="card-header"><div class="card-title">Required vs Effective Level</div><div class="card-subtitle">Priority = gap × importance × (1.5 if mandatory)</div></div>
        <div class="chart-box"><canvas id="gap-bar-canvas"></canvas></div>
      </div>

      <div class="card">
        <div class="card-header"><div class="card-title">Priority Breakdown</div></div>
        <div class="table-wrap">
          <table class="table">
            <thead><tr><th>Skill</th><th>Required</th><th>Effective</th><th>Gap</th><th>Class</th><th>Priority Score</th><th>Priority</th></tr></thead>
            <tbody>
              ${skills.map((s) => `<tr>
                <td><div class="fw-600">${escapeHtml(s.skill)}</div><div class="text-xs text-muted">${s.mandatory ? "Mandatory" : "Optional"} · Importance ${s.importance}</div></td>
                <td class="mono">${s.required}</td>
                <td class="mono">${s.effective ?? "—"}</td>
                <td class="mono fw-700">${s.gap ?? "—"}</td>
                <td>${statusBadge(s.class)}</td>
                <td class="mono">${s.priority_score !== null ? s.priority_score.toFixed(1) : "—"}</td>
                <td>${s.priority === "NONE" ? badge("NONE", "success") : statusBadge(s.priority)}</td>
              </tr>`).join("")}
            </tbody>
          </table>
        </div>
      </div>`;

    root.querySelector("#refresh-gap-btn").addEventListener("click", async () => {
      await loadGaps(true);
      showToast("New append-only skill gap run created.", "success");
    });

    if (skills.length) {
      renderBarChart("gap-bar-canvas", {
        labels: skills.map((s) => s.skill),
        datasets: [
          { label: "Required", data: skills.map((s) => s.required), backgroundColor: "#cbd5e1", borderRadius: 4 },
          { label: "Effective", data: skills.map((s) => s.effective ?? 0), backgroundColor: "#1e40af", borderRadius: 4 },
        ],
        maxVal: 5,
      });
    }
  } catch (err) {
    showError(root, err.message, () => loadGaps(false));
  }
}

initProtectedPage({ roles: ["STUDENT"], title: "Skill Gap Analysis", onReady: () => loadGaps(false) });
