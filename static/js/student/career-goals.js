import { apiRequest } from "/js/api.js";
import { initProtectedPage } from "/js/app.js";
import { badge, escapeHtml, openModal, showError, showLoading } from "/js/components.js";
import { showToast } from "/js/notifications.js";

const root = document.getElementById("page-root");
const LEVELS = { 1: "Beginner", 2: "Basic", 3: "Intermediate", 4: "Advanced", 5: "Proficient" };
let roles = [];
let filter = "";

function skillChips(r) {
  const must = (r.required_skills || []).filter((s) => s.is_mandatory);
  const opt = (r.required_skills || []).filter((s) => !s.is_mandatory);
  const chip = (s) => badge(`${escapeHtml(s.skill_name)} · ${LEVELS[s.required_level] || "L" + s.required_level}`, s.is_mandatory ? "info" : "neutral");
  return `
    <div class="text-xs fw-600 mt-2 mb-1">Must-have skills</div>
    <div class="flex flex-wrap gap-2">${must.map(chip).join("") || '<span class="text-muted text-sm">None</span>'}</div>
    ${opt.length ? `<div class="text-xs fw-600 mt-2 mb-1">Good to have</div><div class="flex flex-wrap gap-2">${opt.map(chip).join("")}</div>` : ""}`;
}

function render() {
  const current = roles.find((r) => r.is_selected);
  const q = filter.trim().toLowerCase();
  const shown = roles.filter((r) => !q || r.title.toLowerCase().includes(q) || (r.domain || "").toLowerCase().includes(q));

  root.innerHTML = `
    <div class="page-header">
      <div>
        <h1>Career Goals</h1>
        <p>Your target role is the most important setting. Skill gaps, roadmap and mock interviews are all built around it.</p>
      </div>
    </div>

    <div class="card">
      <h3 style="margin-bottom:8px;">How this works</h3>
      <div class="grid-3" style="gap:12px;">
        <div><strong>1. Choose a role</strong><div class="text-sm text-muted">Pick the job you want. Each role lists the skills it needs and the level for each skill.</div></div>
        <div><strong>2. Take the skill quiz</strong><div class="text-sm text-muted">We compare your level with the level the role needs and show your skill gaps.</div></div>
        <div><strong>3. Follow your roadmap</strong><div class="text-sm text-muted">A study plan is generated for your gaps. You can change the role any time; completed roadmap tasks stay saved.</div></div>
      </div>
      <div class="text-xs text-muted mt-2">Levels: 1 Beginner · 2 Basic · 3 Intermediate · 4 Advanced · 5 Proficient</div>
    </div>

    ${current ? `
    <div class="next-action-card" style="margin-bottom:18px;">
      <div class="text-xs" style="opacity:.8;">Your current target role</div>
      <h2 style="margin:4px 0 8px;color:inherit;">${escapeHtml(current.title)}</h2>
      <div class="flex flex-wrap gap-2">
        <a class="btn btn-light btn-sm" href="/student/skill-assessment">Next: Take skill quiz</a>
        <a class="btn btn-outline-light btn-sm" href="/student/skill-gap">View skill gaps</a>
        <a class="btn btn-outline-light btn-sm" href="/student/roadmap">Roadmap</a>
      </div>
    </div>` : `
    <div class="banner banner-warning">You have not chosen a target role yet. Choose one below to unlock skill gaps, roadmap and mock interviews.</div>`}

    <div class="form-group" style="max-width:360px;">
      <input class="form-control" id="role-search" placeholder="Search roles (e.g. Java, Data, Web)" value="${escapeHtml(filter)}" />
    </div>

    <div id="role-grid">${rolesGrid(shown, current)}</div>`;

  const search = root.querySelector("#role-search");
  let frame = null;
  search.addEventListener("input", () => {
    filter = search.value;
    cancelAnimationFrame(frame);
    frame = requestAnimationFrame(() => {
      const needle = filter.trim().toLowerCase();
      const list = roles.filter((r) => !needle || r.title.toLowerCase().includes(needle) || (r.domain || "").toLowerCase().includes(needle));
      root.querySelector("#role-grid").innerHTML = rolesGrid(list, current);
      bindRoleButtons(current);
    });
  });
  bindRoleButtons(current);
}

function rolesGrid(shown, current) {
  return `
    <div class="grid-2">
      ${shown.map((r) => `
        <div class="role-card ${r.is_selected ? "selected" : ""}">
          <div class="flex items-start justify-between gap-2">
            <div>
              <h3>${escapeHtml(r.title)}</h3>
              <div class="text-xs text-muted mt-1">${escapeHtml(r.domain || "")}</div>
            </div>
            ${r.is_selected ? badge("Your target", "brand") : ""}
          </div>
          <p class="text-sm">${escapeHtml(r.description || "")}</p>
          ${skillChips(r)}
          <div class="mt-3">
            <button type="button" class="btn ${r.is_selected ? "btn-secondary" : "btn-primary"} btn-sm" data-role-id="${r.id}" ${r.is_selected ? "disabled" : ""}>
              ${r.is_selected ? "Selected ✓" : current ? "Switch to this role" : "Choose this role"}
            </button>
          </div>
        </div>`).join("") || '<div class="state-box">No roles match your search.</div>'}
    </div>`;
}

function bindRoleButtons(current) {
  root.querySelectorAll("[data-role-id]").forEach((btn) => {
    btn.addEventListener("click", () => chooseRole(roles.find((r) => String(r.id) === btn.dataset.roleId), current));
  });
}

function chooseRole(role, current) {
  openModal({
    title: current ? `Switch to ${role.title}?` : `Choose ${role.title}?`,
    confirmLabel: current ? "Yes, switch role" : "Yes, choose this role",
    bodyHtml: `
      <p>Your skill gap will be calculated again for <strong>${escapeHtml(role.title)}</strong>.</p>
      <ul class="text-sm text-muted" style="margin:8px 0 0 18px;line-height:1.7;">
        <li>Your earlier skill gap results are kept in history.</li>
        <li>Roadmap tasks you already completed stay saved.</li>
        <li>New mock interviews will use this role.</li>
      </ul>`,
    onConfirm: async () => {
      try {
        await apiRequest("/students/target-role/", { method: "POST", body: { job_role_id: Number(role.id) } });
        showToast(`Target role set: ${role.title}. Next: take the skill quiz.`, "success");
        await loadRoles();
        return true;
      } catch (err) {
        showToast(err.message || "Could not select role.", "error");
        return false;
      }
    },
  });
}

async function loadRoles() {
  showLoading(root, "Loading job roles...");
  try {
    const res = await apiRequest("/job-roles/");
    roles = res.data.results || [];
    render();
  } catch (err) {
    showError(root, err.message, loadRoles);
  }
}

initProtectedPage({ roles: ["STUDENT"], title: "Career Goals", onReady: loadRoles });
