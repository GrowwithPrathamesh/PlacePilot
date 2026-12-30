import { apiRequest } from "/js/api.js";
import { initProtectedPage } from "/js/app.js";
import { badge, escapeHtml, showError, showLoading, statusBadge } from "/js/components.js";
import { showToast } from "/js/notifications.js";

const root = document.getElementById("page-root");

async function loadSkills() {
  showLoading(root, "Loading skill catalog...");
  try {
    const res = await apiRequest("/skills/");
    const skills = res.data.results || [];
    root.innerHTML = `
      <div class="page-header">
        <div>
          <h1>Skill Self-Assessment</h1>
          <p>Rate your current confidence (1–5). Self-reported ratings are capped at <strong>Level 2 (Unverified)</strong> until confirmed by a quiz with 5+ questions.</p>
        </div>
        <a class="btn btn-primary btn-sm" href="/student/assessments">Verify via Quiz</a>
      </div>
      <div class="card">
        <div class="table-wrap">
          <table class="table">
            <thead><tr><th>Skill</th><th>Category</th><th>Self-Rating (1–5)</th><th>Assessed</th><th>Effective</th><th>Status</th></tr></thead>
            <tbody>
              ${skills.map((s) => {
                const ss = s.student_skill || {};
                return `<tr>
                  <td><div class="fw-600">${escapeHtml(s.name)}</div><div class="text-xs text-muted">${escapeHtml(s.description)}</div></td>
                  <td>${badge(s.category, "neutral")}</td>
                  <td>
                    <select class="form-control" style="width:120px;" data-skill-id="${s.id}">
                      <option value="">Not rated</option>
                      ${[1, 2, 3, 4, 5].map((lvl) => `<option value="${lvl}" ${ss.self_reported_level === lvl ? "selected" : ""}>Level ${lvl}</option>`).join("")}
                    </select>
                  </td>
                  <td class="mono">${ss.assessed_level ?? "—"}</td>
                  <td class="mono fw-700">${ss.effective_level ?? "—"}</td>
                  <td>${statusBadge(ss.evidence_status || "NOT_ASSESSED")}</td>
                </tr>`;
              }).join("")}
            </tbody>
          </table>
        </div>
        <div class="flex justify-end mt-4">
          <button type="button" class="btn btn-primary" id="save-ratings-btn">Save ratings &amp; refresh gaps</button>
        </div>
      </div>`;

    root.querySelector("#save-ratings-btn").addEventListener("click", async () => {
      const ratings = [];
      root.querySelectorAll("[data-skill-id]").forEach((sel) => {
        if (sel.value) ratings.push({ skill_id: Number(sel.dataset.skillId), level: Number(sel.value) });
      });
      if (!ratings.length) return showToast("Rate at least one skill first.", "warning");
      try {
        const resp = await apiRequest("/skills/self-rating/", { method: "POST", body: { ratings } });
        showToast(resp.message || "Ratings saved.", "success");
        await loadSkills();
      } catch (err) {
        showToast(err.message || "Could not save ratings.", "error");
      }
    });
  } catch (err) {
    showError(root, err.message, loadSkills);
  }
}

initProtectedPage({ roles: ["STUDENT"], title: "Skill Assessment", onReady: loadSkills });
