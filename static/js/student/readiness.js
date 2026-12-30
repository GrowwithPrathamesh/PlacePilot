import { apiRequest } from "/js/api.js";
import { initProtectedPage } from "/js/app.js";
import { renderLineChart } from "/js/charts.js";
import { badge, escapeHtml, formatDateIST, renderIcons, showError, showLoading } from "/js/components.js";
import { showToast } from "/js/notifications.js";

const root = document.getElementById("page-root");

async function loadReadiness() {
  showLoading(root, "Loading placement readiness score...");
  try {
    const [bdRes, histRes] = await Promise.all([
      apiRequest("/readiness/breakdown/"),
      apiRequest("/readiness/history/"),
    ]);
    render(bdRes.data.readiness, bdRes.data.breakdown || [], histRes.data.results || []);
  } catch (err) {
    showError(root, err.message, loadReadiness);
  }
}

function render(rec, breakdown, history) {
  const hasScore = rec && rec.overall_score !== null && rec.overall_score !== undefined;
  const completedHist = [...history].filter((h) => h.overall_score !== null).reverse();
  const missingCount = (rec?.missing_categories || []).length;
  const usedCount = 4 - missingCount;

  root.innerHTML = `
    <div class="page-header">
      <div>
        <h1>Placement Readiness Score</h1>
        <p>Deterministic weighted score (no AI) calculated strictly from your verified assessments, projects, and completed mock interviews.</p>
      </div>
      <button type="button" class="btn btn-primary btn-sm" id="recalc-btn"><i data-lucide="refresh-cw"></i> Recalculate Score</button>
    </div>

    <div class="banner banner-info mb-4">
      <i data-lucide="info"></i>
      <span>This score shows preparation level. It does not guarantee placement.</span>
    </div>

    <div class="grid grid-2 mb-6">
      <div class="card">
        <div class="flex items-center justify-between flex-wrap gap-2 mb-2">
          <span class="kpi-label">Current Readiness</span>
          ${hasScore ? (rec.is_complete ? badge("Complete (4 of 4 categories)", "success") : badge(`Provisional — based on ${usedCount} of 4 categories`, "warning")) : badge("No evidence yet", "neutral")}
        </div>
        ${hasScore ? `
          <div class="flex items-baseline gap-3 mt-2">
            <span class="mono fw-700" style="font-size:3rem;color:var(--primary);line-height:1;">${rec.display_score ?? Math.round(rec.overall_score)}</span>
            <span class="text-muted fw-600">/ 100 (${rec.overall_score})</span>
          </div>
          <div class="fw-600 mt-2">${escapeHtml(rec.band || "")}</div>
          ${!rec.is_complete && rec.missing_categories?.length ? `<p class="text-xs text-warning mt-2">Missing evidence: ${escapeHtml(rec.missing_categories.join(", "))}. Missing categories are never counted as 0; weights are rescaled across available evidence.</p>` : ""}
          <p class="text-xs text-muted mt-3">Last calculated: ${formatDateIST(rec.calculated_at, true)}</p>
        ` : `
          <div class="state-box" style="padding:24px 0;">
            <h3>Take your first assessment to see your score</h3>
            <p>Missing data is never shown as 0. Complete a quiz, project evaluation, or mock interview to begin tracking readiness.</p>
            <a href="/student/assessments" class="btn btn-primary btn-sm mt-2">Go to Practice Tests</a>
          </div>`}
      </div>

      <div class="card">
        <h3 class="mb-3">Readiness History</h3>
        ${completedHist.length ? `<div class="chart-box" style="height:220px;"><canvas id="readiness-history-chart"></canvas></div>` : `<div class="state-box"><p class="text-sm text-muted">History records are append-only and will appear here as you recalculate.</p></div>`}
      </div>
    </div>

    <div class="card">
      <h3 class="mb-1">Where This Score Came From</h3>
      <p class="text-sm text-muted mb-4">Every score keeps its source attempt, project, or interview session IDs for full auditability.</p>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Category</th><th>Weight</th><th>Score (0–100)</th><th>Source IDs</th></tr></thead>
          <tbody>
            ${breakdown.map((row) => `
              <tr>
                <td class="fw-600">${escapeHtml(row.category)}</td>
                <td class="mono">${Math.round(Number(row.weight || 0) * 100)}%</td>
                <td class="mono fw-700">${row.score !== null && row.score !== undefined ? `${row.score}` : `<span class="badge badge-neutral">Not evaluated</span>`}</td>
                <td class="mono text-xs text-muted">${row.sources?.length ? escapeHtml(row.sources.map((id) => String(id).slice(0, 8)).join(", ")) : "No source records yet"}</td>
              </tr>`).join("")}
          </tbody>
        </table>
      </div>
    </div>`;

  if (completedHist.length) {
    renderLineChart("readiness-history-chart", {
      labels: completedHist.map((h) => formatDateIST(h.calculated_at)),
      label: "Readiness",
      values: completedHist.map((h) => h.overall_score),
    });
  }

  root.querySelector("#recalc-btn").addEventListener("click", async () => {
    showLoading(root, "Recalculating readiness score and appending to history...");
    try {
      const res = await apiRequest("/readiness/calculate/", { method: "POST" });
      showToast(res.message || "Readiness recalculated.", "success");
      await loadReadiness();
    } catch (err) {
      showError(root, err.message, loadReadiness);
    }
  });

  renderIcons();
}

initProtectedPage({ roles: ["STUDENT"], title: "Readiness Score", onReady: loadReadiness });
