import { apiRequest } from "/js/api.js";
import { initProtectedPage } from "/js/app.js";
import { badge, escapeHtml, renderIcons, showError, showLoading } from "/js/components.js";
import { showToast } from "/js/notifications.js";

const root = document.getElementById("page-root");
let activeTab = "skills"; // skills | roles | mappings | aliases

async function loadMasterData() {
  showLoading(root, "Loading master data...");
  try {
    const [skRes, rRes, rsRes, alRes, dRes] = await Promise.all([
      apiRequest("/manage/skills/"),
      apiRequest("/manage/job-roles/"),
      apiRequest("/manage/role-skills/"),
      apiRequest("/manage/branch-aliases/"),
      apiRequest("/manage/departments/"),
    ]);
    render({
      skills: skRes.data.results || [],
      roles: rRes.data.results || [],
      roleSkills: rsRes.data.results || [],
      aliases: alRes.data.results || [],
      departments: dRes.data.results || [],
    });
  } catch (err) {
    showError(root, err.message, loadMasterData);
  }
}

function render(data) {
  let contentHtml = "";
  if (activeTab === "skills") {
    contentHtml = `
      <div class="card">
        <div class="card-header"><div class="card-title">Skills Catalog (${data.skills.length})</div></div>
        <form id="skill-form" class="flex gap-2 flex-wrap mb-4">
          <input class="form-control" name="name" placeholder="Skill name (e.g. Docker)" style="max-width:220px;" required />
          <select class="form-control" name="category" style="max-width:180px;">
            ${["PROGRAMMING", "FRAMEWORK", "DATABASE", "CORE_CS", "APTITUDE", "COMMUNICATION", "PROFESSIONAL", "TOOLS"].map((c) => `<option value="${c}">${c}</option>`).join("")}
          </select>
          <input class="form-control" name="description" placeholder="Short description" style="flex:1;min-width:180px;" />
          <button type="submit" class="btn btn-primary btn-sm">Add / Update</button>
        </form>
        <div class="table-wrap">
          <table class="table">
            <thead><tr><th>Name</th><th>Category</th><th>Slug</th><th>Status</th></tr></thead>
            <tbody>
              ${data.skills.map((s) => `
                <tr>
                  <td class="fw-600">${escapeHtml(s.name)}</td>
                  <td>${badge(s.category, "info")}</td>
                  <td class="mono text-xs text-muted">${escapeHtml(s.slug)}</td>
                  <td>${s.is_active ? badge("Active", "success") : badge("Inactive", "neutral")}</td>
                </tr>`).join("")}
            </tbody>
          </table>
        </div>
      </div>`;
  } else if (activeTab === "roles") {
    contentHtml = `
      <div class="card">
        <div class="card-header"><div class="card-title">Job Roles (${data.roles.length})</div></div>
        <form id="role-form" class="flex gap-2 flex-wrap mb-4">
          <input class="form-control" name="title" placeholder="Role title (e.g. DevOps Engineer)" style="max-width:240px;" required />
          <input class="form-control" name="domain" placeholder="Domain" value="Engineering" style="max-width:160px;" />
          <input class="form-control" name="description" placeholder="Description" style="flex:1;min-width:180px;" />
          <button type="submit" class="btn btn-primary btn-sm">Add / Update</button>
        </form>
        <div class="table-wrap">
          <table class="table">
            <thead><tr><th>Title</th><th>Domain</th><th>Mapped Skills</th><th>Status</th></tr></thead>
            <tbody>
              ${data.roles.map((r) => `
                <tr>
                  <td class="fw-600">${escapeHtml(r.title)}</td>
                  <td>${escapeHtml(r.domain)}</td>
                  <td class="mono">${r.skill_count}</td>
                  <td>${r.is_active ? badge("Active", "success") : badge("Inactive", "neutral")}</td>
                </tr>`).join("")}
            </tbody>
          </table>
        </div>
      </div>`;
  } else if (activeTab === "mappings") {
    contentHtml = `
      <div class="card">
        <div class="card-header"><div class="card-title">Role–Skill Requirements (${data.roleSkills.length})</div></div>
        <form id="rs-form" class="flex gap-2 flex-wrap mb-4 items-center">
          <select class="form-control" name="job_role_id" style="max-width:210px;" required>
            ${data.roles.map((r) => `<option value="${r.id}">${escapeHtml(r.title)}</option>`).join("")}
          </select>
          <select class="form-control" name="skill_id" style="max-width:190px;" required>
            ${data.skills.map((s) => `<option value="${s.id}">${escapeHtml(s.name)}</option>`).join("")}
          </select>
          <select class="form-control" name="required_level" style="max-width:120px;">
            ${[1, 2, 3, 4, 5].map((n) => `<option value="${n}" ${n === 4 ? "selected" : ""}>Lvl ${n}</option>`).join("")}
          </select>
          <select class="form-control" name="importance" style="max-width:120px;">
            ${[1, 2, 3].map((n) => `<option value="${n}" ${n === 2 ? "selected" : ""}>Imp ${n}</option>`).join("")}
          </select>
          <label class="flex items-center gap-2 text-sm"><input type="checkbox" name="is_mandatory" checked /> Mandatory</label>
          <button type="submit" class="btn btn-primary btn-sm">Save Mapping</button>
        </form>
        <div class="table-wrap">
          <table class="table">
            <thead><tr><th>Role</th><th>Skill</th><th>Required Level</th><th>Importance</th><th>Mandatory</th></tr></thead>
            <tbody>
              ${data.roleSkills.map((rs) => `
                <tr>
                  <td class="fw-600">${escapeHtml(rs.job_role_title)}</td>
                  <td>${escapeHtml(rs.skill_name)}</td>
                  <td class="mono">${rs.required_level} / 5</td>
                  <td class="mono">${rs.importance} / 3</td>
                  <td>${rs.is_mandatory ? badge("Mandatory", "info") : badge("Optional", "neutral")}</td>
                </tr>`).join("")}
            </tbody>
          </table>
        </div>
      </div>`;
  } else {
    contentHtml = `
      <div class="card">
        <div class="card-header"><div class="card-title">Branch Aliases (${data.aliases.length})</div></div>
        <p class="text-sm text-muted mb-3">Maps free-text branch names (e.g. COMPUTER ENGINEERING) to standard department codes (e.g. CSE) during eligibility checks.</p>
        <form id="alias-form" class="flex gap-2 flex-wrap mb-4">
          <input class="form-control" name="alias" placeholder="Alias text (e.g. COMPUTER SCIENCE)" style="max-width:280px;" required />
          <select class="form-control" name="department_id" style="max-width:180px;" required>
            ${data.departments.map((d) => `<option value="${d.id}">${escapeHtml(d.code)} — ${escapeHtml(d.name)}</option>`).join("")}
          </select>
          <button type="submit" class="btn btn-primary btn-sm">Save Alias</button>
        </form>
        <div class="table-wrap">
          <table class="table">
            <thead><tr><th>Alias</th><th>Maps To</th><th>Action</th></tr></thead>
            <tbody>
              ${data.aliases.map((a) => `
                <tr>
                  <td class="mono fw-600">${escapeHtml(a.alias)}</td>
                  <td>${badge(a.department_code, "success")}</td>
                  <td><button type="button" class="btn btn-danger btn-sm" data-del-alias="${a.id}">Delete</button></td>
                </tr>`).join("")}
            </tbody>
          </table>
        </div>
      </div>`;
  }

  root.innerHTML = `
    <div class="page-header">
      <div>
        <h1>Master Data Management</h1>
        <p>Configure skills, target job roles, requirement matrices, and branch aliases used by all engines.</p>
      </div>
    </div>
    <div class="tabs">
      <button type="button" class="tab-btn ${activeTab === "skills" ? "active" : ""}" data-tab="skills">Skills (${data.skills.length})</button>
      <button type="button" class="tab-btn ${activeTab === "roles" ? "active" : ""}" data-tab="roles">Job Roles (${data.roles.length})</button>
      <button type="button" class="tab-btn ${activeTab === "mappings" ? "active" : ""}" data-tab="mappings">Role–Skill Matrix</button>
      <button type="button" class="tab-btn ${activeTab === "aliases" ? "active" : ""}" data-tab="aliases">Branch Aliases (${data.aliases.length})</button>
    </div>
    ${contentHtml}`;

  root.querySelectorAll("[data-tab]").forEach((btn) => {
    btn.addEventListener("click", () => {
      activeTab = btn.dataset.tab;
      render(data);
    });
  });

  root.querySelector("#skill-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await apiRequest("/manage/skills/", { method: "POST", body: Object.fromEntries(new FormData(e.target).entries()) });
      showToast("Skill saved.", "success");
      await loadMasterData();
    } catch (err) { showToast(err.message, "error"); }
  });

  root.querySelector("#role-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await apiRequest("/manage/job-roles/", { method: "POST", body: Object.fromEntries(new FormData(e.target).entries()) });
      showToast("Job role saved.", "success");
      await loadMasterData();
    } catch (err) { showToast(err.message, "error"); }
  });

  root.querySelector("#rs-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    try {
      await apiRequest("/manage/role-skills/", {
        method: "POST",
        body: {
          job_role_id: Number(fd.get("job_role_id")),
          skill_id: Number(fd.get("skill_id")),
          required_level: Number(fd.get("required_level")),
          importance: Number(fd.get("importance")),
          is_mandatory: fd.get("is_mandatory") === "on",
        },
      });
      showToast("Role skill mapping saved.", "success");
      await loadMasterData();
    } catch (err) { showToast(err.message, "error"); }
  });

  root.querySelector("#alias-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await apiRequest("/manage/branch-aliases/", { method: "POST", body: Object.fromEntries(new FormData(e.target).entries()) });
      showToast("Branch alias saved.", "success");
      await loadMasterData();
    } catch (err) { showToast(err.message, "error"); }
  });

  root.querySelectorAll("[data-del-alias]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      try {
        await apiRequest(`/manage/branch-aliases/?id=${encodeURIComponent(btn.dataset.delAlias)}`, { method: "DELETE" });
        showToast("Alias deleted.", "success");
        await loadMasterData();
      } catch (err) { showToast(err.message, "error"); }
    });
  });

  renderIcons();
}

initProtectedPage({ roles: ["ADMIN"], title: "Master Data", onReady: loadMasterData });
