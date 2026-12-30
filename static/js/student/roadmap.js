import { apiRequest } from "/js/api.js";
import { initProtectedPage } from "/js/app.js";
import { badge, escapeHtml, showEmpty, showError, showLoading, statusBadge } from "/js/components.js";
import { showToast } from "/js/notifications.js";

const root = document.getElementById("page-root");

async function loadRoadmap() {
  showLoading(root, "Loading your roadmap...");
  try {
    const res = await apiRequest("/roadmaps/");
    const active = (res.data.results || []).find((r) => r.status === "ACTIVE") || null;
    if (!active) {
      root.innerHTML = `
        <div class="page-header"><div><h1>Learning Roadmap</h1><p>Dependency-ordered preparation plan built from your skill gaps.</p></div></div>
        <div class="card"><div class="state-box"><h3>No active roadmap yet</h3><p>Generate a roadmap tailored to your target role and skill gaps.</p><button class="btn btn-primary mt-2" id="gen-btn">Generate roadmap</button></div></div>`;
      root.querySelector("#gen-btn").addEventListener("click", () => generate(false));
      return;
    }
    render(active);
  } catch (err) {
    showError(root, err.message, loadRoadmap);
  }
}

async function generate(regenerate) {
  showLoading(root, regenerate ? "Regenerating roadmap (preserving completed tasks)..." : "Generating your roadmap...");
  try {
    const res = await apiRequest(regenerate ? "/roadmaps/regenerate/" : "/roadmaps/generate/", { method: "POST" });
    showToast(res.message || "Roadmap updated.", "success");
    render(res.data.roadmap);
  } catch (err) {
    showError(root, err.message, loadRoadmap);
  }
}

function render(rm) {
  const phases = rm.phases || [];
  root.innerHTML = `
    <div class="page-header">
      <div>
        <h1>Learning Roadmap · v${rm.version}</h1>
        <p>${escapeHtml(rm.job_role_title)} · Est. ${rm.total_hours} hrs (~${rm.estimated_weeks} week(s) at ${rm.hours_per_week} hrs/week)</p>
      </div>
      <button type="button" class="btn btn-secondary btn-sm" id="regen-btn">Regenerate roadmap</button>
    </div>

    <div class="card">
      <div class="flex items-center justify-between mb-2">
        <span class="fw-600">Overall Progress</span>
        <span class="mono fw-700" id="rm-prog-label">${rm.completed_tasks} / ${rm.total_tasks} tasks (${Math.round(rm.progress_percentage)}%)</span>
      </div>
      <div class="progress-track"><div class="progress-fill success" id="rm-prog-bar" style="width:${rm.progress_percentage}%"></div></div>
    </div>

    <div class="flex-col gap-4">
      ${phases.length ? phases.map((ph) => `
        <section class="phase-card">
          <div class="phase-header">
            <div>
              <strong>Phase ${ph.sequence_number}: ${escapeHtml(ph.title)}</strong>
              <span class="text-xs text-muted" style="margin-left:8px;">${ph.estimated_hours} hrs</span>
            </div>
            ${badge(`${ph.tasks.filter((t) => t.status === "COMPLETED").length}/${ph.tasks.length} done`, "info")}
          </div>
          <div>
            ${ph.tasks.map((t) => `
              <div class="task-row">
                <div style="flex:1;min-width:240px;">
                  <div class="flex items-center gap-2 flex-wrap">
                    <span class="fw-600">${escapeHtml(t.title)}</span>
                    ${statusBadge(t.priority)}
                    ${t.carried_from_id ? badge("Carried over", "success") : ""}
                  </div>
                  <p class="text-sm mt-1">${escapeHtml(t.description)}</p>
                  <div class="text-xs text-muted mt-1">Est. ${t.estimated_hours} hrs · Objective: ${escapeHtml(t.learning_objectives)}</div>
                  ${t.resource_url ? `<a class="text-xs fw-600 mt-1" style="display:inline-block;" href="${escapeHtml(t.resource_url)}" target="_blank" rel="noopener noreferrer">Open learning resource →</a>` : ""}
                </div>
                <select class="form-control" style="width:170px;" data-task-id="${t.id}">
                  ${["NOT_STARTED", "IN_PROGRESS", "COMPLETED", "NEEDS_IMPROVEMENT", "SKIPPED"].map((st) => `<option value="${st}" ${t.status === st ? "selected" : ""}>${st.replace(/_/g, " ")}</option>`).join("")}
                </select>
              </div>`).join("")}
          </div>
        </section>`).join("") : `<div class="card"><div class="state-box"><h4>No phases to show</h4><p>You currently meet all requirements for this role or no skill gaps are pending.</p></div></div>`}
    </div>`;

  root.querySelector("#regen-btn").addEventListener("click", () => generate(true));
  root.querySelectorAll("[data-task-id]").forEach((sel) => {
    sel.addEventListener("change", async () => {
      try {
        const res = await apiRequest(`/roadmaps/tasks/${sel.dataset.taskId}/`, { method: "PATCH", body: { status: sel.value } });
        root.querySelector("#rm-prog-label").textContent = `${res.data.completed_tasks} / ${res.data.total_tasks} tasks (${Math.round(res.data.roadmap_progress)}%)`;
        root.querySelector("#rm-prog-bar").style.width = `${res.data.roadmap_progress}%`;
        showToast("Task status saved.", "success");
      } catch (err) {
        showToast(err.message || "Could not update task.", "error");
      }
    });
  });
}

initProtectedPage({ roles: ["STUDENT"], title: "Learning Roadmap", onReady: loadRoadmap });
