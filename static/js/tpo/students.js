import { apiRequest } from "/js/api.js";
import { initProtectedPage } from "/js/app.js";
import {
  badge,
  demoBadge,
  escapeHtml,
  openModal,
  renderIcons,
  showError,
  showLoading,
} from "/js/components.js";
import { showToast } from "/js/notifications.js";
import { createLiveSearch, setResultsBusy } from "/js/search.js";

const root = document.getElementById("page-root");
let searchText = "";
let students = [];

async function loadStudents() {
  showLoading(root, "Loading students in your scope...");
  try {
    const qs = searchText ? `?q=${encodeURIComponent(searchText)}` : "";
    const res = await apiRequest(`/tpo/students/${qs}`);
    students = res.data.results || [];
    render();
  } catch (err) {
    showError(root, err.message, loadStudents);
  }
}

async function openStudentDetail(id) {
  try {
    const res = await apiRequest(`/tpo/students/${encodeURIComponent(id)}/`);
    const s = res.data.student;
    const priv = s.privacy || {};
    const academicHtml = s.academic
      ? `<div class="grid grid-3 gap-2">
          <div><span class="text-xs text-muted">CGPA</span><div class="mono fw-700">${s.academic.cgpa ?? "—"}</div></div>
          <div><span class="text-xs text-muted">10th %</span><div class="mono fw-700">${s.academic.tenth_percentage ?? "—"}</div></div>
          <div><span class="text-xs text-muted">12th / Dip %</span><div class="mono fw-700">${s.academic.twelfth_percentage ?? s.academic.diploma_percentage ?? "—"}</div></div>
          <div><span class="text-xs text-muted">Active Backlogs</span><div class="mono fw-700">${s.academic.active_backlogs ?? "—"}</div></div>
          <div><span class="text-xs text-muted">Total Backlogs</span><div class="mono fw-700">${s.academic.total_backlogs ?? "—"}</div></div>
        </div>`
      : `<p class="text-sm text-muted">Not shared by student.</p>`;

    const readinessHtml = s.readiness
      ? `<div class="flex items-center gap-3 flex-wrap">
          <span class="mono fw-700" style="font-size:1.5rem;color:var(--color-brand);">${s.readiness.display_score ?? s.readiness.overall_score ?? "—"}</span>
          <span>${escapeHtml(s.readiness.band || "")}</span>
          ${s.readiness.is_complete ? badge("Complete", "success") : badge("Provisional", "warning")}
        </div>`
      : `<p class="text-sm text-muted">${priv.READINESS ? "No readiness evidence yet." : "Not shared by student."}</p>`;

    const roadmapHtml = s.roadmap
      ? `<div class="text-sm">${s.roadmap.completed_tasks}/${s.roadmap.total_tasks} tasks completed (${Math.round(s.roadmap.progress_percentage)}%)</div>`
      : `<p class="text-sm text-muted">${priv.ROADMAP ? "No active roadmap." : "Not shared by student."}</p>`;

    const assessHtml = s.assessment_summary
      ? `<div class="text-sm">High gaps: <strong>${s.assessment_summary.high_gaps}</strong> · Moderate gaps: <strong>${s.assessment_summary.moderate_gaps}</strong></div>`
      : `<p class="text-sm text-muted">${priv.ASSESSMENT ? "No assessment gap run yet." : "Not shared by student."}</p>`;

    openModal({
      title: `${s.full_name} (${s.enrollment_number})`,
      cancelLabel: "Close",
      bodyHtml: `
        <p class="text-sm text-muted mb-3">${escapeHtml(s.department_code)} · ${escapeHtml(s.batch_name || "No batch")} · Target: ${escapeHtml(s.target_role_title || "Not selected")}</p>
        <div class="banner banner-info mb-4"><i data-lucide="eye"></i><span>Opening this detailed record is logged in the student's "Who Viewed My Data" history.</span></div>
        <h4 class="mb-2">Academic Marks</h4><div class="mb-4">${academicHtml}</div>
        <h4 class="mb-2">Readiness Score</h4><div class="mb-4">${readinessHtml}</div>
        <h4 class="mb-2">Assessments & Gaps</h4><div class="mb-4">${assessHtml}</div>
        <h4 class="mb-2">Learning Roadmap</h4><div>${roadmapHtml}</div>`,
    });
    renderIcons();
  } catch (err) {
    showError(root, err.message, loadStudents);
  }
}

function render() {
  root.innerHTML = `
    <div class="page-header">
      <div>
        <h1>Students Directory</h1>
        <p>Only student-shared categories are visible. Private fields show as "Not shared".</p>
      </div>
    </div>

    <div class="card mb-5">
      <form id="search-form" class="flex gap-2 flex-wrap">
        <input type="search" id="student-search" class="form-control" style="max-width:340px;" placeholder="Search name or enrollment number..." value="${escapeHtml(searchText)}" />
        <button type="submit" class="btn btn-primary btn-sm">Search</button>
        <button type="button" class="btn btn-secondary btn-sm" id="clear-search" ${searchText ? "" : "hidden"}>Clear</button>
      </form>
    </div>

    <div id="students-results">${studentsCard()}</div>`;

  bindSearch();
  bindRowActions();
  renderIcons();
}

function bindSearch() {
  const input = root.querySelector("#student-search");
  const clearBtn = root.querySelector("#clear-search");
  const results = root.querySelector("#students-results");
  const live = createLiveSearch({
    elements: [input],
    getParams: () => ({ q: input.value.trim() }),
    fetchResults: (params, signal) => apiRequest(`/tpo/students/${params.q ? `?q=${encodeURIComponent(params.q)}` : ""}`, { signal }),
    render: (res) => {
      searchText = input.value.trim();
      students = res.data.results || [];
      clearBtn.hidden = !searchText;
      results.innerHTML = studentsCard();
      bindRowActions();
      renderIcons();
    },
    setBusy: (busy) => setResultsBusy(results, busy),
    onError: (err) => showToast(err.message || "Search failed.", "error"),
  });
  live.setBaseline();
  root.querySelector("#search-form").addEventListener("submit", (e) => {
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

function bindRowActions() {
  root.querySelectorAll("[data-view-student]").forEach((btn) => {
    btn.addEventListener("click", () => openStudentDetail(btn.dataset.viewStudent));
  });
}

function studentsCard() {
  return `
    <div class="card">
      ${students.length ? `
        <div class="table-wrap">
          <table class="table">
            <thead><tr><th>Student</th><th>Dept / Batch</th><th>Target Role</th><th>CGPA</th><th>Readiness</th><th>Roadmap</th><th>Action</th></tr></thead>
            <tbody>
              ${students.map((s) => `
                <tr>
                  <td>
                    <div class="fw-600">${escapeHtml(s.full_name)} ${demoBadge(s.is_demo)}</div>
                    <div class="text-xs text-muted mono">${escapeHtml(s.enrollment_number)}</div>
                  </td>
                  <td>${escapeHtml(s.department_code)} · ${escapeHtml(s.batch_name || "—")}</td>
                  <td class="text-sm">${escapeHtml(s.target_role_title || "Not selected")}</td>
                  <td class="mono">${s.academic ? (s.academic.cgpa ?? "—") : badge("Not shared", "neutral")}</td>
                  <td class="mono">${s.readiness?.overall_score !== null && s.readiness?.overall_score !== undefined ? `${s.readiness.display_score ?? s.readiness.overall_score}` : (s.privacy?.READINESS ? "—" : badge("Not shared", "neutral"))}</td>
                  <td class="mono">${s.roadmap ? `${Math.round(s.roadmap.progress_percentage)}%` : (s.privacy?.ROADMAP ? "—" : badge("Not shared", "neutral"))}</td>
                  <td><button type="button" class="btn btn-secondary btn-sm" data-view-student="${escapeHtml(s.id)}">View Record</button></td>
                </tr>`).join("")}
            </tbody>
          </table>
        </div>` : `<div class="state-box"><p class="text-sm text-muted">No matching students found.</p></div>`}
    </div>`;
}

initProtectedPage({ roles: ["TPO"], title: "Students Directory", onReady: loadStudents });
