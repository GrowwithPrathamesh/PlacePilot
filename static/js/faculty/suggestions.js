import { apiRequest } from "/js/api.js";
import { initProtectedPage } from "/js/app.js";
import { escapeHtml, formatDateIST, renderIcons, showError, showLoading, statusBadge } from "/js/components.js";
import { showToast } from "/js/notifications.js";

const root = document.getElementById("page-root");

async function loadSuggestions() {
  showLoading(root, "Loading training suggestions...");
  try {
    const res = await apiRequest("/faculty/training-suggestions/");
    render(res.data.results || [], res.data.skills || []);
  } catch (err) {
    showError(root, err.message, loadSuggestions);
  }
}

function render(rows, skills) {
  root.innerHTML = `
    <div class="page-header">
      <div>
        <h1>Training Suggestions</h1>
        <p>Submit topic and workshop recommendations directly to the TPO queue.</p>
      </div>
    </div>

    <div class="card mb-5">
      <div class="card-header"><div class="card-title">Submit New Suggestion</div></div>
      <form id="sug-form" class="form-grid">
        <div class="form-group">
          <label class="form-label" for="s-topic">Topic *</label>
          <input class="form-control" id="s-topic" name="topic" required placeholder="e.g. Dynamic Programming Revision Clinic" />
        </div>
        <div class="form-group">
          <label class="form-label" for="s-skill">Related Skill</label>
          <select class="form-control" id="s-skill" name="skill_id">
            <option value="">General / Cross-topic</option>
            ${skills.map((sk) => `<option value="${sk.id}">${escapeHtml(sk.name)}</option>`).join("")}
          </select>
        </div>
        <div class="form-group">
          <label class="form-label" for="s-format">Proposed Format</label>
          <select class="form-control" id="s-format" name="proposed_format">
            <option value="Workshop">Hands-on Workshop</option>
            <option value="Bootcamp">Multi-day Bootcamp</option>
            <option value="Practice Lab">Supervised Practice Lab</option>
            <option value="Guest Lecture">Industry Guest Lecture</option>
          </select>
        </div>
        <div class="form-group">
          <label class="form-label" for="s-prio">Priority</label>
          <select class="form-control" id="s-prio" name="priority">
            <option value="HIGH">High</option>
            <option value="MEDIUM" selected>Medium</option>
          </select>
        </div>
        <div class="form-group full">
          <label class="form-label" for="s-reason">Reason / Observed Struggle *</label>
          <textarea class="form-control" id="s-reason" name="reason" required placeholder="Describe why this training would help your assigned batch..."></textarea>
        </div>
        <div class="form-group full">
          <label class="form-label" for="s-act">Suggested Activity Outline (Optional)</label>
          <textarea class="form-control" id="s-act" name="suggested_activity" rows="2" placeholder="Session agenda or practice problem set..."></textarea>
        </div>
        <div class="form-group full flex justify-end">
          <button type="submit" class="btn btn-primary btn-sm">Send to TPO</button>
        </div>
      </form>
    </div>

    <div class="card">
      <div class="card-header"><div class="card-title">My Submitted Suggestions (${rows.length})</div></div>
      ${rows.length ? `
        <div class="table-wrap">
          <table class="table">
            <thead><tr><th>Topic</th><th>Skill</th><th>Format</th><th>Priority</th><th>Status</th><th>Submitted</th></tr></thead>
            <tbody>
              ${rows.map((r) => `
                <tr>
                  <td>
                    <div class="fw-600">${escapeHtml(r.topic)}</div>
                    <div class="text-xs text-muted">${escapeHtml(r.reason)}</div>
                  </td>
                  <td>${escapeHtml(r.skill_name || "General")}</td>
                  <td>${escapeHtml(r.proposed_format || "Workshop")}</td>
                  <td>${statusBadge(r.priority)}</td>
                  <td>${statusBadge(r.status)}</td>
                  <td class="text-xs text-muted">${formatDateIST(r.created_at)}</td>
                </tr>`).join("")}
            </tbody>
          </table>
        </div>` : `<p class="text-sm text-muted">No training suggestions submitted yet.</p>`}
    </div>`;

  root.querySelector("#sug-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    const body = Object.fromEntries(fd.entries());
    try {
      const res = await apiRequest("/faculty/training-suggestions/", { method: "POST", body });
      showToast(res.message || "Suggestion sent to TPO.", "success");
      await loadSuggestions();
    } catch (err) {
      showToast(err.message || "Submission failed.", "error");
    }
  });
  renderIcons();
}

initProtectedPage({ roles: ["FACULTY"], title: "Training Suggestions", onReady: loadSuggestions });
