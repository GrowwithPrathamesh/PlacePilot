import { apiRequest } from "/js/api.js";
import { initProtectedPage } from "/js/app.js";
import { badge, demoBadge, escapeHtml, renderIcons, showError, showLoading } from "/js/components.js";

const root = document.getElementById("page-root");
let selectedDriveId = new URLSearchParams(window.location.search).get("drive") || "";

async function loadFunnel() {
  showLoading(root, "Calculating stage-wise drop-off funnel...");
  try {
    const qs = selectedDriveId ? `?drive=${encodeURIComponent(selectedDriveId)}` : "";
    const res = await apiRequest(`/tpo/bottlenecks/${qs}`);
    render(res.data);
  } catch (err) {
    showError(root, err.message, loadFunnel);
  }
}

function render(data) {
  const drives = data.drives || [];
  const stages = data.stages || [];
  const rows = data.rows || [];
  const maxCount = Math.max(1, ...stages.map((s) => s.count || 0));

  root.innerHTML = `
    <div class="page-header">
      <div>
        <div class="flex items-center gap-2 flex-wrap">
          <h1>Bottleneck Funnel</h1>
          ${data.drive?.is_demo ? demoBadge(true) : ""}
        </div>
        <p>Identify where the most students drop off (by count and by percentage). Pending students are excluded from drop-offs.</p>
      </div>
      ${drives.length ? `
        <select class="form-control" id="drive-select" style="max-width:300px;" aria-label="Select drive">
          ${drives.map((d) => `<option value="${escapeHtml(d.id)}" ${d.id === data.drive?.id ? "selected" : ""}>${escapeHtml(d.title)}</option>`).join("")}
        </select>` : ""}
    </div>

    ${stages.length ? `
      <div class="grid grid-3 mb-5">
        <div class="kpi-card">
          <div class="kpi-label">Largest Drop (Count)</div>
          <div class="kpi-value" style="font-size:1.35rem;color:var(--color-danger);">${escapeHtml(data.largest_drop_count || "—")}</div>
          <div class="kpi-meta">Stage losing the most candidates</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Largest Drop (%)</div>
          <div class="kpi-value" style="font-size:1.35rem;color:var(--color-accent);">${escapeHtml(data.largest_drop_pct || "—")}</div>
          <div class="kpi-meta">Highest relative loss between stages</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Pending / Withdrawn</div>
          <div class="kpi-value">${data.pending ?? 0} <span class="text-sm text-muted">/ ${data.withdrawn ?? 0}</span></div>
          <div class="kpi-meta">Tracked separately from drop-off</div>
        </div>
      </div>

      <div class="card mb-5">
        <div class="card-header"><div class="card-title">Visual Stage Funnel</div></div>
        <div class="flex-col gap-3">
          ${stages.map((s) => {
            const pct = Math.round(((s.count || 0) / maxCount) * 100);
            const isBiggest = s.name === data.largest_drop_count || s.name === data.largest_drop_pct;
            return `
              <div class="funnel-row">
                <div class="flex justify-between text-sm mb-1">
                  <span class="fw-600">${escapeHtml(s.name)} ${isBiggest ? badge("Bottleneck", "danger") : ""}</span>
                  <span class="mono fw-700">${s.count}</span>
                </div>
                <div class="progress-track" style="height:20px;">
                  <div class="progress-fill ${isBiggest ? "danger" : ""}" style="width:${pct}%;"></div>
                </div>
              </div>`;
          }).join("")}
        </div>
      </div>

      <div class="card">
        <div class="card-header"><div class="card-title">Stage-to-Stage Drop-off Table</div></div>
        <div class="table-wrap">
          <table class="table">
            <thead><tr><th>To Stage</th><th>Previous</th><th>Current</th><th>Drop Count</th><th>Drop %</th><th>Flags</th></tr></thead>
            <tbody>
              ${rows.map((r) => {
                const isMaxCnt = r.to_stage === data.largest_drop_count;
                const isMaxPct = r.to_stage === data.largest_drop_pct;
                return `
                  <tr>
                    <td class="fw-600">${escapeHtml(r.to_stage)}</td>
                    <td class="mono">${r.previous}</td>
                    <td class="mono">${r.current}</td>
                    <td class="mono fw-700">${r.drop}</td>
                    <td class="mono fw-700">${r.drop_pct !== null ? `${r.drop_pct}%` : "N/A"}</td>
                    <td>
                      ${isMaxCnt ? badge("Largest count", "danger") : ""}
                      ${isMaxPct ? badge("Largest %", "warning") : ""}
                    </td>
                  </tr>`;
              }).join("")}
            </tbody>
          </table>
        </div>
      </div>` : `<div class="card"><div class="state-box"><p class="text-sm text-muted">No placement drives with stage results available yet.</p></div></div>`}`;

  root.querySelector("#drive-select")?.addEventListener("change", (e) => {
    selectedDriveId = e.target.value;
    loadFunnel();
  });
  renderIcons();
}

initProtectedPage({ roles: ["TPO"], title: "Bottleneck Funnel", onReady: loadFunnel });
