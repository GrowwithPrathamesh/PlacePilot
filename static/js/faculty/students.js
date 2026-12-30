import { apiRequest } from "/js/api.js";
import { initProtectedPage } from "/js/app.js";
import { badge, demoBadge, escapeHtml, renderIcons, showError, showLoading } from "/js/components.js";

const root = document.getElementById("page-root");
let selectedBatch = "";

async function loadStudents() {
  showLoading(root, "Loading assigned students...");
  try {
    const qs = selectedBatch ? `?batch_id=${encodeURIComponent(selectedBatch)}` : "";
    const [bRes, sRes] = await Promise.all([
      apiRequest("/faculty/batches/"),
      apiRequest(`/faculty/students/${qs}`),
    ]);
    render(bRes.data.results || [], sRes.data.results || []);
  } catch (err) {
    showError(root, err.message, loadStudents);
  }
}

function render(batches, students) {
  root.innerHTML = `
    <div class="page-header">
      <div>
        <h1>Assigned Students</h1>
        <p>Scoped strictly to your assigned batches. Private categories appear as "Not shared".</p>
      </div>
      ${batches.length ? `
        <select class="form-control" id="fac-batch-filter" style="max-width:220px;" aria-label="Filter by batch">
          <option value="">All Assigned Batches</option>
          ${batches.map((b) => `<option value="${b.id}" ${String(b.id) === String(selectedBatch) ? "selected" : ""}>${escapeHtml(b.batch_name)}</option>`).join("")}
        </select>` : ""}
    </div>

    <div class="card">
      ${students.length ? `
        <div class="table-wrap">
          <table class="table">
            <thead><tr><th>Student</th><th>Batch</th><th>Target Role</th><th>Assessments</th><th>Readiness</th><th>Roadmap</th></tr></thead>
            <tbody>
              ${students.map((s) => `
                <tr>
                  <td>
                    <div class="fw-600">${escapeHtml(s.full_name)} ${demoBadge(s.is_demo)}</div>
                    <div class="text-xs text-muted mono">${escapeHtml(s.enrollment_number)}</div>
                  </td>
                  <td>${escapeHtml(s.batch_name || "—")}</td>
                  <td class="text-sm">${escapeHtml(s.target_role_title || "Not selected")}</td>
                  <td class="text-sm">${s.assessment_summary ? `${s.assessment_summary.high_gaps} high / ${s.assessment_summary.moderate_gaps} mod gaps` : (s.privacy?.ASSESSMENT ? "No run yet" : badge("Not shared", "neutral"))}</td>
                  <td class="mono">${s.readiness?.overall_score !== null && s.readiness?.overall_score !== undefined ? `${s.readiness.display_score ?? s.readiness.overall_score}` : (s.privacy?.READINESS ? "—" : badge("Not shared", "neutral"))}</td>
                  <td class="mono">${s.roadmap ? `${Math.round(s.roadmap.progress_percentage)}%` : (s.privacy?.ROADMAP ? "—" : badge("Not shared", "neutral"))}</td>
                </tr>`).join("")}
            </tbody>
          </table>
        </div>` : `<div class="state-box"><p class="text-sm text-muted">No students found in your assigned batches.</p></div>`}
    </div>`;

  root.querySelector("#fac-batch-filter")?.addEventListener("change", (e) => {
    selectedBatch = e.target.value;
    loadStudents();
  });
  renderIcons();
}

initProtectedPage({ roles: ["FACULTY"], title: "Assigned Students", onReady: loadStudents });
