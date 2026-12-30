import { apiRequest } from "/js/api.js";
import { initProtectedPage } from "/js/app.js";
import { renderBarChart, renderDoughnutChart } from "/js/charts.js";
import { badge, demoBadge, escapeHtml, renderIcons, showError, showLoading, statusBadge } from "/js/components.js";

const root = document.getElementById("page-root");

async function loadDashboard() {
  showLoading(root, "Loading your placement cockpit...");
  try {
    const res = await apiRequest("/students/dashboard/");
    const d = res.data;
    const r = d.readiness;
    const prof = d.profile;
    const rm = d.roadmap;
    const nba = d.next_best_action;
    const ds = d.drives_summary || { eligible: 0, not_eligible: 0, applied: 0 };

    const readinessText = r && r.display_score !== null ? `${r.display_score} / 100` : "Not enough evidence";
    const readinessMeta = r
      ? (r.is_provisional ? `Provisional · ${r.available_categories_count}/4 categories` : r.band)
      : "Take your first assessment";

    root.innerHTML = `
      <div class="page-header">
        <div>
          <h1>Welcome back, ${escapeHtml(prof.first_name)} ${demoBadge(prof.is_demo)}</h1>
          <p>Target role: <strong>${escapeHtml(prof.target_role_title || "Not selected yet")}</strong> · ${escapeHtml(prof.department_code)} ${escapeHtml(prof.batch_name || "")}</p>
        </div>
        <div class="flex gap-2 flex-wrap">
          <a class="btn btn-secondary btn-sm" href="/student/profile">Edit profile</a>
          <a class="btn btn-primary btn-sm" href="/student/assessments">Take practice test</a>
        </div>
      </div>

      ${(() => {
        const gs = d.getting_started || [];
        const done = gs.filter((x) => x.done).length;
        const next = gs.find((x) => x.is_next);
        if (!gs.length || !next) return "";
        return `<a href="/student/profile" class="card mb-4" style="display:flex;align-items:center;gap:14px;text-decoration:none;color:inherit;">
          <div style="flex:1;">
            <div style="font-weight:700;">Finish your setup: ${done}/${gs.length} steps done</div>
            <div class="text-sm text-muted">Next: ${escapeHtml(next.title)}</div>
            <div class="progress-track" style="margin-top:8px;"><div class="progress-fill" style="width:${Math.round((done / gs.length) * 100)}%"></div></div>
          </div>
          <span class="btn btn-primary btn-sm">Open checklist</span>
        </a>`;
      })()}

      <section class="card mb-4">
        <div class="card-body">
          <h3 style="margin-bottom:6px;">My Faculty (${escapeHtml(prof.batch_name || "no batch yet")})</h3>
          ${(d.my_faculty && d.my_faculty.length)
            ? d.my_faculty.map((f) => `<div>${escapeHtml(f.name)} · ${escapeHtml(f.designation)} · <a href="mailto:${escapeHtml(f.email)}">${escapeHtml(f.email)}</a></div>`).join("")
            : `<p class="text-muted">No faculty assigned to your batch yet. The Admin assigns faculty to batches.</p>`}
        </div>
      </section>

      <section class="next-action-card">
        <div>
          <span class="badge" style="background:rgba(255,255,255,0.16);color:#fff;margin-bottom:6px;">Next Best Action</span>
          <h3>${escapeHtml(nba.label)}</h3>
          <p>${escapeHtml(nba.reason)}</p>
        </div>
        <a class="btn btn-accent" href="${escapeHtml(nba.href)}">Go now <i data-lucide="arrow-right"></i></a>
      </section>

      <section class="grid-4">
        <div class="kpi-card">
          <div class="kpi-label">Readiness Score</div>
          <div class="kpi-value">${escapeHtml(readinessText)}</div>
          <div class="kpi-meta">${escapeHtml(readinessMeta)}</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Profile Completion</div>
          <div class="kpi-value">${escapeHtml(prof.profile_completion)}%</div>
          <div class="progress-track mt-1"><div class="progress-fill success" style="width:${Number(prof.profile_completion || 0)}%"></div></div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Roadmap Progress</div>
          <div class="kpi-value">${rm ? `${Math.round(rm.progress_percentage)}%` : "0%"}</div>
          <div class="kpi-meta">${rm ? `${rm.completed_tasks} of ${rm.total_tasks} tasks done` : "Generate your roadmap"}</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Eligible Drives</div>
          <div class="kpi-value">${escapeHtml(ds.eligible)}</div>
          <div class="kpi-meta">${escapeHtml(ds.applied)} applied · ${escapeHtml(ds.not_eligible)} not eligible</div>
        </div>
      </section>

      <section class="grid-main-aside">
        <div class="card">
          <div class="card-header">
            <div>
              <div class="card-title">Top Skill Gaps</div>
              <div class="card-subtitle">Required vs effective skill level (1–5 scale)</div>
            </div>
            <a class="btn btn-ghost btn-sm" href="/student/skill-gap">View full report</a>
          </div>
          ${(d.top_gaps || []).length
            ? `<div class="chart-box"><canvas id="dash-gap-chart"></canvas></div>`
            : `<div class="state-box"><p>No skill gap run yet. Select a target role and complete a short quiz.</p><a class="btn btn-primary btn-sm" href="/student/career-goals">Choose role</a></div>`}
        </div>
        <div class="card">
          <div class="card-header">
            <div>
              <div class="card-title">Readiness Breakdown</div>
              <div class="card-subtitle">Weighted 30 / 20 / 25 / 25 evidence split</div>
            </div>
            <a class="btn btn-ghost btn-sm" href="/student/readiness">Details</a>
          </div>
          ${r && r.display_score !== null
            ? `<div class="chart-box compact"><canvas id="dash-readiness-chart"></canvas></div>`
            : `<div class="state-box"><p>No readiness evidence yet. Complete a quiz, project, or mock interview.</p></div>`}
          <div class="text-xs text-muted mt-3">This score shows preparation level. It does not guarantee placement.</div>
        </div>
      </section>

      <section class="grid-2">
        <div class="card">
          <div class="card-header">
            <div class="card-title">Recent Assessments</div>
            <a class="btn btn-ghost btn-sm" href="/student/assessments">All tests</a>
          </div>
          ${(d.recent_assessments || []).length
            ? `<div class="table-wrap"><table class="table"><thead><tr><th>Assessment</th><th>Score</th><th>Accuracy</th></tr></thead><tbody>
                ${d.recent_assessments.map((a) => `<tr><td><div class="fw-600">${escapeHtml(a.title)}</div><div class="text-xs text-muted">${escapeHtml(a.topic)}</div></td><td class="mono">${Math.round(a.score_percentage)}%</td><td>${badge(`${Math.round(a.accuracy_percentage)}%`, a.accuracy_percentage >= 80 ? "success" : a.accuracy_percentage >= 50 ? "warning" : "danger")}</td></tr>`).join("")}
               </tbody></table></div>`
            : `<p class="text-sm text-muted">No completed attempts yet.</p>`}
        </div>
        <div class="card">
          <div class="card-header">
            <div class="card-title">Latest Mock Interview</div>
            <a class="btn btn-ghost btn-sm" href="/student/mock-interviews">Practice</a>
          </div>
          ${d.latest_interview
            ? `<div class="flex items-center justify-between">
                <div>
                  <div class="fw-600">${escapeHtml(d.latest_interview.interview_type)} Mock Interview</div>
                  <div class="text-xs text-muted mt-1">Completed session counted in readiness average</div>
                </div>
                <div class="kpi-value">${d.latest_interview.overall_score !== null ? `${Math.round(d.latest_interview.overall_score)}` : "—"}</div>
               </div>`
            : `<p class="text-sm text-muted">No completed mock interviews yet. Try a 5-question session to build confidence.</p>`}
          <div class="mt-4 pt-4" style="border-top:1px solid var(--color-border);">
            <div class="flex items-center justify-between">
              <span class="text-sm text-secondary">Quick status:</span>
              <span class="flex gap-2">${statusBadge(prof.profile_completion >= 80 ? "ACTIVE" : "PENDING")} ${badge(`${ds.eligible} Eligible`, "success")}</span>
            </div>
          </div>
        </div>
      </section>`;

    renderIcons();

    if ((d.top_gaps || []).length) {
      renderBarChart("dash-gap-chart", {
        labels: d.top_gaps.map((g) => g.skill),
        datasets: [
          { label: "Required", data: d.top_gaps.map((g) => g.required_level), backgroundColor: "#cbd5e1", borderRadius: 5 },
          { label: "Effective", data: d.top_gaps.map((g) => g.effective_level ?? 0), backgroundColor: "#1e40af", borderRadius: 5 },
        ],
        maxVal: 5,
      });
    }
    if (r && r.display_score !== null) {
      renderDoughnutChart("dash-readiness-chart", {
        labels: ["Technical", "Aptitude", "Projects", "Interview"],
        values: [r.technical_score || 0, r.aptitude_score || 0, r.project_score || 0, r.interview_score || 0],
        colors: ["#1e40af", "#0ea5e9", "#d97706", "#047857"],
      });
    }
  } catch (err) {
    showError(root, err.message, loadDashboard);
  }
}

initProtectedPage({ roles: ["STUDENT"], title: "Student Dashboard", onReady: loadDashboard });
