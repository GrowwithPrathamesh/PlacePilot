import { apiRequest } from "/js/api.js";
import { initProtectedPage } from "/js/app.js";
import {
  aiDisclaimerBanner,
  badge,
  escapeHtml,
  formatDateIST,
  openAiFlagModal,
  renderIcons,
  showError,
  showLoading,
  statusBadge,
} from "/js/components.js";
import { APP_CONFIG } from "/js/config.js";
import { showToast } from "/js/notifications.js";

const root = document.getElementById("page-root");
let currentResume = null;

async function loadResume() {
  showLoading(root, "Loading resume status...");
  try {
    const res = await apiRequest("/students/resume/report/");
    currentResume = res.data.resume || null;
    render();
  } catch (err) {
    showError(root, err.message, loadResume);
  }
}

function renderReport(resume) {
  const report = resume.ai_report;
  if (!report) {
    if (resume.extracted_text_length < 200 || resume.status === "FAILED") {
      return `
        <div class="banner banner-warning mt-4">
          <i data-lucide="alert-triangle"></i>
          <span>This PDF appears to be scanned or contains fewer than 200 readable characters. OCR is planned for a future release — please upload a text-based PDF.</span>
        </div>`;
    }
    return `
      <div class="card mt-4">
        <div class="flex items-center justify-between flex-wrap gap-3">
          <div>
            <h3>Ready for AI Analysis</h3>
            <p class="text-sm text-muted">Extracted ${resume.extracted_text_length.toLocaleString()} characters from your PDF. Phone number, email, and address are removed before sending to the AI provider.</p>
          </div>
          <button type="button" class="btn btn-primary" id="analyze-btn"><i data-lucide="sparkles"></i> Analyze with AI</button>
        </div>
      </div>`;
  }

  const meta = report._meta || {};
  const skills = Array.isArray(report.technical_skills) ? report.technical_skills : [];
  const edu = Array.isArray(report.education) ? report.education : [];
  const projects = Array.isArray(report.projects) ? report.projects : [];
  const certs = Array.isArray(report.certifications) ? report.certifications : [];
  const strengths = Array.isArray(report.strengths) ? report.strengths : [];
  const missing = Array.isArray(report.missing_information) ? report.missing_information : [];
  const suggestions = Array.isArray(report.suggestions) ? report.suggestions : [];
  const relevance = report.role_relevance_score;

  return `
    <div class="mt-4">${aiDisclaimerBanner(meta.source || "ai")}</div>

    <div class="grid grid-3 mt-4">
      <div class="card kpi-card">
        <div class="kpi-label">Role Relevance</div>
        <div class="kpi-value">${relevance !== undefined && relevance !== null ? `${Math.round(Number(relevance))}%` : "—"}</div>
        <div class="kpi-sub">Compared with your target job role</div>
      </div>
      <div class="card kpi-card">
        <div class="kpi-label">Detected Skills</div>
        <div class="kpi-value">${skills.length}</div>
        <div class="kpi-sub">Review below before saving</div>
      </div>
      <div class="card kpi-card">
        <div class="kpi-label">Resume Status</div>
        <div class="mt-2">${statusBadge(resume.status)}</div>
        <div class="kpi-sub mt-2">${resume.extracted_text_length.toLocaleString()} chars extracted</div>
      </div>
    </div>

    <div class="card mt-4">
      <div class="flex items-center justify-between flex-wrap gap-3 mb-4">
        <div>
          <h3>Confirm Extracted Skills</h3>
          <p class="text-sm text-muted">Only checked skills are added to your profile as unverified self-ratings (level capped at 2 until verified by quiz).</p>
        </div>
        <div class="flex gap-2 flex-wrap">
          <button type="button" class="btn btn-secondary btn-sm" id="reanalyze-btn"><i data-lucide="refresh-cw"></i> Re-analyze</button>
          <button type="button" class="btn btn-ghost btn-sm" id="flag-resume-btn"><i data-lucide="flag"></i> Report incorrect feedback</button>
        </div>
      </div>
      ${skills.length ? `
        <form id="confirm-skills-form">
          <div class="grid grid-3 gap-2 mb-4">
            ${skills.map((sk, idx) => `
              <label class="card-flat flex items-center gap-2" style="padding:10px 12px;cursor:pointer;">
                <input type="checkbox" name="skill" value="${escapeHtml(sk)}" ${idx < skills.length ? "checked" : ""} />
                <span class="text-sm fw-600">${escapeHtml(sk)}</span>
              </label>`).join("")}
          </div>
          <div class="flex justify-end gap-2">
            <button type="button" class="btn btn-secondary btn-sm" id="toggle-all-skills">Toggle all</button>
            <button type="submit" class="btn btn-primary btn-sm">Confirm & Save to Profile</button>
          </div>
        </form>` : `<p class="text-sm text-muted">No technical skills were extracted from this PDF.</p>`}
    </div>

    <div class="grid grid-2 mt-4">
      <div class="card">
        <h3 class="mb-3">Strengths</h3>
        ${strengths.length ? `<ul class="text-sm" style="padding-left:18px;display:flex;flex-direction:column;gap:6px;">${strengths.map((s) => `<li>${escapeHtml(s)}</li>`).join("")}</ul>` : `<p class="text-sm text-muted">None listed.</p>`}
        <h3 class="mt-6 mb-3">Missing Information</h3>
        ${missing.length ? `<ul class="text-sm" style="padding-left:18px;display:flex;flex-direction:column;gap:6px;">${missing.map((s) => `<li>${escapeHtml(s)}</li>`).join("")}</ul>` : `<p class="text-sm text-muted">No critical sections flagged as missing.</p>`}
      </div>
      <div class="card">
        <h3 class="mb-3">Improvement Suggestions</h3>
        ${suggestions.length ? `<ul class="text-sm" style="padding-left:18px;display:flex;flex-direction:column;gap:6px;">${suggestions.map((s) => `<li>${escapeHtml(s)}</li>`).join("")}</ul>` : `<p class="text-sm text-muted">No suggestions returned.</p>`}
      </div>
    </div>

    <div class="grid grid-2 mt-4">
      <div class="card">
        <h3 class="mb-3">Extracted Education</h3>
        ${edu.length ? edu.map((e) => `
          <div class="card-flat mb-2" style="padding:12px;">
            <div class="fw-600 text-sm">${escapeHtml(e.degree || "Degree")}</div>
            <div class="text-xs text-muted">${escapeHtml(e.institute || "")} ${e.year ? `· ${escapeHtml(e.year)}` : ""} ${e.score ? `· ${escapeHtml(e.score)}` : ""}</div>
          </div>`).join("") : `<p class="text-sm text-muted">No education entries extracted.</p>`}
        ${certs.length ? `
          <h4 class="mt-4 mb-2">Certifications</h4>
          <div class="flex flex-wrap gap-2">${certs.map((c) => badge(c, "info")).join("")}</div>` : ""}
      </div>
      <div class="card">
        <h3 class="mb-3">Extracted Projects</h3>
        ${projects.length ? projects.map((p) => `
          <div class="card-flat mb-2" style="padding:12px;">
            <div class="fw-600 text-sm">${escapeHtml(p.name || "Project")}</div>
            <p class="text-xs mt-1">${escapeHtml(p.summary || "")}</p>
            ${Array.isArray(p.technologies) && p.technologies.length ? `<div class="flex flex-wrap gap-1 mt-2">${p.technologies.map((t) => badge(t, "neutral")).join("")}</div>` : ""}
          </div>`).join("") : `<p class="text-sm text-muted">No projects extracted.</p>`}
      </div>
    </div>`;
}

function render() {
  root.innerHTML = `
    <div class="page-header">
      <div>
        <h1>Resume Analysis</h1>
        <p>Upload a text-based PDF resume (max 5 MB, 3 pages). Contact details are scrubbed before AI review.</p>
      </div>
      ${currentResume ? `<a class="btn btn-secondary btn-sm" href="${escapeHtml(APP_CONFIG.API_BASE)}/students/resume/${encodeURIComponent(currentResume.id)}/download/"><i data-lucide="download"></i> Download PDF</a>` : ""}
    </div>

    <div class="banner banner-info mb-4">
      <i data-lucide="shield"></i>
      <span>Your profile is never modified automatically. Phone, email, and address are removed from extracted text before sending to the AI provider.</span>
    </div>

    <div class="card">
      <ol class="text-sm text-muted" style="margin:0 0 14px 18px; line-height:1.7;">
        <li><strong>Choose file</strong> — your resume as a text-based PDF (not a photo/scan), max 5 MB, up to 3 pages.</li>
        <li>Click <strong>Upload Resume</strong>, then click <strong>Analyze Resume</strong>.</li>
        <li>Review the skills, projects and suggestions found. Nothing is saved to your profile until you confirm.</li>
      </ol>
      <form id="upload-form">
        <div class="form-group">
          <label class="form-label" for="resume-file">Upload Resume (PDF only, max 5 MB)</label>
          <input type="file" id="resume-file" name="resume" accept=".pdf,application/pdf" class="form-control" required />
          <div class="form-hint">Scanned image PDFs cannot be parsed yet (OCR is planned for a future release).</div>
        </div>
        <div class="flex items-center justify-between flex-wrap gap-3">
          <div class="text-xs text-muted">
            ${currentResume ? `Current file: <strong>${escapeHtml(currentResume.original_name)}</strong> (${Math.round((currentResume.size_bytes || 0) / 1024)} KB · uploaded ${formatDateIST(currentResume.created_at, true)})` : "No resume uploaded yet."}
          </div>
          <button type="submit" class="btn btn-primary btn-sm"><i data-lucide="upload"></i> Upload Resume</button>
        </div>
      </form>
    </div>

    <div id="resume-report-slot">${currentResume ? renderReport(currentResume) : ""}</div>`;

  root.querySelector("#upload-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const fileInput = root.querySelector("#resume-file");
    const file = fileInput.files?.[0];
    if (!file) return;
    if (!file.name.toLowerCase().endsWith(".pdf")) {
      showToast("Only PDF files are accepted.", "error");
      return;
    }
    if (file.size > 5 * 1024 * 1024) {
      showToast("File must be 5 MB or smaller.", "error");
      return;
    }
    const fd = new FormData();
    fd.append("resume", file);
    showLoading(root, "Uploading and extracting text from PDF...");
    try {
      const res = await apiRequest("/students/resume/upload/", { method: "POST", body: fd, isForm: true });
      if (res.data.error_code === "SCANNED_OR_EMPTY") {
        showToast("Scanned or empty PDF detected — AI analysis was skipped.", "warning");
      } else {
        showToast(res.message || "Resume uploaded.", "success");
      }
      await loadResume();
    } catch (err) {
      showToast(err.message || "Upload failed.", "error");
      render();
    }
  });

  const runAnalysis = async () => {
    const slot = root.querySelector("#resume-report-slot");
    showLoading(slot, "Analyzing your resume... this can take up to 30 seconds.");
    try {
      const res = await apiRequest("/students/resume/analyze/", { method: "POST" });
      showToast(res.message || "Analysis complete.", "success");
      await loadResume();
    } catch (err) {
      showError(slot, err.message, runAnalysis);
    }
  };

  root.querySelector("#analyze-btn")?.addEventListener("click", runAnalysis);
  root.querySelector("#reanalyze-btn")?.addEventListener("click", runAnalysis);
  root.querySelector("#flag-resume-btn")?.addEventListener("click", () => openAiFlagModal("resume_analysis", currentResume?.id));

  const toggleBtn = root.querySelector("#toggle-all-skills");
  toggleBtn?.addEventListener("click", () => {
    const boxes = [...root.querySelectorAll('input[name="skill"]')];
    const allChecked = boxes.every((b) => b.checked);
    boxes.forEach((b) => { b.checked = !allChecked; });
  });

  root.querySelector("#confirm-skills-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const selected = [...root.querySelectorAll('input[name="skill"]:checked')].map((el) => el.value);
    if (!selected.length) {
      showToast("Select at least one skill to confirm.", "warning");
      return;
    }
    try {
      const res = await apiRequest("/students/resume/confirm/", { method: "POST", body: { selected_skills: selected } });
      showToast(res.message || "Selected skills saved to profile.", "success");
      await loadResume();
    } catch (err) {
      showToast(err.message || "Could not confirm skills.", "error");
    }
  });

  renderIcons();
}

initProtectedPage({ roles: ["STUDENT"], title: "Resume Analysis", onReady: loadResume });
