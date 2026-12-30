import { apiRequest } from "/js/api.js";
import { initProtectedPage } from "/js/app.js";
import {
  aiDisclaimerBanner,
  badge,
  escapeHtml,
  formatDateIST,
  openAiFlagModal,
  renderIcons,
  showEmpty,
  showError,
  showLoading,
  statusBadge,
} from "/js/components.js";
import { showToast } from "/js/notifications.js";

const root = document.getElementById("page-root");
let projects = [];
let selectedId = null;

async function loadProjects(keepSelectedId = null) {
  showLoading(root, "Loading your GitHub projects...");
  try {
    const res = await apiRequest("/projects/");
    projects = res.data.results || [];
    if (keepSelectedId) selectedId = keepSelectedId;
    else if (!selectedId && projects.length) selectedId = projects[0].id;
    render();
  } catch (err) {
    showError(root, err.message, () => loadProjects(keepSelectedId));
  }
}

function renderSelectedProject(p) {
  const ev = p.evaluation;
  const questions = p.questions || [];
  const allAnswered = questions.length > 0 && questions.every((q) => q.answer && q.answer.student_answer);

  return `
    <div class="card">
      <div class="flex items-start justify-between flex-wrap gap-3 mb-4">
        <div>
          <div class="flex items-center gap-2 flex-wrap">
            <h2>${escapeHtml(p.project_name)}</h2>
            ${statusBadge(p.status)}
          </div>
          <p class="text-sm text-muted mt-1">${escapeHtml(p.normalized_repo)} · ${escapeHtml(p.category)} · ${escapeHtml(p.technology_stack || "Stack not specified")}</p>
          <a class="text-xs fw-600 mt-1" style="display:inline-block;" href="${escapeHtml(p.repository_url)}" target="_blank" rel="noopener noreferrer">View on GitHub →</a>
        </div>
        <div class="flex gap-2 flex-wrap">
          <button type="button" class="btn btn-secondary btn-sm" id="proj-analyze-btn"><i data-lucide="search-code"></i> ${questions.length ? "Re-fetch & Regenerate" : "Analyze & Fetch Repo"}</button>
          ${ev ? `<button type="button" class="btn btn-ghost btn-sm" id="proj-flag-btn"><i data-lucide="flag"></i> Flag feedback</button>` : ""}
        </div>
      </div>

      ${p.description ? `<p class="text-sm mb-3">${escapeHtml(p.description)}</p>` : ""}
      ${p.student_contribution ? `<div class="card-flat mb-3" style="padding:10px 14px;"><span class="text-xs fw-700 text-muted">DECLARED CONTRIBUTION:</span> <span class="text-sm">${escapeHtml(p.student_contribution)}</span></div>` : ""}

      ${ev ? `
        <div class="mt-3">${aiDisclaimerBanner(ev.ai_source || "ai")}</div>
        <div class="banner banner-warning mt-3">
          <i data-lucide="info"></i>
          <span><strong>Limitations:</strong> ${escapeHtml(ev.limitations)}</span>
        </div>

        ${ev.summary ? `<div class="mt-4"><h4>Project Summary</h4><p class="text-sm mt-1">${escapeHtml(ev.summary)}</p></div>` : ""}
        ${ev.architecture_notes ? `<div class="mt-3"><h4>Architecture Notes</h4><p class="text-sm mt-1">${escapeHtml(ev.architecture_notes)}</p></div>` : ""}
        ${ev.detected_technologies?.length ? `<div class="flex flex-wrap gap-2 mt-3">${ev.detected_technologies.map((t) => badge(t, "info")).join("")}</div>` : ""}

        ${ev.overall_score !== null ? `
          <div class="mt-6">
            <div class="flex items-center justify-between mb-3">
              <h3>Weighted Rubric Evaluation</h3>
              <span class="mono fw-700" style="font-size:1.5rem;color:var(--primary);">${ev.overall_score} / 100</span>
            </div>
            <div class="table-wrap">
              <table>
                <thead><tr><th>Criterion</th><th>Weight</th><th>Score (0-100)</th></tr></thead>
                <tbody>
                  <tr><td>Documentation</td><td class="mono">15%</td><td class="mono fw-700">${ev.documentation_score ?? "—"}</td></tr>
                  <tr><td>Architecture</td><td class="mono">20%</td><td class="mono fw-700">${ev.architecture_score ?? "—"}</td></tr>
                  <tr><td>Code Organisation</td><td class="mono">20%</td><td class="mono fw-700">${ev.code_quality_score ?? "—"}</td></tr>
                  <tr><td>Technology Use</td><td class="mono">15%</td><td class="mono fw-700">${ev.technology_score ?? "—"}</td></tr>
                  <tr><td>Understanding (Cross-Questions)</td><td class="mono">30%</td><td class="mono fw-700">${ev.understanding_score ?? "—"}</td></tr>
                </tbody>
              </table>
            </div>
            ${ev.feedback ? `<p class="text-sm mt-3">${escapeHtml(ev.feedback)}</p>` : ""}
            <div class="grid grid-2 mt-4">
              <div class="card-flat" style="padding:12px;">
                <h4 class="mb-2">Strengths</h4>
                ${ev.strengths?.length ? `<ul class="text-sm" style="padding-left:18px;">${ev.strengths.map((s) => `<li>${escapeHtml(s)}</li>`).join("")}</ul>` : `<p class="text-xs text-muted">None listed.</p>`}
              </div>
              <div class="card-flat" style="padding:12px;">
                <h4 class="mb-2">Areas to Improve</h4>
                ${ev.weaknesses?.length ? `<ul class="text-sm" style="padding-left:18px;">${ev.weaknesses.map((w) => `<li>${escapeHtml(w)}</li>`).join("")}</ul>` : `<p class="text-xs text-muted">None listed.</p>`}
              </div>
            </div>
          </div>` : ""}` : ""}

      ${questions.length ? `
        <div class="mt-6">
          <div class="flex items-center justify-between flex-wrap gap-2 mb-3">
            <div>
              <h3>Grounded Cross-Questions (${questions.length})</h3>
              <p class="text-xs text-muted">Every question references a real file fetched from your repository.</p>
            </div>
            <button type="button" class="btn btn-primary btn-sm" id="proj-eval-btn" ${allAnswered ? "" : ""}>
              <i data-lucide="check-circle"></i> Evaluate All Answers
            </button>
          </div>
          <div class="flex-col gap-3">
            ${questions.map((q, idx) => `
              <div class="card-flat" style="padding:14px;">
                <div class="flex items-center justify-between flex-wrap gap-2 mb-2">
                  <div class="flex items-center gap-2 flex-wrap">
                    <span class="badge badge-info">Q${idx + 1} · ${escapeHtml(q.category)}</span>
                    ${badge(q.difficulty, "neutral")}
                    <span class="mono text-xs text-muted">${escapeHtml(q.source_file)}</span>
                  </div>
                  ${q.answer?.score !== null && q.answer?.score !== undefined ? `<span class="mono fw-700 text-sm">${q.answer.score} / 100</span>` : ""}
                </div>
                <p class="fw-600 text-sm mb-2">${escapeHtml(q.text)}</p>
                <div class="flex-col gap-2">
                  <textarea class="form-control" rows="2" data-q-answer="${q.id}" placeholder="Explain your implementation in your own words...">${escapeHtml(q.answer?.student_answer || "")}</textarea>
                  <div class="flex items-center justify-between gap-2">
                    <span class="text-xs text-muted">${q.answer?.feedback ? escapeHtml(q.answer.feedback) : (q.answer?.student_answer ? "Answer saved." : "Not answered yet.")}</span>
                    <button type="button" class="btn btn-secondary btn-sm" data-save-q="${q.id}">Save answer</button>
                  </div>
                </div>
              </div>`).join("")}
          </div>
        </div>` : `<div class="card-flat mt-4 text-center" style="padding:20px;"><p class="text-sm text-muted">Click <strong>Analyze & Fetch Repo</strong> to read your README and selected source files via the GitHub API and generate grounded cross-questions.</p></div>`}
    </div>`;
}

function render() {
  const selected = projects.find((p) => p.id === selectedId) || null;
  root.innerHTML = `
    <div class="page-header">
      <div>
        <h1>GitHub Project Evaluation</h1>
        <p>Submit a public GitHub repository. Code is fetched read-only via the GitHub REST API and is never cloned or executed.</p>
      </div>
    </div>

    <div class="card mb-6">
      <h3 class="mb-3">Submit a Public Repository</h3>
      <form id="submit-project-form" class="grid grid-2">
        <div class="form-group">
          <label class="form-label" for="p-name">Project Name *</label>
          <input class="form-control" id="p-name" name="project_name" required placeholder="e.g. Campus Placement Tracker" />
        </div>
        <div class="form-group">
          <label class="form-label" for="p-url">Public GitHub Repository URL *</label>
          <input class="form-control" id="p-url" name="repository_url" required placeholder="https://github.com/owner/repo" />
        </div>
        <div class="form-group">
          <label class="form-label" for="p-stack">Technology Stack</label>
          <input class="form-control" id="p-stack" name="technology_stack" placeholder="e.g. Python, Django, SQLite, HTML/CSS/JS" />
        </div>
        <div class="form-group">
          <label class="form-label" for="p-cat">Category</label>
          <select class="form-control" id="p-cat" name="category">
            <option>Web App</option>
            <option>Backend API</option>
            <option>Data Science / ML</option>
            <option>Mobile App</option>
            <option>Systems / CLI</option>
          </select>
        </div>
        <div class="form-group" style="grid-column:1 / -1;">
          <label class="form-label" for="p-contrib">My Contribution (important for team repositories)</label>
          <input class="form-control" id="p-contrib" name="student_contribution" placeholder="e.g. Built auth module, REST APIs, and database models" />
        </div>
        <div class="form-group" style="grid-column:1 / -1;">
          <label class="form-label" for="p-desc">Brief Description</label>
          <textarea class="form-control" id="p-desc" name="description" rows="2" placeholder="What problem does this project solve?"></textarea>
        </div>
        <div style="grid-column:1 / -1;" class="flex justify-end">
          <button type="submit" class="btn btn-primary btn-sm"><i data-lucide="plus"></i> Submit Project</button>
        </div>
      </form>
    </div>

    <div class="grid" style="grid-template-columns:minmax(240px, 320px) 1fr;gap:var(--space-5);">
      <div class="card">
        <h3 class="mb-3">My Submissions (${projects.length})</h3>
        <div id="proj-list" class="flex-col gap-2">
          ${projects.length ? projects.map((p) => `
            <button type="button" class="card-flat text-left" data-select-proj="${escapeHtml(p.id)}" style="padding:12px;cursor:pointer;border-color:${p.id === selectedId ? "var(--primary)" : "var(--border)"};background:${p.id === selectedId ? "var(--primary-50)" : "var(--surface)"};">
              <div class="fw-600 text-sm">${escapeHtml(p.project_name)}</div>
              <div class="text-xs text-muted">${escapeHtml(p.normalized_repo)}</div>
              <div class="flex items-center justify-between mt-2">
                ${statusBadge(p.status)}
                ${p.evaluation?.overall_score !== null && p.evaluation?.overall_score !== undefined ? `<span class="mono text-xs fw-700">${p.evaluation.overall_score}/100</span>` : `<span class="text-xs text-muted">${formatDateIST(p.created_at)}</span>`}
              </div>
            </button>`).join("") : `<p class="text-sm text-muted">No repositories submitted yet.</p>`}
        </div>
      </div>
      <div id="proj-detail-slot">${selected ? renderSelectedProject(selected) : `<div class="card" id="proj-empty"></div>`}</div>
    </div>`;

  if (!selected) {
    showEmpty(root.querySelector("#proj-empty"), "No project selected", "Submit a public GitHub URL above to begin evaluation.");
  }

  root.querySelector("#submit-project-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    const body = Object.fromEntries(fd.entries());
    try {
      const res = await apiRequest("/projects/submit/", { method: "POST", body });
      showToast(res.message || "Project submitted.", "success");
      await loadProjects(res.data.project.id);
    } catch (err) {
      showToast(err.message || "Could not submit project.", "error");
    }
  });

  root.querySelectorAll("[data-select-proj]").forEach((btn) => {
    btn.addEventListener("click", () => {
      selectedId = btn.dataset.selectProj;
      render();
    });
  });

  if (selected) {
    root.querySelector("#proj-analyze-btn")?.addEventListener("click", async () => {
      const slot = root.querySelector("#proj-detail-slot");
      showLoading(slot, "Fetching repository from GitHub API and generating grounded cross-questions...");
      try {
        const res = await apiRequest(`/projects/${encodeURIComponent(selected.id)}/analyze/`, { method: "POST" });
        showToast(res.message || "Repository analyzed.", "success");
        await loadProjects(selected.id);
      } catch (err) {
        showError(slot, err.message, () => render());
      }
    });

    root.querySelectorAll("[data-save-q]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const qid = btn.dataset.saveQ;
        const ta = root.querySelector(`[data-q-answer="${qid}"]`);
        const val = ta?.value.trim() || "";
        if (!val) {
          showToast("Enter your answer first.", "warning");
          return;
        }
        try {
          await apiRequest(`/projects/questions/${encodeURIComponent(qid)}/answer/`, { method: "POST", body: { student_answer: val } });
          showToast("Answer saved.", "success");
          await loadProjects(selected.id);
        } catch (err) {
          showToast(err.message || "Could not save answer.", "error");
        }
      });
    });

    root.querySelector("#proj-eval-btn")?.addEventListener("click", async () => {
      // Save any dirty textareas first
      const textareas = [...root.querySelectorAll("[data-q-answer]")];
      for (const ta of textareas) {
        const val = ta.value.trim();
        if (val) {
          await apiRequest(`/projects/questions/${encodeURIComponent(ta.dataset.qAnswer)}/answer/`, { method: "POST", body: { student_answer: val } }).catch(() => {});
        }
      }
      const slot = root.querySelector("#proj-detail-slot");
      showLoading(slot, "Evaluating your project and cross-question answers... up to 30 seconds.");
      try {
        const res = await apiRequest(`/projects/${encodeURIComponent(selected.id)}/evaluate/`, { method: "POST" });
        showToast(res.message || "Evaluation complete.", "success");
        await loadProjects(selected.id);
      } catch (err) {
        showError(slot, err.message, () => render());
      }
    });

    root.querySelector("#proj-flag-btn")?.addEventListener("click", () => openAiFlagModal("project_evaluate", selected.id));
  }

  renderIcons();
}

initProtectedPage({ roles: ["STUDENT"], title: "GitHub Projects", onReady: () => loadProjects() });
