import { apiRequest } from "/js/api.js";
import { initProtectedPage } from "/js/app.js";
import {
  badge,
  demoBadge,
  escapeHtml,
  formatDateIST,
  renderIcons,
  showEmpty,
  showError,
  showLoading,
  statusBadge,
} from "/js/components.js";
import { showToast } from "/js/notifications.js";

const root = document.getElementById("page-root");

let profile = null;
let drives = [];
let applications = [];
let permissions = [];
let aiDisclosure = "";
let accessHistory = [];

// Local UI state keyed by drive id
const activeResults = {};
const expandedBreakdowns = {};
const busyDriveAction = {};
const busyPermToggle = {};
let activeFilter = "ALL";

function formatVal(v) {
  if (v === null || v === undefined || v === "") return "Missing";
  if (Array.isArray(v)) {
    return v.map((x) => (x === null || x === undefined || x === "" ? "—" : x)).join(" / ");
  }
  return String(v);
}

function formatCriterionName(raw) {
  return String(raw || "Criterion").replace(/_/g, " ");
}

function overallPillInfo(overall) {
  const s = String(overall || "").toUpperCase();
  if (s === "ELIGIBLE") return { cls: "pass", text: "PASS · Eligible" };
  if (s === "CONDITIONALLY_ELIGIBLE") return { cls: "miss", text: "CONDITIONAL · Advisory fail" };
  if (s === "NOT_ELIGIBLE") return { cls: "fail", text: "FAIL · Not eligible" };
  if (s === "INSUFFICIENT_INFORMATION") return { cls: "miss", text: "MISSING · Info needed" };
  return { cls: "neutral", text: "Not checked" };
}

function criterionChipClass(status) {
  const s = String(status || "").toUpperCase();
  if (s === "PASS") return "pass";
  if (s === "FAIL") return "fail";
  return "miss";
}

function isAcademicShared() {
  const row = permissions.find((p) => p.permission_type === "ACADEMIC");
  return row ? Boolean(row.granted) : false;
}

function getEffectiveOverall(drive) {
  return activeResults[drive.id]?.overall || drive.last_eligibility?.overall || "";
}

function driveMatchesFilter(drive) {
  if (activeFilter === "ALL") return true;
  if (activeFilter === "APPLIED") return Boolean(drive.applied);
  if (activeFilter === "OPEN") {
    const deadlinePassed = new Date() > new Date(drive.application_deadline);
    return (drive.status === "PUBLISHED" || drive.status === "REGISTRATION_OPEN") && !deadlinePassed;
  }
  if (activeFilter === "ELIGIBLE") {
    const ov = getEffectiveOverall(drive);
    return ov === "ELIGIBLE" || ov === "CONDITIONALLY_ELIGIBLE";
  }
  return true;
}

async function loadAll() {
  showLoading(root, "Loading eligibility checker and privacy settings...");
  try {
    const [pRes, dRes, aRes, permRes, histRes] = await Promise.all([
      apiRequest("/students/profile/"),
      apiRequest("/drives/"),
      apiRequest("/drives/my-applications/"),
      apiRequest("/privacy/permissions/"),
      apiRequest("/privacy/data-access-history/"),
    ]);
    profile = pRes.data?.profile || null;
    drives = dRes.data?.results || [];
    applications = aRes.data?.results || [];
    permissions = permRes.data?.permissions || [];
    aiDisclosure = permRes.data?.ai_disclosure || "";
    accessHistory = histRes.data?.results || [];
    render();
  } catch (err) {
    showError(root, err.message || "Unable to load eligibility and privacy data.", loadAll);
  }
}

async function refreshDrivesAndApps() {
  const [dRes, aRes] = await Promise.all([
    apiRequest("/drives/"),
    apiRequest("/drives/my-applications/"),
  ]);
  drives = dRes.data?.results || [];
  applications = aRes.data?.results || [];
}

function renderProfileStrip() {
  if (!profile) {
    return `<p class="ep-card-sub">Academic profile details will appear here once loaded.</p>`;
  }

  const chips = [];
  if (profile.department_code) {
    chips.push(`<span class="ep-stat-chip">Branch: ${escapeHtml(profile.department_code)}</span>`);
  }
  if (profile.cgpa !== null && profile.cgpa !== undefined) {
    chips.push(`<span class="ep-stat-chip">CGPA: ${escapeHtml(profile.cgpa)}</span>`);
  } else {
    chips.push(`<span class="ep-stat-chip warn">CGPA: Missing</span>`);
  }

  const hasTwelfth = profile.twelfth_percentage !== null && profile.twelfth_percentage !== undefined;
  const hasDiploma = profile.diploma_percentage !== null && profile.diploma_percentage !== undefined;
  if (hasTwelfth) {
    chips.push(`<span class="ep-stat-chip">12th: ${escapeHtml(profile.twelfth_percentage)}%</span>`);
  }
  if (hasDiploma) {
    chips.push(`<span class="ep-stat-chip">Diploma: ${escapeHtml(profile.diploma_percentage)}%</span>`);
  }
  if (!hasTwelfth && !hasDiploma) {
    chips.push(`<span class="ep-stat-chip warn">12th/Diploma: Missing</span>`);
  }

  if (profile.active_backlogs !== null && profile.active_backlogs !== undefined) {
    chips.push(
      `<span class="ep-stat-chip ${profile.active_backlogs > 0 ? "warn" : ""}">Active backlogs: ${escapeHtml(profile.active_backlogs)}</span>`
    );
  } else {
    chips.push(`<span class="ep-stat-chip warn">Backlogs: Missing</span>`);
  }

  return `<div class="ep-profile-strip">${chips.join("")}</div>`;
}

function renderCriterionChips(criteriaList) {
  if (!criteriaList.length) return "";
  return `
    <div class="ep-chips">
      ${criteriaList.map((c) => {
        const cls = criterionChipClass(c.status);
        const label = formatCriterionName(c.type);
        return `<span class="ep-chip ${cls}" title="Required: ${escapeHtml(formatVal(c.required))} · Yours: ${escapeHtml(formatVal(c.student_value))}">${escapeHtml(c.status)} · ${escapeHtml(label)}</span>`;
      }).join("")}
    </div>`;
}

function renderBreakdown(drive, res) {
  const criteria = res.criteria || [];
  const isOpen = Boolean(expandedBreakdowns[drive.id]);
  const disclaimer = res.disclaimer || drive.disclaimer || "Final eligibility is subject to official company and college verification.";
  return `
    <div class="ep-breakdown-wrap">
      <div class="ep-breakdown-head">
        <span>Criteria v${escapeHtml(res.criteria_version)} · Checked ${escapeHtml(formatDateIST(res.checked_at, true))}</span>
        <div class="flex items-center gap-3 flex-wrap">
          ${res.overall === "INSUFFICIENT_INFORMATION" ? `<a class="text-xs fw-600" href="/student/profile">Complete academic profile →</a>` : ""}
          <button type="button" class="ep-breakdown-toggle" data-toggle-breakdown="${escapeHtml(drive.id)}" aria-expanded="${isOpen ? "true" : "false"}">
            <i data-lucide="${isOpen ? "chevron-up" : "chevron-down"}"></i>
            <span>${isOpen ? "Hide breakdown" : `View criterion breakdown (${criteria.length})`}</span>
          </button>
        </div>
      </div>
      ${isOpen ? `
        <div class="ep-table-wrap">
          <table class="ep-table">
            <thead>
              <tr>
                <th>Criterion</th>
                <th>Rule Required</th>
                <th>Type</th>
                <th>Your Value</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              ${criteria.map((c) => `
                <tr>
                  <td class="fw-600">${escapeHtml(formatCriterionName(c.type))}</td>
                  <td class="ep-mono">${escapeHtml(formatVal(c.required))}</td>
                  <td>${c.mandatory ? badge("Mandatory", "info") : badge("Advisory", "neutral")}</td>
                  <td class="ep-mono">${escapeHtml(formatVal(c.student_value))}</td>
                  <td>${statusBadge(c.status)}</td>
                </tr>`).join("")}
            </tbody>
          </table>
        </div>` : ""}
      <div class="ep-disclaimer">${escapeHtml(disclaimer)}</div>
    </div>`;
}

function renderDriveCard(drive) {
  const deadlinePassed = new Date() > new Date(drive.application_deadline);
  const canApplyStatus = drive.status === "PUBLISHED" || drive.status === "REGISTRATION_OPEN";
  const res = activeResults[drive.id] || null;
  const effectiveOverall = getEffectiveOverall(drive);
  const pill = overallPillInfo(effectiveOverall);
  const busy = busyDriveAction[drive.id] || "";

  let actionControl = "";
  if (drive.applied) {
    actionControl = `<span class="ep-pill pass"><i data-lucide="check-circle-2" style="width:13px;height:13px;"></i> Applied</span>`;
  } else if (!canApplyStatus || deadlinePassed) {
    actionControl = `<span class="ep-lock-label"><i data-lucide="lock"></i> ${deadlinePassed ? "Deadline passed" : "Registration closed"}</span>`;
  } else if (effectiveOverall === "NOT_ELIGIBLE") {
    actionControl = `<span class="ep-lock-label"><i data-lucide="lock"></i> Locked by rule</span>`;
  } else if (effectiveOverall === "INSUFFICIENT_INFORMATION") {
    actionControl = `<a href="/student/profile" class="btn btn-secondary btn-sm">Complete profile</a>`;
  } else {
    actionControl = `
      <button type="button" class="btn btn-primary btn-sm" data-apply-drive="${escapeHtml(drive.id)}" ${busy ? "disabled" : ""}>
        ${busy === "apply" ? "Applying..." : "Apply to drive"}
      </button>`;
  }

  return `
    <article class="ep-drive-card" data-drive-card="${escapeHtml(drive.id)}">
      <div class="ep-drive-top">
        <div style="min-width:0;flex:1;">
          <div class="ep-drive-title-row">
            <h3 class="ep-drive-title">${escapeHtml(drive.title)}</h3>
            <span class="ep-pill ${pill.cls}">${escapeHtml(pill.text)}</span>
            ${demoBadge(drive.is_demo)}
          </div>
          <p class="ep-drive-meta">
            <strong>${escapeHtml(drive.company_name)}</strong> · ${escapeHtml(drive.job_role_title)} · Drive: ${escapeHtml(formatDateIST(drive.drive_date))} · Deadline: ${escapeHtml(formatDateIST(drive.application_deadline, true))}
          </p>
        </div>
        <div class="ep-drive-actions">
          <button type="button" class="btn btn-secondary btn-sm" data-check-drive="${escapeHtml(drive.id)}" ${busy ? "disabled" : ""}>
            <i data-lucide="check-square"></i>
            <span>${busy === "check" ? "Checking..." : "Check eligibility"}</span>
          </button>
          ${actionControl}
        </div>
      </div>

      ${drive.description ? `<p class="ep-drive-desc">${escapeHtml(drive.description)}</p>` : ""}

      ${res ? `
        ${renderCriterionChips(res.criteria || [])}
        ${renderBreakdown(drive, res)}
      ` : (drive.last_eligibility ? `
        <div class="ep-drive-meta">
          Last evaluated (v${escapeHtml(drive.last_eligibility.criteria_version)}) on ${escapeHtml(formatDateIST(drive.last_eligibility.checked_at, true))} — click <strong>Check eligibility</strong> to view the full criterion breakdown.
        </div>
      ` : `
        <div class="ep-drive-meta">
          ${Array.isArray(drive.criteria) ? `${drive.criteria.length} placement rule(s) configured` : "Rule-based check"} · Click <strong>Check eligibility</strong> to run deterministic verification against your profile.
        </div>
      `)}
    </article>`;
}

function renderPrivacyColumn() {
  const sharedCount = permissions.filter((p) => p.granted).length;
  const academicShared = isAcademicShared();

  return `
    <section class="ep-card" aria-labelledby="ep-privacy-heading">
      <div class="ep-card-head">
        <div style="min-width:0;flex:1;">
          <h2 id="ep-privacy-heading" class="ep-card-title">Student privacy controls</h2>
          <p class="ep-card-sub">
            ${escapeHtml(permissions.length)} granular toggles. Unshared items show as "Not shared" to TPO &amp; Faculty.
          </p>
        </div>
        <span class="ep-privacy-summary">${escapeHtml(sharedCount)}/${escapeHtml(permissions.length)} shared</span>
      </div>

      ${!academicShared ? `
        <div class="ep-notice warn mb-3">
          <i data-lucide="alert-triangle"></i>
          <span><strong>Academic Marks</strong> sharing is currently OFF. Enable it below to apply to placement drives so your TPO can verify eligibility.</span>
        </div>` : ""}

      <div class="ep-privacy-list">
        ${permissions.length ? permissions.map((p, idx) => {
          const isBusy = Boolean(busyPermToggle[p.permission_type]);
          const isAcademic = p.permission_type === "ACADEMIC";
          const tsText = p.granted && p.granted_at
            ? `Shared since ${formatDateIST(p.granted_at, true)}`
            : (!p.granted && p.revoked_at ? `Revoked ${formatDateIST(p.revoked_at, true)}` : "Default setting");
          return `
            <div class="ep-privacy-row">
              <div class="ep-privacy-left">
                <span class="ep-privacy-num">${idx + 1}</span>
                <div class="ep-privacy-body">
                  <div class="ep-privacy-label-row">
                    <span class="ep-privacy-label">${escapeHtml(p.label)}</span>
                    ${isAcademic ? `<span class="ep-pill info">Drive apply</span>` : ""}
                  </div>
                  <p class="ep-privacy-desc">${escapeHtml(p.description)}</p>
                  <div class="ep-privacy-ts">${escapeHtml(tsText)}</div>
                  ${isAcademic && !p.granted ? `<div class="ep-privacy-warn">Turn ON to apply to open placement drives.</div>` : ""}
                </div>
              </div>
              <div class="ep-privacy-control">
                <label class="ep-switch" aria-label="Toggle ${escapeHtml(p.label)}">
                  <input type="checkbox" data-perm="${escapeHtml(p.permission_type)}" ${p.granted ? "checked" : ""} ${isBusy ? "disabled" : ""} />
                  <span class="ep-switch-slider"></span>
                </label>
                <span class="ep-privacy-state ${p.granted ? "on" : ""}">${p.granted ? "Shared" : "Not shared"}</span>
              </div>
            </div>`;
        }).join("") : `<p class="ep-card-sub" style="padding:0.75rem 0;">No privacy settings returned by the server.</p>`}
      </div>
    </section>

    ${aiDisclosure ? `
      <div class="ep-notice neutral">
        <i data-lucide="sparkles"></i>
        <span><strong>AI Data Disclosure:</strong> ${escapeHtml(aiDisclosure)}</span>
      </div>` : ""}

    <section class="ep-card" aria-labelledby="ep-history-heading">
      <div class="ep-card-head" style="margin-bottom:0.75rem;">
        <div>
          <h2 id="ep-history-heading" class="ep-card-title">Who viewed my data</h2>
          <p class="ep-card-sub">Audit log of TPO and faculty access to your detailed records.</p>
        </div>
        <span class="ep-pill neutral">${escapeHtml(accessHistory.length)}</span>
      </div>
      ${accessHistory.length ? `
        <div class="ep-history-wrap">
          <table class="ep-history-table">
            <thead>
              <tr>
                <th>Viewer</th>
                <th>Role</th>
                <th>Category</th>
                <th>Time (IST)</th>
              </tr>
            </thead>
            <tbody>
              ${accessHistory.slice(0, 12).map((h) => `
                <tr>
                  <td class="fw-600">${escapeHtml(h.viewer_name)}</td>
                  <td>${badge(h.viewer_role, "info")}</td>
                  <td>${badge(h.category, "neutral")}</td>
                  <td class="ep-mono text-xs">${escapeHtml(formatDateIST(h.timestamp, true))}</td>
                </tr>`).join("")}
            </tbody>
          </table>
        </div>` : `<p class="ep-card-sub" style="margin:0;">No institutional viewer has accessed your detailed record yet.</p>`}
    </section>
  `;
}

function render() {
  const hasDemo = drives.some((d) => d.is_demo);
  const filteredDrives = drives.filter(driveMatchesFilter);
  const openCount = drives.filter((d) => {
    const deadlinePassed = new Date() > new Date(d.application_deadline);
    return (d.status === "PUBLISHED" || d.status === "REGISTRATION_OPEN") && !deadlinePassed;
  }).length;
  const eligibleCount = drives.filter((d) => {
    const ov = getEffectiveOverall(d);
    return ov === "ELIGIBLE" || ov === "CONDITIONALLY_ELIGIBLE";
  }).length;
  const appliedCount = drives.filter((d) => d.applied).length;

  root.innerHTML = `
    <div class="ep-page">
      <div class="ep-header">
        <div>
          <h1 class="ep-header-title">Drive Eligibility Checker &amp; Privacy Settings</h1>
          <p class="ep-header-subtitle">
            Deterministic rule-based evaluation (AI never decides eligibility) paired with your institutional data sharing controls.
          </p>
        </div>
        <div class="ep-header-actions">
          <a href="/student/profile" class="btn btn-secondary btn-sm">
            <i data-lucide="user-circle"></i> Update profile
          </a>
          <a href="/student/privacy" class="btn btn-ghost btn-sm">
            <i data-lucide="lock"></i> Standalone privacy view
          </a>
        </div>
      </div>

      <div class="ep-grid">
        <div class="ep-col-stack">
          <section class="ep-card" aria-labelledby="ep-checker-heading">
            <div class="ep-card-head" style="margin-bottom:0.75rem;">
              <div style="min-width:0;flex:1;">
                <div class="flex items-center gap-2 flex-wrap">
                  <h2 id="ep-checker-heading" class="ep-card-title">Company Eligibility Checker</h2>
                  ${demoBadge(hasDemo)}
                </div>
                <p class="ep-card-sub">
                  Evaluates drive cutoffs against your verified profile. Branch aliases and 12th-or-Diploma rules are applied automatically.
                </p>
                ${renderProfileStrip()}
              </div>
            </div>

            <div class="ep-notice">
              <i data-lucide="shield-check"></i>
              <span>Final eligibility is subject to official company and college verification. To apply, <strong>Academic Marks</strong> sharing must be enabled in the privacy panel.</span>
            </div>

            <div class="ep-filter-row">
              <div class="ep-filter-pills" role="group" aria-label="Filter drives">
                <button type="button" class="ep-filter-btn ${activeFilter === "ALL" ? "active" : ""}" aria-pressed="${activeFilter === "ALL"}" data-filter="ALL">All (${drives.length})</button>
                <button type="button" class="ep-filter-btn ${activeFilter === "OPEN" ? "active" : ""}" aria-pressed="${activeFilter === "OPEN"}" data-filter="OPEN">Open (${openCount})</button>
                <button type="button" class="ep-filter-btn ${activeFilter === "ELIGIBLE" ? "active" : ""}" aria-pressed="${activeFilter === "ELIGIBLE"}" data-filter="ELIGIBLE">Eligible (${eligibleCount})</button>
                <button type="button" class="ep-filter-btn ${activeFilter === "APPLIED" ? "active" : ""}" aria-pressed="${activeFilter === "APPLIED"}" data-filter="APPLIED">Applied (${appliedCount})</button>
              </div>
            </div>

            <div class="ep-drives-list" id="drives-list">
              ${filteredDrives.length ? filteredDrives.map(renderDriveCard).join("") : `<div id="drives-empty"></div>`}
            </div>
          </section>

          <section class="ep-card" aria-labelledby="ep-apps-heading">
            <div class="ep-card-head" style="margin-bottom:0.75rem;">
              <div>
                <h2 id="ep-apps-heading" class="ep-card-title">My Applications (${escapeHtml(applications.length)})</h2>
                <p class="ep-card-sub">Track placement drives you have applied to and their current status.</p>
              </div>
            </div>
            ${applications.length ? `
              <div class="ep-table-wrap" style="border:1px solid var(--ep-border);border-radius:10px;">
                <table class="ep-table">
                  <thead>
                    <tr>
                      <th>Drive</th>
                      <th>Company</th>
                      <th>Role</th>
                      <th>Application</th>
                      <th>Drive Status</th>
                      <th>Applied (IST)</th>
                    </tr>
                  </thead>
                  <tbody>
                    ${applications.map((a) => `
                      <tr>
                        <td class="fw-600">${escapeHtml(a.drive_title)}</td>
                        <td>${escapeHtml(a.company_name)}</td>
                        <td>${escapeHtml(a.job_role_title)}</td>
                        <td>${statusBadge(a.application_status)}</td>
                        <td>${statusBadge(a.drive_status)}</td>
                        <td class="ep-mono text-xs">${escapeHtml(formatDateIST(a.applied_at, true))}</td>
                      </tr>`).join("")}
                  </tbody>
                </table>
              </div>` : `<p class="ep-card-sub" style="margin:0;">You have not applied to any placement drives yet.</p>`}
          </section>
        </div>

        <div class="ep-col-stack">
          ${renderPrivacyColumn()}
        </div>
      </div>
    </div>`;

  if (!filteredDrives.length) {
    const emptyEl = root.querySelector("#drives-empty");
    if (emptyEl) {
      if (!drives.length) {
        showEmpty(
          emptyEl,
          "No placement drives published",
          "Check back once your TPO publishes upcoming recruitment drives."
        );
      } else {
        showEmpty(
          emptyEl,
          "No drives match this filter",
          "Try switching back to All drives to inspect every published opportunity."
        );
      }
    }
  }

  bindEvents();
  renderIcons();
}

function bindEvents() {
  root.querySelectorAll("[data-filter]").forEach((btn) => {
    btn.addEventListener("click", () => {
      activeFilter = btn.dataset.filter || "ALL";
      render();
    });
  });

  root.querySelectorAll("[data-toggle-breakdown]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const id = btn.dataset.toggleBreakdown;
      expandedBreakdowns[id] = !expandedBreakdowns[id];
      render();
    });
  });

  root.querySelectorAll("[data-check-drive]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const id = btn.dataset.checkDrive;
      if (busyDriveAction[id]) return;
      busyDriveAction[id] = "check";
      render();
      try {
        const res = await apiRequest(`/drives/${encodeURIComponent(id)}/check-eligibility/`, { method: "POST" });
        activeResults[id] = res.data;
        expandedBreakdowns[id] = true;
        showToast(`Eligibility checked: ${String(res.data?.overall || "").replace(/_/g, " ")}`, "info");
      } catch (err) {
        showToast(err.message || "Could not check eligibility.", "error");
      } finally {
        delete busyDriveAction[id];
        render();
      }
    });
  });

  root.querySelectorAll("[data-apply-drive]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const id = btn.dataset.applyDrive;
      if (busyDriveAction[id]) return;
      busyDriveAction[id] = "apply";
      render();
      try {
        const res = await apiRequest(`/drives/${encodeURIComponent(id)}/apply/`, { method: "POST" });
        showToast(res.message || "Applied successfully!", "success");
        await refreshDrivesAndApps();
      } catch (err) {
        if (err.errors?.privacy_required === "ACADEMIC") {
          showToast("Enable Academic Marks sharing in the privacy panel to apply.", "warning");
        } else {
          if (err.errors?.criteria) {
            activeResults[id] = {
              overall: err.errors.overall || "NOT_ELIGIBLE",
              criteria: err.errors.criteria,
              criteria_version: drives.find((d) => d.id === id)?.criteria_version || 1,
              checked_at: new Date().toISOString(),
              disclaimer: "Final eligibility is subject to official company and college verification.",
            };
            expandedBreakdowns[id] = true;
          }
          showToast(err.message || "Could not apply to drive.", "error");
        }
      } finally {
        delete busyDriveAction[id];
        render();
      }
    });
  });

  root.querySelectorAll("[data-perm]").forEach((input) => {
    input.addEventListener("change", async () => {
      const cat = input.dataset.perm;
      const granted = input.checked;
      const target = permissions.find((p) => p.permission_type === cat);
      const prev = target ? target.granted : !granted;

      if (target) target.granted = granted;
      busyPermToggle[cat] = true;
      render();

      try {
        const res = await apiRequest("/privacy/permissions/", {
          method: "PATCH",
          body: { permission_type: cat, granted },
        });
        permissions = res.data?.permissions || permissions;
        aiDisclosure = res.data?.ai_disclosure || aiDisclosure;
        showToast(`${cat} sharing turned ${granted ? "ON" : "OFF"}.`, "success");
      } catch (err) {
        if (target) target.granted = prev;
        showToast(err.message || "Could not update privacy setting.", "error");
      } finally {
        delete busyPermToggle[cat];
        render();
      }
    });
  });
}

initProtectedPage({
  roles: ["STUDENT"],
  title: "Drive Eligibility & Privacy",
  onReady: loadAll,
});
