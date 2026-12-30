import { apiRequest } from "/js/api.js";
import { initProtectedPage } from "/js/app.js";
import {
  badge,
  escapeHtml,
  formatDateIST,
  openModal,
  renderIcons,
  showError,
  showLoading,
  statusBadge,
} from "/js/components.js";
import { showToast } from "/js/notifications.js";

const root = document.getElementById("page-root");

async function loadTraining() {
  showLoading(root, "Loading training recommendations...");
  try {
    const res = await apiRequest("/tpo/training-recommendations/");
    render(res.data.recommendations || [], res.data.activities || []);
  } catch (err) {
    showError(root, err.message, loadTraining);
  }
}

function openEditModal(rec) {
  openModal({
    title: "Edit & Save Recommendation",
    confirmLabel: "Save Changes",
    bodyHtml: `
      <div class="form-group mb-3">
        <label class="form-label">Topic</label>
        <input class="form-control" id="tr-topic" value="${escapeHtml(rec.topic)}" />
      </div>
      <div class="form-group">
        <label class="form-label">Suggested Activity Plan</label>
        <textarea class="form-control" id="tr-act" rows="3">${escapeHtml(rec.suggested_activity || "")}</textarea>
      </div>`,
    onConfirm: async (modal) => {
      try {
        await apiRequest(`/tpo/training-recommendations/${rec.id}/decision/`, {
          method: "POST",
          body: {
            action: "edit",
            topic: modal.querySelector("#tr-topic").value.trim(),
            suggested_activity: modal.querySelector("#tr-act").value.trim(),
          },
        });
        showToast("Recommendation updated.", "success");
        await loadTraining();
        return true;
      } catch (err) {
        showToast(err.message || "Update failed.", "error");
        return false;
      }
    },
  });
}

function render(recs, activities) {
  root.innerHTML = `
    <div class="page-header">
      <div>
        <h1>Training Recommendations & Plans</h1>
        <p>Approve, reject, or refine rule-based and faculty-submitted training proposals. Approved items automatically schedule a training activity.</p>
      </div>
    </div>

    <div class="card mb-5">
      <div class="card-header"><div class="card-title">Recommendations Queue (${recs.length})</div></div>
      ${recs.length ? `
        <div class="flex-col gap-3">
          ${recs.map((r) => `
            <div style="border:1px solid var(--color-border);border-radius:var(--radius-md);padding:14px;">
              <div class="flex items-start justify-between flex-wrap gap-3">
                <div style="flex:1;min-width:240px;">
                  <div class="flex items-center gap-2 flex-wrap">
                    <strong>${escapeHtml(r.topic)}</strong>
                    ${statusBadge(r.status)}
                    ${statusBadge(r.priority)}
                    ${badge(r.source, r.source === "FACULTY" ? "info" : "neutral")}
                  </div>
                  <p class="text-sm mt-1">${escapeHtml(r.reason)}</p>
                  ${r.suggested_activity ? `<p class="text-xs text-muted mt-1"><strong>Plan:</strong> ${escapeHtml(r.suggested_activity)}</p>` : ""}
                  <div class="text-xs text-muted mt-1">By ${escapeHtml(r.suggested_by)} · ${r.gap_percentage !== null ? `Gap: ${r.gap_percentage}% (${r.affected_students}/${r.assessed_students})` : `Format: ${escapeHtml(r.proposed_format || "Workshop")}`}</div>
                </div>
                <div class="flex gap-2 flex-wrap">
                  <button type="button" class="btn btn-secondary btn-sm" data-edit-rec="${r.id}">Edit</button>
                  ${r.status !== "APPROVED" ? `<button type="button" class="btn btn-primary btn-sm" data-dec-rec="${r.id}" data-act="approve">Approve</button>` : ""}
                  ${r.status === "SUGGESTED" ? `<button type="button" class="btn btn-danger btn-sm" data-dec-rec="${r.id}" data-act="reject">Reject</button>` : ""}
                </div>
              </div>
            </div>`).join("")}
        </div>` : `<p class="text-sm text-muted">No training recommendations yet.</p>`}
    </div>

    <div class="card">
      <div class="card-header"><div class="card-title">Scheduled Training Activities (${activities.length})</div></div>
      ${activities.length ? `
        <div class="table-wrap">
          <table class="table">
            <thead><tr><th>Title</th><th>Batch</th><th>Scheduled On</th><th>Status</th><th>Baseline Gap</th><th>Follow-up Gap</th></tr></thead>
            <tbody>
              ${activities.map((a) => `
                <tr>
                  <td class="fw-600">${escapeHtml(a.title)}</td>
                  <td>${escapeHtml(a.batch_name)}</td>
                  <td class="text-xs text-muted">${a.scheduled_on ? formatDateIST(a.scheduled_on) : "TBD"}</td>
                  <td>${statusBadge(a.status)}</td>
                  <td class="mono">${a.baseline_gap_percentage !== null ? `${a.baseline_gap_percentage}%` : "—"}</td>
                  <td class="mono">${a.followup_gap_percentage !== null ? `${a.followup_gap_percentage}%` : "—"}</td>
                </tr>`).join("")}
            </tbody>
          </table>
        </div>` : `<p class="text-sm text-muted">Approve a recommendation above to schedule a training session.</p>`}
    </div>`;

  root.querySelectorAll("[data-edit-rec]").forEach((btn) => {
    const rec = recs.find((x) => String(x.id) === btn.dataset.editRec);
    btn.addEventListener("click", () => rec && openEditModal(rec));
  });
  root.querySelectorAll("[data-dec-rec]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      try {
        const res = await apiRequest(`/tpo/training-recommendations/${btn.dataset.decRec}/decision/`, {
          method: "POST",
          body: { action: btn.dataset.act },
        });
        showToast(res.message || "Decision saved.", "success");
        await loadTraining();
      } catch (err) {
        showToast(err.message || "Decision failed.", "error");
      }
    });
  });
  renderIcons();
}

initProtectedPage({ roles: ["TPO"], title: "Training Plans", onReady: loadTraining });
