import { apiRequest } from "/js/api.js";
import { initProtectedPage } from "/js/app.js";
import {
  badge,
  demoBadge,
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
let drives = [];
let companies = [];
let roles = [];

async function loadDrives() {
  showLoading(root, "Loading placement drives...");
  try {
    const res = await apiRequest("/tpo/drives/");
    drives = res.data.results || [];
    companies = res.data.companies || [];
    roles = res.data.roles || [];
    render();
  } catch (err) {
    showError(root, err.message, loadDrives);
  }
}

function openCreateDriveModal() {
  const defaultDeadline = new Date(Date.now() + 14 * 86400000).toISOString().slice(0, 16);
  const defaultDrive = new Date(Date.now() + 30 * 86400000).toISOString().slice(0, 16);

  openModal({
    title: "Create Draft Placement Drive",
    confirmLabel: "Create Draft Drive",
    bodyHtml: `
      <form id="create-drive-form" class="flex-col gap-3">
        <div class="form-group">
          <label class="form-label">Company *</label>
          <input class="form-control" id="cd-company" placeholder="Select existing or enter new company name" list="cd-companies-list" required />
          <datalist id="cd-companies-list">${companies.map((c) => `<option value="${escapeHtml(c.name)}"></option>`).join("")}</datalist>
        </div>
        <div class="form-group">
          <label class="form-label">Job Role *</label>
          <select class="form-control" id="cd-role" required>
            ${roles.map((r) => `<option value="${r.id}">${escapeHtml(r.title)}</option>`).join("")}
          </select>
        </div>
        <div class="form-group">
          <label class="form-label">Drive Title</label>
          <input class="form-control" id="cd-title" placeholder="e.g. Acme Corp — Software Engineer 2027" />
        </div>
        <div class="form-grid">
          <div class="form-group">
            <label class="form-label">Application Deadline *</label>
            <input type="datetime-local" class="form-control" id="cd-deadline" value="${defaultDeadline}" required />
          </div>
          <div class="form-group">
            <label class="form-label">Drive Date *</label>
            <input type="datetime-local" class="form-control" id="cd-date" value="${defaultDrive}" required />
          </div>
        </div>
        <div class="form-group">
          <label class="form-label">Minimum CGPA</label>
          <input type="number" step="0.1" min="0" max="10" class="form-control" id="cd-cgpa" value="7.0" />
        </div>
        <div class="form-group">
          <label class="form-label">Max Active Backlogs</label>
          <input type="number" min="0" class="form-control" id="cd-backlogs" value="0" />
        </div>
        <div class="form-group">
          <label class="form-label">Eligible Branches (comma-separated)</label>
          <input class="form-control" id="cd-branches" value="CSE,IT,ECE" />
        </div>
        <div class="form-group">
          <label class="form-label">Description</label>
          <textarea class="form-control" id="cd-desc" rows="2" placeholder="Job details, package range, instructions..."></textarea>
        </div>
      </form>`,
    onConfirm: async (modal) => {
      const compName = modal.querySelector("#cd-company").value.trim();
      const matched = companies.find((c) => c.name.toLowerCase() === compName.toLowerCase());
      const branches = modal.querySelector("#cd-branches").value.split(",").map((b) => b.trim().toUpperCase()).filter(Boolean);
      const criteria = [
        { criterion_type: "CGPA", operator: "GTE", value: Number(modal.querySelector("#cd-cgpa").value || 0), is_mandatory: true, description: "Minimum CGPA" },
        { criterion_type: "ACTIVE_BACKLOGS", operator: "LTE", value: Number(modal.querySelector("#cd-backlogs").value || 0), is_mandatory: true, description: "Active backlogs cap" },
        { criterion_type: "BRANCH", operator: "IN", value: branches, is_mandatory: true, description: "Eligible branches" },
      ];
      try {
        await apiRequest("/tpo/drives/", {
          method: "POST",
          body: {
            company_id: matched?.id || null,
            company_name: compName,
            job_role_id: Number(modal.querySelector("#cd-role").value),
            title: modal.querySelector("#cd-title").value.trim(),
            description: modal.querySelector("#cd-desc").value.trim(),
            application_deadline: new Date(modal.querySelector("#cd-deadline").value).toISOString(),
            drive_date: new Date(modal.querySelector("#cd-date").value).toISOString(),
            criteria,
          },
        });
        showToast("Draft drive created.", "success");
        await loadDrives();
        return true;
      } catch (err) {
        showToast(err.message || "Could not create drive.", "error");
        return false;
      }
    },
  });
}

function openCriteriaModal(drive) {
  openModal({
    title: `Edit Eligibility Criteria (v${drive.criteria_version} → v${drive.criteria_version + 1})`,
    confirmLabel: "Save New Version",
    bodyHtml: `
      <p class="text-sm text-muted mb-3">Updating criteria increments <code>criteria_version</code> and logs an audit entry. Past student checks remain preserved.</p>
      <div class="form-group">
        <label class="form-label">Criteria JSON Array</label>
        <textarea class="form-control mono text-xs" id="ec-json" rows="10">${escapeHtml(JSON.stringify(drive.criteria.map(({ criterion_type, operator, value, is_mandatory, group_name, description }) => ({ criterion_type, operator, value, is_mandatory, group_name, description })), null, 2))}</textarea>
      </div>`,
    onConfirm: async (modal) => {
      try {
        const parsed = JSON.parse(modal.querySelector("#ec-json").value);
        await apiRequest(`/tpo/drives/${encodeURIComponent(drive.id)}/`, { method: "PATCH", body: { criteria: parsed } });
        showToast("Eligibility criteria updated.", "success");
        await loadDrives();
        return true;
      } catch (err) {
        showToast(err.message || "Invalid JSON or update failed.", "error");
        return false;
      }
    },
  });
}

function openStageResultsModal(drive) {
  openModal({
    title: `Bulk Stage Results — ${drive.title}`,
    confirmLabel: "Save Stage Results",
    bodyHtml: `
      <p class="text-sm text-muted mb-3">Paste a JSON array of updates: <code>[{"stage_id": ..., "student_id": "...", "status": "PASSED|FAILED|PENDING|WITHDRAWN"}]</code>.</p>
      <div class="mb-3 text-xs text-muted">
        <strong>Stages for this drive:</strong> ${drive.stages.map((s) => `${s.id}: ${escapeHtml(s.name)}`).join(" · ")}
      </div>
      <div class="form-group">
        <textarea class="form-control mono text-xs" id="sr-json" rows="6" placeholder='[{"stage_id": 1, "student_id": "uuid", "status": "PASSED"}]'>[]</textarea>
      </div>`,
    onConfirm: async (modal) => {
      try {
        const parsed = JSON.parse(modal.querySelector("#sr-json").value);
        const res = await apiRequest(`/tpo/drives/${encodeURIComponent(drive.id)}/results/`, { method: "POST", body: { results: parsed } });
        showToast(res.message || "Stage results updated.", "success");
        return true;
      } catch (err) {
        showToast(err.message || "Invalid JSON or save failed.", "error");
        return false;
      }
    },
  });
}

function render() {
  root.innerHTML = `
    <div class="page-header">
      <div>
        <h1>Placement Drives</h1>
        <p>Create drives, manage eligibility criteria versions, control lifecycle status, and record stage outcomes.</p>
      </div>
      <button type="button" class="btn btn-primary btn-sm" id="create-drive-btn"><i data-lucide="plus"></i> New Drive</button>
    </div>

    <div class="flex-col gap-4">
      ${drives.length ? drives.map((d) => `
        <div class="card">
          <div class="flex items-start justify-between flex-wrap gap-3">
            <div>
              <div class="flex items-center gap-2 flex-wrap">
                <h3>${escapeHtml(d.title)}</h3>
                ${statusBadge(d.status)}
                ${demoBadge(d.is_demo)}
                ${badge(`Criteria v${d.criteria_version}`, "neutral")}
              </div>
              <p class="text-sm text-muted mt-1">${escapeHtml(d.company_name)} · ${escapeHtml(d.job_role_title)} · Drive: ${formatDateIST(d.drive_date)} · Deadline: ${formatDateIST(d.application_deadline, true)} · ${d.applications_count} applied</p>
            </div>
            <div class="flex gap-2 flex-wrap">
              <button type="button" class="btn btn-secondary btn-sm" data-edit-crit="${escapeHtml(d.id)}">Edit Criteria</button>
              <button type="button" class="btn btn-secondary btn-sm" data-stage-res="${escapeHtml(d.id)}">Stage Results</button>
              <a href="/tpo/bottlenecks?drive=${encodeURIComponent(d.id)}" class="btn btn-ghost btn-sm">Funnel →</a>
            </div>
          </div>
          <div class="flex gap-2 flex-wrap mt-3">
            ${d.status === "DRAFT" ? `<button type="button" class="btn btn-primary btn-sm" data-drive-action="${escapeHtml(d.id)}" data-act="publish">Publish</button>` : ""}
            ${["DRAFT", "PUBLISHED", "REGISTRATION_CLOSED"].includes(d.status) ? `<button type="button" class="btn btn-accent btn-sm" data-drive-action="${escapeHtml(d.id)}" data-act="open">Open Registration</button>` : ""}
            ${d.status === "REGISTRATION_OPEN" ? `<button type="button" class="btn btn-secondary btn-sm" data-drive-action="${escapeHtml(d.id)}" data-act="close">Close Registration</button>` : ""}
            ${["REGISTRATION_CLOSED", "PUBLISHED"].includes(d.status) ? `<button type="button" class="btn btn-secondary btn-sm" data-drive-action="${escapeHtml(d.id)}" data-act="start">Mark In Progress</button>` : ""}
            ${d.status === "IN_PROGRESS" ? `<button type="button" class="btn btn-primary btn-sm" data-drive-action="${escapeHtml(d.id)}" data-act="complete">Complete</button>` : ""}
            ${!["COMPLETED", "CANCELLED"].includes(d.status) ? `<button type="button" class="btn btn-danger btn-sm" data-drive-action="${escapeHtml(d.id)}" data-act="cancel">Cancel</button>` : ""}
          </div>
        </div>`).join("") : `<div class="card"><div class="state-box"><p class="text-sm text-muted">No placement drives created yet.</p></div></div>`}
    </div>`;

  root.querySelector("#create-drive-btn").addEventListener("click", openCreateDriveModal);
  root.querySelectorAll("[data-edit-crit]").forEach((btn) => {
    const drive = drives.find((x) => x.id === btn.dataset.editCrit);
    btn.addEventListener("click", () => drive && openCriteriaModal(drive));
  });
  root.querySelectorAll("[data-stage-res]").forEach((btn) => {
    const drive = drives.find((x) => x.id === btn.dataset.stageRes);
    btn.addEventListener("click", () => drive && openStageResultsModal(drive));
  });
  root.querySelectorAll("[data-drive-action]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      try {
        const res = await apiRequest(`/tpo/drives/${encodeURIComponent(btn.dataset.driveAction)}/publish/`, {
          method: "POST",
          body: { action: btn.dataset.act },
        });
        showToast(res.message || "Status updated.", "success");
        await loadDrives();
      } catch (err) {
        showToast(err.message || "Action failed.", "error");
      }
    });
  });
  renderIcons();
}

initProtectedPage({ roles: ["TPO"], title: "Placement Drives", onReady: loadDrives });
