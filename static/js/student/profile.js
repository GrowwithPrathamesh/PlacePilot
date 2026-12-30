import { apiRequest } from "/js/api.js";
import { initProtectedPage } from "/js/app.js";
import { badge, escapeHtml, showError, showLoading } from "/js/components.js";
import { showToast } from "/js/notifications.js";
import { applyServerErrors, clearFormErrors } from "/js/validation.js";

const root = document.getElementById("page-root");
let activeTab = "personal";
let state = { skills: [], roles: [], ratings: {}, projects: [], certs: [], steps: [] };

const TABS = [
  ["personal", "Personal"],
  ["academic", "Academic & Marks"],
  ["skills", "Skills"],
  ["career", "Career"],
  ["projects", "Projects & Certificates"],
  ["links", "Links & Resume"],
];

async function loadProfile() {
  showLoading(root, "Loading profile...");
  try {
    const [pr, sk, roles, dash] = await Promise.all([
      apiRequest("/students/profile/"),
      apiRequest("/skills/"),
      apiRequest("/job-roles/"),
      apiRequest("/students/dashboard/"),
    ]);
    state.steps = dash.data.getting_started || [];
    state.skills = sk.data.results || [];
    state.roles = roles.data.results || [];
    state.ratings = pr.data.skill_ratings || {};
    state.projects = (pr.data.profile.projects || []).map((x) => ({ ...x }));
    state.certs = [...(pr.data.profile.certifications || [])];
    render(pr.data.profile, pr.data.completion);
  } catch (err) {
    showError(root, err.message, loadProfile);
  }
}

const num = (v) => escapeHtml(v ?? "");

function renderProjects() {
  return state.projects.map((p, i) => `
    <div class="card" style="padding:12px;margin-bottom:10px;" data-proj="${i}">
      <div class="form-grid">
        <div class="form-group"><label class="form-label">Project name</label><input class="form-control" data-pf="name" value="${num(p.name)}" /></div>
        <div class="form-group"><label class="form-label">Technologies used</label><input class="form-control" data-pf="tech" value="${num(p.tech)}" placeholder="Django, SQL, Bootstrap" /></div>
        <div class="form-group full"><label class="form-label">What does it do? What did you build?</label><textarea class="form-control" data-pf="description" rows="2">${num(p.description)}</textarea></div>
        <div class="form-group full"><label class="form-label">Link (GitHub / demo)</label><input class="form-control" data-pf="link" value="${num(p.link)}" placeholder="https://github.com/you/project" /></div>
      </div>
      <button type="button" class="btn btn-secondary btn-sm" data-remove-proj="${i}">Remove project</button>
    </div>`).join("") || `<p class="text-muted">No projects added yet.</p>`;
}

function renderCerts() {
  return state.certs.map((c, i) => `
    <div class="flex gap-2 mb-2"><input class="form-control" data-cert="${i}" value="${num(c)}" placeholder="e.g. Java Programming - NPTEL" />
    <button type="button" class="btn btn-secondary btn-sm" data-remove-cert="${i}">Remove</button></div>`).join("") || `<p class="text-muted">No certifications added yet.</p>`;
}

function renderChecklist() {
  const gs = state.steps;
  if (!gs.length) return "";
  const done = gs.filter((x) => x.done).length;
  return `
    <div class="card">
      <div class="flex items-center justify-between mb-2">
        <h3 style="margin:0;">Getting Started — ${done}/${gs.length} done</h3>
        <span class="text-sm text-muted">Follow the steps in order</span>
      </div>
      <div class="progress-track mb-3"><div class="progress-fill success" style="width:${Math.round((done / gs.length) * 100)}%"></div></div>
      ${gs.map((x, i) => `
        <div class="pp-step-row" style="display:flex;gap:12px;align-items:flex-start;padding:9px 8px;${x.done ? "opacity:.65;" : ""}">
          <div class="${x.done ? "pp-check" : ""}" style="min-width:26px;height:26px;border-radius:50%;display:flex;align-items:center;justify-content:center;font-weight:700;font-size:.8rem;background:${x.done ? "#16a34a" : x.is_next ? "#1e40af" : "#e2e8f0"};color:${x.done || x.is_next ? "#fff" : "#475569"};">${x.done ? "✓" : i + 1}</div>
          <div style="flex:1;">
            <div style="font-weight:600;">${escapeHtml(x.title)} ${x.is_next ? '<span class="badge badge-info">Next</span>' : ""}</div>
            <div class="text-sm text-muted">${escapeHtml(x.why)}</div>
          </div>
          <a class="btn btn-sm ${x.is_next ? "btn-primary" : "btn-secondary"}" href="${escapeHtml(x.link)}">${x.done ? "Open" : "Start"}</a>
        </div>`).join("")}
    </div>`;
}

function render(p, comp) {
  const sections = comp?.sections || {};
  const path = p.education_path || "TWELFTH";
  const sem = p.semester_sgpa || {};
  const byCat = {};
  state.skills.forEach((s) => { (byCat[s.category] ||= []).push(s); });

  root.innerHTML = `
    <div class="page-header">
      <div>
        <h1>My Profile</h1>
        <p>Fill every tab once. Your marks decide company eligibility, your skills and target role decide your roadmap and interviews.</p>
      </div>
      <div>${badge(`Completion: ${p.profile_completion}%`, p.profile_completion >= 80 ? "success" : "warning")}</div>
    </div>

    ${renderChecklist()}

    <div class="card">
      <div class="flex items-center justify-between mb-2">
        <span class="text-sm fw-600">Profile Completion</span>
        <span class="mono text-sm fw-700">${p.profile_completion}%</span>
      </div>
      <div class="progress-track mb-3"><div class="progress-fill success" style="width:${p.profile_completion}%"></div></div>
      <div class="flex flex-wrap gap-2">
        ${Object.entries(sections).map(([k, v]) => badge(`${k}: ${v.earned}/${v.weight}`, v.complete ? "success" : "neutral")).join("")}
      </div>
    </div>

    <div class="card">
      <div class="tabs" role="tablist" style="flex-wrap:wrap;">
        ${TABS.map(([t, label]) => `<button type="button" class="tab-btn ${activeTab === t ? "active" : ""}" data-tab="${t}">${label}</button>`).join("")}
      </div>
      <form id="profile-form" novalidate>
        <div class="${activeTab === "personal" ? "" : "hidden"}" data-pane="personal">
          <div class="form-grid">
            <div class="form-group"><label class="form-label">First name</label><input class="form-control" name="first_name" value="${num(p.first_name)}" /></div>
            <div class="form-group"><label class="form-label">Last name</label><input class="form-control" name="last_name" value="${num(p.last_name)}" /></div>
            <div class="form-group"><label class="form-label">Email (read-only)</label><input class="form-control" value="${num(p.email)}" disabled /></div>
            <div class="form-group"><label class="form-label">Department / Batch (admin-managed)</label><input class="form-control" value="${num(p.department_code)} — ${num(p.batch_name || "no batch")}" disabled /></div>
            <div class="form-group"><label class="form-label">Enrollment number</label><input class="form-control" value="${num(p.enrollment_number)}" disabled /></div>
            <div class="form-group"><label class="form-label">Phone</label><input class="form-control" name="phone" value="${num(p.phone)}" /></div>
            <div class="form-group full"><label class="form-label">Location</label><input class="form-control" name="location" value="${num(p.location)}" placeholder="City, State" /></div>
          </div>
        </div>

        <div class="${activeTab === "academic" ? "" : "hidden"}" data-pane="academic">
          <div class="form-grid">
            <div class="form-group"><label class="form-label">College name</label><input class="form-control" name="college_name" value="${num(p.college_name)}" /></div>
            <div class="form-group"><label class="form-label">Program</label><input class="form-control" name="program" value="${num(p.program)}" placeholder="B.E. / B.Tech" /></div>
            <div class="form-group"><label class="form-label">Current year</label><input class="form-control" name="current_year" type="number" min="1" max="6" value="${num(p.current_year)}" /></div>
            <div class="form-group"><label class="form-label">Graduation year</label><input class="form-control" name="graduation_year" type="number" value="${num(p.graduation_year)}" /></div>
            <div class="form-group"><label class="form-label">10th percentage (0–100)</label><input class="form-control" name="tenth_percentage" type="number" step="0.01" min="0" max="100" value="${num(p.tenth_percentage)}" /></div>
            <div class="form-group"><label class="form-label">After 10th, I did</label>
              <select class="form-control" name="education_path" id="education-path">
                <option value="TWELFTH" ${path === "TWELFTH" ? "selected" : ""}>12th (HSC)</option>
                <option value="DIPLOMA" ${path === "DIPLOMA" ? "selected" : ""}>Diploma (Direct Second Year)</option>
              </select></div>
            <div class="form-group" id="grp-12th"><label class="form-label">12th percentage (0–100)</label><input class="form-control" name="twelfth_percentage" type="number" step="0.01" min="0" max="100" value="${num(p.twelfth_percentage)}" /></div>
            <div class="form-group" id="grp-dip"><label class="form-label">Diploma percentage (0–100)</label><input class="form-control" name="diploma_percentage" type="number" step="0.01" min="0" max="100" value="${num(p.diploma_percentage)}" /></div>
            <div class="form-group"><label class="form-label">Active backlogs (now)</label><input class="form-control" name="active_backlogs" type="number" min="0" value="${num(p.active_backlogs)}" /></div>
            <div class="form-group"><label class="form-label">Total backlogs (ever)</label><input class="form-control" name="total_backlogs" type="number" min="0" value="${num(p.total_backlogs)}" /></div>
          </div>
          <h3 style="margin:18px 0 6px;">Engineering semester marks (SGPA)</h3>
          <p class="text-sm text-muted">Enter the SGPA of every semester you completed. Leave the rest blank.</p>
          <div class="form-grid">
            ${[1, 2, 3, 4, 5, 6, 7, 8].map((n) => `<div class="form-group"><label class="form-label">Semester ${n}</label><input class="form-control sem-input" data-sem="${n}" type="number" step="0.01" min="0" max="10" value="${num(sem[String(n)])}" /></div>`).join("")}
            <div class="form-group"><label class="form-label">CGPA (0–10)</label><input class="form-control" name="cgpa" id="cgpa-input" type="number" step="0.01" min="0" max="10" value="${num(p.cgpa)}" />
              <button type="button" class="btn btn-secondary btn-sm" id="calc-cgpa" style="margin-top:6px;">Calculate from semesters (average)</button></div>
          </div>
          <p class="text-xs text-muted">If your college uses credit weights, type your official CGPA from the marksheet instead.</p>
        </div>

        <div class="${activeTab === "skills" ? "" : "hidden"}" data-pane="skills">
          <p class="text-sm text-muted">Rate each skill you know, 1 = Beginner, 5 = Proficient. Be honest: the skill quiz later verifies your rating. Leave unknown skills as "Not rated".</p>
          ${Object.entries(byCat).map(([cat, list]) => `
            <h4 style="margin:14px 0 6px;">${escapeHtml(cat.replace(/_/g, " "))}</h4>
            <div class="form-grid">
              ${list.map((s) => `<div class="form-group"><label class="form-label">${escapeHtml(s.name)}</label>
                <select class="form-control skill-rate" data-skill="${s.id}">
                  <option value="">Not rated</option>
                  ${[1, 2, 3, 4, 5].map((n) => `<option value="${n}" ${String(state.ratings[s.id]) === String(n) ? "selected" : ""}>${n}</option>`).join("")}
                </select></div>`).join("")}
            </div>`).join("")}
        </div>

        <div class="${activeTab === "career" ? "" : "hidden"}" data-pane="career">
          <div class="form-grid">
            <div class="form-group full"><label class="form-label">Target job role *</label>
              <select class="form-control" id="target-role">
                <option value="">— Choose a role —</option>
                ${state.roles.map((r) => `<option value="${r.id}" ${r.id === p.target_role_id ? "selected" : ""}>${escapeHtml(r.title)}</option>`).join("")}
              </select>
              <span class="text-xs text-muted">Skill gaps, roadmap and mock interviews are made for this role. Changing it re-calculates your skill gap.</span></div>
            <div class="form-group"><label class="form-label">Preferred companies</label><input class="form-control" name="preferred_companies" value="${num(p.preferred_companies)}" placeholder="Infosys, TCS, Wipro" /></div>
            <div class="form-group"><label class="form-label">Career interests</label><input class="form-control" name="career_interests" value="${num(p.career_interests)}" placeholder="Backend, AI, Data" /></div>
            <div class="form-group"><label class="form-label">Study hours per week</label><input class="form-control" name="hours_per_week" type="number" min="1" max="80" value="${num(p.hours_per_week)}" /></div>
          </div>
        </div>

        <div class="${activeTab === "projects" ? "" : "hidden"}" data-pane="projects">
          <h3 style="margin-bottom:6px;">Projects</h3>
          <div id="proj-list">${renderProjects()}</div>
          <button type="button" class="btn btn-secondary btn-sm" id="add-proj">+ Add project</button>
          <h3 style="margin:20px 0 6px;">Certifications and courses</h3>
          <div id="cert-list">${renderCerts()}</div>
          <button type="button" class="btn btn-secondary btn-sm" id="add-cert">+ Add certification</button>
        </div>

        <div class="${activeTab === "links" ? "" : "hidden"}" data-pane="links">
          <div class="form-grid">
            <div class="form-group"><label class="form-label">GitHub profile URL</label><input class="form-control" name="github_url" type="url" value="${num(p.github_url)}" placeholder="https://github.com/username" /></div>
            <div class="form-group"><label class="form-label">LinkedIn URL</label><input class="form-control" name="linkedin_url" type="url" value="${num(p.linkedin_url)}" /></div>
            <div class="form-group"><label class="form-label">Portfolio URL</label><input class="form-control" name="portfolio_url" type="url" value="${num(p.portfolio_url)}" /></div>
          </div>
          <p class="mt-4">Resume: <a href="/student/resume">open Resume Analysis to upload your PDF resume</a>.</p>
        </div>

        <div class="flex justify-end mt-6">
          <button type="submit" class="btn btn-primary" id="save-profile-btn">Save changes</button>
        </div>
      </form>
    </div>`;

  const syncPath = () => {
    const dip = root.querySelector("#education-path").value === "DIPLOMA";
    root.querySelector("#grp-12th").classList.toggle("hidden", dip);
    root.querySelector("#grp-dip").classList.toggle("hidden", !dip);
  };
  root.querySelector("#education-path").addEventListener("change", syncPath);
  syncPath();

  root.querySelector("#calc-cgpa").addEventListener("click", () => {
    const vals = [...root.querySelectorAll(".sem-input")].map((i) => parseFloat(i.value)).filter((v) => !Number.isNaN(v));
    if (!vals.length) { showToast("Enter at least one semester SGPA first.", "error"); return; }
    root.querySelector("#cgpa-input").value = (vals.reduce((a, b) => a + b, 0) / vals.length).toFixed(2);
  });

  const syncLists = () => {
    state.projects = [...root.querySelectorAll("[data-proj]")].map((el) => {
      const o = {};
      el.querySelectorAll("[data-pf]").forEach((i) => { o[i.dataset.pf] = i.value; });
      return o;
    });
    state.certs = [...root.querySelectorAll("[data-cert]")].map((i) => i.value);
  };
  const rerenderLists = () => {
    root.querySelector("#proj-list").innerHTML = renderProjects();
    root.querySelector("#cert-list").innerHTML = renderCerts();
    bindListButtons();
  };
  const bindListButtons = () => {
    root.querySelectorAll("[data-remove-proj]").forEach((b) => b.addEventListener("click", () => { syncLists(); state.projects.splice(Number(b.dataset.removeProj), 1); rerenderLists(); }));
    root.querySelectorAll("[data-remove-cert]").forEach((b) => b.addEventListener("click", () => { syncLists(); state.certs.splice(Number(b.dataset.removeCert), 1); rerenderLists(); }));
  };
  bindListButtons();
  root.querySelector("#add-proj").addEventListener("click", () => { syncLists(); state.projects.push({ name: "", tech: "", description: "", link: "" }); rerenderLists(); });
  root.querySelector("#add-cert").addEventListener("click", () => { syncLists(); state.certs.push(""); rerenderLists(); });

  root.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      activeTab = btn.dataset.tab;
      root.querySelectorAll(".tab-btn").forEach((b) => b.classList.toggle("active", b === btn));
      root.querySelectorAll("[data-pane]").forEach((pane) => pane.classList.toggle("hidden", pane.dataset.pane !== activeTab));
    });
  });

  const form = root.querySelector("#profile-form");
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    clearFormErrors(form);
    syncLists();
    const body = {};
    new FormData(form).forEach((v, k) => { body[k] = v; });
    body.semester_sgpa = {};
    root.querySelectorAll(".sem-input").forEach((i) => { if (i.value !== "") body.semester_sgpa[i.dataset.sem] = i.value; });
    body.projects = state.projects;
    body.certifications = state.certs;
    try {
      const res = await apiRequest("/students/profile/", { method: "PATCH", body });

      const ratings = [...root.querySelectorAll(".skill-rate")].filter((s) => s.value).map((s) => ({ skill_id: Number(s.dataset.skill), level: Number(s.value) }));
      if (ratings.length) await apiRequest("/skills/self-rating/", { method: "POST", body: { ratings } });

      const roleVal = root.querySelector("#target-role").value;
      if (roleVal && Number(roleVal) !== res.data.profile.target_role_id) {
        await apiRequest("/students/target-role/", { method: "POST", body: { job_role_id: Number(roleVal) } });
      }
      showToast("Profile saved.", "success");
      await loadProfile();
    } catch (err) {
      applyServerErrors(form, err.errors);
      showToast(err.message || "Please check highlighted fields.", "error");
    }
  });
}

initProtectedPage({ roles: ["STUDENT"], title: "My Profile", onReady: loadProfile });
