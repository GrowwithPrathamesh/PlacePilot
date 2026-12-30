import { apiRequest } from "/js/api.js";
import { initProtectedPage } from "/js/app.js";
import { renderLineChart } from "/js/charts.js";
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
import { showToast } from "/js/notifications.js";

const root = document.getElementById("page-root");
const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition || null;

let sessions = [];
let companies = [];
let activeSession = null;
let currentQuestion = null;
let lastEval = null;
let questionStartTime = Date.now();
let recognition = null;
let isListening = false;
let viewMode = "home"; // home | interview | report

async function loadHome() {
  showLoading(root, "Loading mock interviews...");
  try {
    const [sessRes, compRes] = await Promise.all([
      apiRequest("/interviews/"),
      apiRequest("/companies/").catch(() => ({ data: { results: [] } })),
    ]);
    sessions = sessRes.data.results || [];
    companies = compRes.data.results || [];
    viewMode = "home";
    renderHome();
  } catch (err) {
    showError(root, err.message, loadHome);
  }
}

function stopSpeech() {
  if (recognition && isListening) {
    try { recognition.stop(); } catch (_) {}
  }
  isListening = false;
}

function renderHome() {
  stopSpeech();
  const completed = sessions.filter((s) => s.status === "COMPLETED" && s.overall_score !== null).reverse();

  root.innerHTML = `
    <div class="page-header">
      <div>
        <h1>AI Mock Interviews</h1>
        <p>Structured rubric-scored practice for Technical, HR, and Aptitude rounds. Spoken confidence/accent is never scored from text.</p>
      </div>
    </div>

    <div class="card mb-4">
      <h3 style="margin-bottom:6px;">How mock interviews work</h3>
      <ol class="text-sm text-muted" style="margin:0 0 0 18px;line-height:1.7;">
        <li>First choose your <strong>target role</strong> in <a href="/student/profile">Profile → Career</a> (questions are made for that role).</li>
        <li>Pick the type (Technical / HR / Aptitude), difficulty and number of questions, then click Start.</li>
        <li>Answer one question at a time in your own words. After each answer you get a score and feedback.</li>
        <li>At the end you get a full report, and your interview score feeds your readiness score.</li>
      </ol>
    </div>

    <div class="grid grid-2 mb-6">
      <div class="card">
        <h3 class="mb-3">Start a New Mock Interview</h3>
        <form id="start-int-form" class="flex-col gap-3">
          <div class="grid grid-2 gap-3">
            <div class="form-group">
              <label class="form-label" for="int-type">Interview Type</label>
              <select class="form-control" id="int-type" name="interview_type">
                <option value="TECHNICAL">Technical</option>
                <option value="HR">HR / Behavioral</option>
                <option value="APTITUDE">Aptitude / Reasoning</option>
              </select>
            </div>
            <div class="form-group">
              <label class="form-label" for="int-diff">Difficulty</label>
              <select class="form-control" id="int-diff" name="difficulty">
                <option value="EASY">Easy</option>
                <option value="MEDIUM" selected>Medium</option>
                <option value="HARD">Hard</option>
              </select>
            </div>
          </div>
          <div class="grid grid-2 gap-3">
            <div class="form-group">
              <label class="form-label" for="int-count">Number of Questions</label>
              <select class="form-control" id="int-count" name="planned_questions">
                <option value="3">3 questions (Quick)</option>
                <option value="5" selected>5 questions</option>
                <option value="7">7 questions</option>
                <option value="10">10 questions</option>
              </select>
            </div>
            <div class="form-group">
              <label class="form-label" for="int-company">Company Focus (Optional)</label>
              <select class="form-control" id="int-company" name="company_id">
                <option value="">General Campus Placement</option>
                ${companies.map((c) => `<option value="${escapeHtml(c.id)}">${escapeHtml(c.name)}</option>`).join("")}
              </select>
            </div>
          </div>
          ${SpeechRecognition ? `
            <label class="flex items-center gap-2 text-sm" style="cursor:pointer;">
              <input type="checkbox" id="int-voice-mode" name="voice_mode" />
              <span>Enable optional browser Speech-to-Text dictation (voice transcript sent as text)</span>
            </label>` : `<p class="text-xs text-muted">Voice dictation is not supported in this browser; text mode is active.</p>`}
          <button type="submit" class="btn btn-primary mt-2"><i data-lucide="play"></i> Start Mock Interview</button>
        </form>
      </div>

      <div class="card">
        <h3 class="mb-3">Score Trend (Completed Sessions)</h3>
        ${completed.length ? `<div class="chart-box" style="height:240px;"><canvas id="int-history-chart"></canvas></div>` : `<div class="state-box"><p class="text-sm text-muted">Complete your first mock interview to see score progression over time.</p></div>`}
      </div>
    </div>

    <div class="card">
      <h3 class="mb-3">Interview History</h3>
      ${sessions.length ? `
        <div class="table-wrap">
          <table>
            <thead><tr><th>Type</th><th>Difficulty</th><th>Role / Company</th><th>Status</th><th>Score</th><th>Date</th><th>Action</th></tr></thead>
            <tbody>
              ${sessions.map((s) => `
                <tr>
                  <td class="fw-600">${escapeHtml(s.interview_type)}</td>
                  <td>${badge(s.difficulty, "neutral")}</td>
                  <td>${escapeHtml(s.company_name || s.job_role_title || "General")}</td>
                  <td>${statusBadge(s.status)}</td>
                  <td class="mono fw-700">${s.overall_score !== null ? `${s.overall_score}/100` : "—"}</td>
                  <td class="text-xs text-muted">${formatDateIST(s.started_at, true)}</td>
                  <td><button type="button" class="btn btn-secondary btn-sm" data-open-session="${escapeHtml(s.id)}">${s.status === "IN_PROGRESS" ? "Resume" : "View Report"}</button></td>
                </tr>`).join("")}
            </tbody>
          </table>
        </div>` : `<p class="text-sm text-muted">No mock interviews taken yet.</p>`}
    </div>`;

  if (completed.length) {
    renderLineChart("int-history-chart", {
      labels: completed.map((s, i) => `#${i + 1} ${s.interview_type.slice(0, 4)}`),
      label: "Score",
      values: completed.map((s) => s.overall_score),
    });
  }

  root.querySelector("#start-int-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    const voiceEnabled = Boolean(root.querySelector("#int-voice-mode")?.checked);
    const payload = {
      interview_type: fd.get("interview_type"),
      difficulty: fd.get("difficulty"),
      planned_questions: Number(fd.get("planned_questions")),
      company_id: fd.get("company_id") || null,
      mode: voiceEnabled ? "VOICE" : "TEXT",
    };
    showLoading(root, "Starting interview session and generating first question...");
    try {
      const res = await apiRequest("/interviews/start/", { method: "POST", body: payload });
      activeSession = res.data.session;
      currentQuestion = res.data.current_question;
      lastEval = null;
      questionStartTime = Date.now();
      viewMode = "interview";
      renderInterview();
    } catch (err) {
      showError(root, err.message, loadHome);
    }
  });

  root.querySelectorAll("[data-open-session]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const sid = btn.dataset.openSession;
      showLoading(root, "Loading session...");
      try {
        const res = await apiRequest(`/interviews/${encodeURIComponent(sid)}/report/`);
        activeSession = res.data.session;
        if (activeSession.status === "IN_PROGRESS") {
          const unanswered = (activeSession.questions || []).find((q) => !q.response);
          currentQuestion = unanswered || null;
          lastEval = null;
          questionStartTime = Date.now();
          viewMode = "interview";
          renderInterview();
        } else {
          viewMode = "report";
          renderReport();
        }
      } catch (err) {
        showError(root, err.message, loadHome);
      }
    });
  });

  renderIcons();
}

function renderInterview() {
  stopSpeech();
  const s = activeSession;
  const q = currentQuestion;
  const voiceAllowed = Boolean(SpeechRecognition);

  root.innerHTML = `
    <div class="page-header">
      <div>
        <div class="flex items-center gap-2 flex-wrap">
          <h1>${escapeHtml(s.interview_type)} Mock Interview</h1>
          ${badge(s.difficulty, "info")}
          ${q?.is_follow_up ? badge("Follow-up", "warning") : ""}
        </div>
        <p>${escapeHtml(s.company_name || s.job_role_title || "General Placement")} · Planned: ${s.planned_questions} main question(s)</p>
      </div>
      <div class="flex gap-2">
        <button type="button" class="btn btn-secondary btn-sm" id="int-end-early-btn">End early (Incomplete)</button>
        <button type="button" class="btn btn-ghost btn-sm" id="int-back-btn">Back</button>
      </div>
    </div>

    ${lastEval ? `
      <div class="card mb-4">
        ${aiDisclaimerBanner(lastEval.ai_source || "ai")}
        <div class="flex items-center justify-between flex-wrap gap-2 mt-3 mb-2">
          <h4>Previous Answer Evaluation</h4>
          <span class="mono fw-700" style="font-size:1.25rem;color:var(--primary);">${lastEval.score ?? "—"} / 100</span>
        </div>
        <p class="text-sm">${escapeHtml(lastEval.feedback || "")}</p>
        ${lastEval.components ? `<div class="flex flex-wrap gap-2 mt-2">${Object.entries(lastEval.components).map(([k, v]) => badge(`${k}: ${v}`, "info")).join("")}</div>` : ""}
        ${lastEval.suggested_answer ? `<div class="card-flat mt-3" style="padding:10px 12px;"><div class="text-xs fw-700 text-muted">SUGGESTED APPROACH</div><p class="text-sm mt-1">${escapeHtml(lastEval.suggested_answer)}</p></div>` : ""}
      </div>` : ""}

    ${q ? `
      <div class="card">
        <div class="flex items-center justify-between flex-wrap gap-2 mb-3">
          <span class="badge badge-info">Question ${q.sequence_number} · ${escapeHtml(q.category || "General")}</span>
          <span class="text-xs text-muted">Honesty note: Only text content is evaluated; spoken confidence is never scored.</span>
        </div>
        <h2 class="mb-4" style="line-height:1.45;">${escapeHtml(q.text)}</h2>
        <div class="form-group">
          <div class="flex items-center justify-between mb-1">
            <label class="form-label" for="int-answer">Your Answer</label>
            ${voiceAllowed ? `<button type="button" class="btn btn-secondary btn-sm" id="voice-toggle-btn"><i data-lucide="mic"></i> Start dictation</button>` : ""}
          </div>
          <textarea id="int-answer" class="form-control" rows="6" placeholder="Structure your answer clearly with key concepts and an example..."></textarea>
        </div>
        <div class="flex items-center justify-between flex-wrap gap-2 mt-3">
          <button type="button" class="btn btn-ghost btn-sm" id="int-skip-btn">Skip (counts as 0)</button>
          <button type="button" class="btn btn-primary" id="int-submit-btn"><i data-lucide="send"></i> Submit Answer</button>
        </div>
      </div>` : `
      <div class="card text-center">
        <h3>All planned questions completed!</h3>
        <p class="text-sm text-muted mt-1 mb-4">Finish the session to generate your rubric report and update your Placement Readiness score.</p>
        <button type="button" class="btn btn-primary" id="int-finish-btn">Generate Final Report</button>
      </div>`}`;

  root.querySelector("#int-back-btn")?.addEventListener("click", loadHome);
  root.querySelector("#int-end-early-btn")?.addEventListener("click", async () => {
    try {
      await apiRequest(`/interviews/${encodeURIComponent(s.id)}/complete/`, { method: "POST", body: { early: true } });
      showToast("Session ended as incomplete (excluded from readiness).", "info");
      loadHome();
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  const completeSession = async () => {
    showLoading(root, "Building your interview rubric report...");
    try {
      const res = await apiRequest(`/interviews/${encodeURIComponent(s.id)}/complete/`, { method: "POST", body: { early: false } });
      activeSession = res.data.session;
      viewMode = "report";
      renderReport();
    } catch (err) {
      showError(root, err.message, completeSession);
    }
  };

  root.querySelector("#int-finish-btn")?.addEventListener("click", completeSession);

  const voiceBtn = root.querySelector("#voice-toggle-btn");
  if (voiceBtn && SpeechRecognition) {
    voiceBtn.addEventListener("click", () => {
      if (isListening) {
        stopSpeech();
        voiceBtn.innerHTML = `<i data-lucide="mic"></i> Start dictation`;
        renderIcons();
        return;
      }
      const ta = root.querySelector("#int-answer");
      recognition = new SpeechRecognition();
      recognition.continuous = true;
      recognition.interimResults = false;
      recognition.lang = "en-IN";
      recognition.onresult = (event) => {
        const transcript = [...event.results].slice(event.resultIndex).map((r) => r[0].transcript).join(" ");
        if (ta) ta.value = `${ta.value}${ta.value ? " " : ""}${transcript}`.trim();
      };
      recognition.onend = () => {
        isListening = false;
        voiceBtn.innerHTML = `<i data-lucide="mic"></i> Start dictation`;
        renderIcons();
      };
      recognition.onerror = () => {
        isListening = false;
        showToast("Voice dictation unavailable; please type your answer.", "warning");
      };
      recognition.start();
      isListening = true;
      voiceBtn.innerHTML = `<i data-lucide="square"></i> Stop dictation`;
      renderIcons();
    });
  }

  const submitAnswer = async (skip = false) => {
    const answerText = skip ? "" : (root.querySelector("#int-answer")?.value.trim() || "");
    if (!skip && !answerText) {
      showToast("Please type your answer or click Skip.", "warning");
      return;
    }
    stopSpeech();
    const duration = Math.round((Date.now() - questionStartTime) / 1000);
    showLoading(root, skip ? "Skipping question..." : "Analyzing your answer... this can take up to 30 seconds.");
    try {
      const res = await apiRequest(`/interviews/${encodeURIComponent(s.id)}/answer/`, {
        method: "POST",
        body: { question_id: q.id, answer_text: answerText, duration_seconds: duration, skip },
      });
      lastEval = res.data.evaluation;
      if (res.data.done) {
        currentQuestion = null;
        await completeSession();
      } else {
        currentQuestion = res.data.next_question;
        questionStartTime = Date.now();
        renderInterview();
      }
    } catch (err) {
      showError(root, err.message, () => renderInterview());
    }
  };

  root.querySelector("#int-submit-btn")?.addEventListener("click", () => submitAnswer(false));
  root.querySelector("#int-skip-btn")?.addEventListener("click", () => submitAnswer(true));
  renderIcons();
}

function renderReport() {
  stopSpeech();
  const s = activeSession;
  const rep = s.report;
  const questions = s.questions || [];

  root.innerHTML = `
    <div class="page-header">
      <div>
        <div class="flex items-center gap-2 flex-wrap">
          <h1>Interview Report</h1>
          ${statusBadge(s.status)}
          ${badge(s.interview_type, "info")}
        </div>
        <p>${escapeHtml(s.company_name || s.job_role_title || "General Placement")} · ${formatDateIST(s.completed_at || s.started_at, true)}</p>
      </div>
      <div class="flex gap-2 flex-wrap">
        <button type="button" class="btn btn-ghost btn-sm" id="rep-flag-btn"><i data-lucide="flag"></i> Report incorrect feedback</button>
        <button type="button" class="btn btn-secondary btn-sm" id="rep-back-btn">Back to Interviews</button>
      </div>
    </div>

    ${aiDisclaimerBanner(questions[0]?.response?.ai_source || "ai")}

    <div class="grid grid-3 mt-4">
      <div class="card kpi-card">
        <div class="kpi-label">Overall Score</div>
        <div class="kpi-value">${s.overall_score !== null ? `${s.overall_score}` : "—"}<span class="text-sm text-muted"> /100</span></div>
        <div class="kpi-sub">${s.status === "INCOMPLETE" ? "Excluded from readiness" : "Included in readiness interview avg"}</div>
      </div>
      <div class="card kpi-card" style="grid-column:span 2;">
        <div class="kpi-label mb-2">Rubric Component Averages (${escapeHtml(s.interview_type)})</div>
        ${rep?.scores && Object.keys(rep.scores).length ? `
          <div class="flex flex-wrap gap-3">
            ${Object.entries(rep.scores).map(([k, v]) => `
              <div class="card-flat" style="padding:10px 16px;min-width:120px;">
                <div class="text-xs text-muted" style="text-transform:capitalize;">${escapeHtml(k)}</div>
                <div class="mono fw-700" style="font-size:1.25rem;">${v}</div>
              </div>`).join("")}
          </div>` : `<p class="text-sm text-muted">No completed rubric breakdown available.</p>`}
      </div>
    </div>

    ${rep ? `
      <div class="grid grid-2 mt-4">
        <div class="card">
          <h3 class="mb-2">Strengths</h3>
          ${rep.strengths?.length ? `<ul class="text-sm" style="padding-left:18px;">${rep.strengths.map((x) => `<li>${escapeHtml(x)}</li>`).join("")}</ul>` : `<p class="text-sm text-muted">None highlighted.</p>`}
        </div>
        <div class="card">
          <h3 class="mb-2">Weaknesses & Recommendations</h3>
          ${rep.weaknesses?.length ? `<ul class="text-sm mb-3" style="padding-left:18px;">${rep.weaknesses.map((x) => `<li>${escapeHtml(x)}</li>`).join("")}</ul>` : ""}
          ${rep.recommendations?.length ? `<ul class="text-sm text-muted" style="padding-left:18px;">${rep.recommendations.map((x) => `<li>${escapeHtml(x)}</li>`).join("")}</ul>` : ""}
        </div>
      </div>` : ""}

    <div class="card mt-4">
      <h3 class="mb-3">Question-by-Question Review</h3>
      <div class="flex-col gap-3">
        ${questions.map((q) => `
          <div class="card-flat" style="padding:14px;">
            <div class="flex items-center justify-between flex-wrap gap-2 mb-1">
              <div class="flex items-center gap-2">
                <span class="badge badge-info">Q${q.sequence_number}</span>
                ${q.is_follow_up ? badge("Follow-up", "warning") : ""}
                ${q.response?.is_skipped ? badge("Skipped", "neutral") : ""}
              </div>
              <span class="mono fw-700 text-sm">${q.response?.score !== null && q.response?.score !== undefined ? `${q.response.score}/100` : "—"}</span>
            </div>
            <p class="fw-600 text-sm">${escapeHtml(q.text)}</p>
            <p class="text-sm text-muted mt-2"><strong>Your answer:</strong> ${escapeHtml(q.response?.answer_text || "(Skipped / No answer)")}</p>
            ${q.response?.feedback ? `<p class="text-sm mt-2"><strong>Feedback:</strong> ${escapeHtml(q.response.feedback)}</p>` : ""}
            ${q.response?.suggested_answer ? `<p class="text-xs text-muted mt-1"><strong>Suggested answer:</strong> ${escapeHtml(q.response.suggested_answer)}</p>` : ""}
          </div>`).join("")}
      </div>
    </div>`;

  root.querySelector("#rep-back-btn")?.addEventListener("click", loadHome);
  root.querySelector("#rep-flag-btn")?.addEventListener("click", () => openAiFlagModal("interview_evaluate", s.id));
  renderIcons();
}

initProtectedPage({ roles: ["STUDENT"], title: "Mock Interviews", onReady: loadHome });
