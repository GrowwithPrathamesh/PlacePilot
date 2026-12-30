import { apiRequest } from "/js/api.js";
import { initProtectedPage } from "/js/app.js";
import { badge, escapeHtml, formatDateIST, renderIcons, showError, showLoading } from "/js/components.js";
import { showToast } from "/js/notifications.js";

const root = document.getElementById("page-root");

async function loadInstitution() {
  showLoading(root, "Loading departments, batches, and faculty assignments...");
  try {
    const [dRes, bRes, fRes] = await Promise.all([
      apiRequest("/manage/departments/"),
      apiRequest("/manage/batches/"),
      apiRequest("/manage/faculty-assignments/"),
    ]);
    render(dRes.data.results || [], bRes.data.results || [], fRes.data.faculty || [], fRes.data.assignments || []);
  } catch (err) {
    showError(root, err.message, loadInstitution);
  }
}

function render(departments, batches, faculty, assignments) {
  root.innerHTML = `
    <div class="page-header">
      <div>
        <h1>Institution Setup</h1>
        <p>Manage departments, academic batches, and which batches each faculty mentor can view.</p>
      </div>
    </div>

    <div class="grid grid-2 mb-6">
      <div class="card">
        <div class="card-header"><div class="card-title">Departments (${departments.length})</div></div>
        <form id="dept-form" class="flex gap-2 mb-4 flex-wrap">
          <input class="form-control" name="code" placeholder="Code (e.g. CSE)" style="max-width:120px;" required />
          <input class="form-control" name="name" placeholder="Department full name" style="flex:1;min-width:180px;" required />
          <button type="submit" class="btn btn-primary btn-sm">Save</button>
        </form>
        <div class="table-wrap">
          <table class="table">
            <thead><tr><th>Code</th><th>Name</th><th>Status</th></tr></thead>
            <tbody>
              ${departments.map((d) => `
                <tr>
                  <td class="mono fw-700">${escapeHtml(d.code)}</td>
                  <td>${escapeHtml(d.name)}</td>
                  <td>${d.is_active ? badge("Active", "success") : badge("Inactive", "neutral")}</td>
                </tr>`).join("")}
            </tbody>
          </table>
        </div>
      </div>

      <div class="card">
        <div class="card-header"><div class="card-title">Academic Batches (${batches.length})</div></div>
        <form id="batch-form" class="form-grid mb-4">
          <div class="form-group">
            <label class="form-label">Department</label>
            <select class="form-control" name="department_id" required>
              ${departments.map((d) => `<option value="${d.id}">${escapeHtml(d.code)}</option>`).join("")}
            </select>
          </div>
          <div class="form-group">
            <label class="form-label">Batch Name</label>
            <input class="form-control" name="batch_name" placeholder="e.g. CSE 2028" required />
          </div>
          <div class="form-group">
            <label class="form-label">Admission Year</label>
            <input type="number" class="form-control" name="admission_year" value="2024" required />
          </div>
          <div class="form-group">
            <label class="form-label">Graduation Year</label>
            <input type="number" class="form-control" name="graduation_year" value="2028" required />
          </div>
          <div class="form-group full flex justify-end">
            <button type="submit" class="btn btn-primary btn-sm">Save Batch</button>
          </div>
        </form>
        <div class="table-wrap">
          <table class="table">
            <thead><tr><th>Batch</th><th>Dept</th><th>Years</th></tr></thead>
            <tbody>
              ${batches.map((b) => `
                <tr>
                  <td class="fw-600">${escapeHtml(b.batch_name)}</td>
                  <td class="mono">${escapeHtml(b.department_code)}</td>
                  <td class="mono text-xs">${b.admission_year}–${b.graduation_year}</td>
                </tr>`).join("")}
            </tbody>
          </table>
        </div>
      </div>
    </div>

    <div class="card">
      <div class="card-header"><div class="card-title">Faculty–Batch Assignments (${assignments.length})</div></div>
      <form id="assign-form" class="flex gap-2 flex-wrap mb-4">
        <select class="form-control" name="faculty_id" style="max-width:280px;" required>
          <option value="">Select Faculty Member...</option>
          ${faculty.map((f) => `<option value="${escapeHtml(f.id)}">${escapeHtml(f.name)} (${escapeHtml(f.employee_id)})</option>`).join("")}
        </select>
        <select class="form-control" name="batch_id" style="max-width:200px;" required>
          <option value="">Select Batch...</option>
          ${batches.map((b) => `<option value="${b.id}">${escapeHtml(b.batch_name)}</option>`).join("")}
        </select>
        <button type="submit" class="btn btn-primary btn-sm">Assign Batch</button>
      </form>
      ${assignments.length ? `
        <div class="table-wrap">
          <table class="table">
            <thead><tr><th>Faculty</th><th>Batch</th><th>Assigned On</th><th>Action</th></tr></thead>
            <tbody>
              ${assignments.map((a) => `
                <tr>
                  <td class="fw-600">${escapeHtml(a.faculty_name)}</td>
                  <td>${badge(a.batch_name, "info")}</td>
                  <td class="text-xs text-muted">${formatDateIST(a.assigned_at)}</td>
                  <td><button type="button" class="btn btn-danger btn-sm" data-del-assign="${a.id}">Remove</button></td>
                </tr>`).join("")}
            </tbody>
          </table>
        </div>` : `<p class="text-sm text-muted">No faculty–batch assignments yet.</p>`}
    </div>`;

  root.querySelector("#dept-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await apiRequest("/manage/departments/", { method: "POST", body: Object.fromEntries(new FormData(e.target).entries()) });
      showToast("Department saved.", "success");
      await loadInstitution();
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  root.querySelector("#batch-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await apiRequest("/manage/batches/", { method: "POST", body: Object.fromEntries(new FormData(e.target).entries()) });
      showToast("Batch saved.", "success");
      await loadInstitution();
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  root.querySelector("#assign-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await apiRequest("/manage/faculty-assignments/", { method: "POST", body: Object.fromEntries(new FormData(e.target).entries()) });
      showToast("Faculty assigned to batch.", "success");
      await loadInstitution();
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  root.querySelectorAll("[data-del-assign]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      try {
        await apiRequest(`/manage/faculty-assignments/?id=${encodeURIComponent(btn.dataset.delAssign)}`, { method: "DELETE" });
        showToast("Assignment removed.", "success");
        await loadInstitution();
      } catch (err) {
        showToast(err.message, "error");
      }
    });
  });

  renderIcons();
}

initProtectedPage({ roles: ["ADMIN"], title: "Institution Setup", onReady: loadInstitution });
