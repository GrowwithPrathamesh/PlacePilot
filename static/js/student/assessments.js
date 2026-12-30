import { apiRequest } from "/js/api.js";
import { initProtectedPage } from "/js/app.js";
import { badge, demoBadge, escapeHtml, formatDateIST, showError, showLoading, statusBadge } from "/js/components.js";
import { showToast } from "/js/notifications.js";

const root = document.getElementById("page-root");
let timerInterval = null;
let autosaveInterval = null;
let currentRunner = null;

function stopTimers() {
  if (timerInterval) { clearInterval(timerInterval); timerInterval = null; }
  if (autosaveInterval) { clearInterval(autosaveInterval); autosaveInterval = null; }
}

async function loadCatalog(activeCategory = "") {
  stopTimers();
  showLoading(root, "Loading practice tests...");
  try {
    const [listRes, histRes] = await Promise.all([
      apiRequest(`/assessments/${activeCategory ? `?category=${encodeURIComponent(activeCategory)}` : ""}`),
      apiRequest("/assessments/history/"),
    ]);
    const tests = listRes.data.results || [];
    const hist = histRes.data.results || [];

    root.innerHTML = `
      <div class="page-header">
        <div><h1>Practice Tests &amp; Assessments</h1><p>Server-timed quizzes with automatic grading, topic accuracy, and adaptive recommendations.</p></div>
        <div class="flex gap-2 flex-wrap">
          ${["", "TECHNICAL", "APTITUDE", "SKILL_QUIZ", "COMPANY"].map((c) => `<button type="button" class="btn ${activeCategory === c ? "btn-primary" : "btn-secondary"} btn-sm" data-cat="${c}">${c ? c.replace(/_/g, " ") : "All"}</button>`).join("")}
        </div>
      </div>

      <div class="grid-3">
        ${tests.map((t) => `
          <div class="card flex-col gap-3">
            <div class="flex items-start justify-between gap-2">
              ${badge(t.category.replace(/_/g, " "), t.category === "COMPANY" ? "warning" : "brand")}
              ${demoBadge(t.is_demo)}
            </div>
            <h3>${escapeHtml(t.title)}</h3>
            <p class="text-sm text-muted">${escapeHtml(t.description)}</p>
            ${t.company_disclaimer ? `<div class="banner banner-warning text-xs">${escapeHtml(t.company_disclaimer)}</div>` : ""}
            <div class="flex flex-wrap gap-2 text-xs text-muted">
              <span>${t.question_count} questions</span>·<span>${t.duration_minutes} min</span>·<span>${t.difficulty}</span>
            </div>
            <button type="button" class="btn btn-primary btn-sm mt-2" data-start-id="${escapeHtml(t.id)}">Start test</button>
          </div>`).join("")}
      </div>

      <div class="card">
        <div class="card-header"><div class="card-title">Recent Attempts</div></div>
        ${hist.length ? `<div class="table-wrap"><table class="table">
          <thead><tr><th>Test</th><th>Status</th><th>Score</th><th>Accuracy</th><th>Recommendation</th><th>Date</th><th></th></tr></thead>
          <tbody>
            ${hist.map((h) => `<tr>
              <td class="fw-600">${escapeHtml(h.title)}</td>
              <td>${statusBadge(h.status)}</td>
              <td class="mono">${Math.round(h.score_percentage)}%</td>
              <td class="mono">${Math.round(h.accuracy_percentage)}%</td>
              <td>${h.recommendation ? badge(h.recommendation.replace(/_/g, " "), h.recommendation === "HARDER" ? "success" : h.recommendation === "SAME" ? "info" : "warning") : "—"}</td>
              <td class="text-xs text-muted">${escapeHtml(formatDateIST(h.started_at, true))}</td>
              <td>${h.status !== "IN_PROGRESS" ? `<button type="button" class="btn btn-ghost btn-sm" data-result-id="${escapeHtml(h.id)}">Review</button>` : ""}</td>
            </tr>`).join("")}
          </tbody></table></div>` : `<p class="text-sm text-muted">No attempts yet.</p>`}
      </div>`;

    root.querySelectorAll("[data-cat]").forEach((b) => b.addEventListener("click", () => loadCatalog(b.dataset.cat)));
    root.querySelectorAll("[data-start-id]").forEach((b) => b.addEventListener("click", () => startTest(b.dataset.startId)));
    root.querySelectorAll("[data-result-id]").forEach((b) => b.addEventListener("click", () => loadResult(b.dataset.resultId)));
  } catch (err) {
    showError(root, err.message, () => loadCatalog(activeCategory));
  }
}

async function startTest(assessmentId) {
  showLoading(root, "Preparing timed session...");
  try {
    const res = await apiRequest(`/assessments/${assessmentId}/start/`, { method: "POST" });
    const data = res.data;
    const answers = {};
    Object.entries(data.saved_answers || {}).forEach(([qid, val]) => {
      answers[Number(qid)] = { selected_option_ids: val.selected_option_ids || [], text_answer: val.text_answer || "" };
    });

    // Server clock offset to avoid skewed browser clocks
    const serverOffsetMs = new Date(data.server_now).getTime() - Date.now();
    const deadlineMs = new Date(data.deadline_at).getTime();

    currentRunner = { attemptId: data.attempt_id, title: data.assessment_title, disclaimer: data.company_disclaimer, questions: data.questions, answers, idx: 0, deadlineMs, serverOffsetMs };
    renderRunner();

    const updateTimer = () => {
      const remSec = Math.max(0, Math.floor((currentRunner.deadlineMs - (Date.now() + currentRunner.serverOffsetMs)) / 1000));
      const el = document.getElementById("runner-timer");
      if (el) {
        const m = String(Math.floor(remSec / 60)).padStart(2, "0");
        const s = String(remSec % 60).padStart(2, "0");
        el.textContent = `${m}:${s}`;
        el.classList.toggle("urgent", remSec <= 60);
      }
      if (remSec <= 0) submitAttempt(true);
    };
    timerInterval = setInterval(updateTimer, 1000);
    updateTimer();
    autosaveInterval = setInterval(() => saveAnswers(true), 30000);
  } catch (err) {
    showError(root, err.message, () => loadCatalog());
  }
}

async function saveAnswers(silent = false) {
  if (!currentRunner) return;
  const payload = Object.entries(currentRunner.answers).map(([qid, val]) => ({
    question_id: Number(qid),
    selected_option_ids: val.selected_option_ids || [],
    text_answer: val.text_answer || "",
  }));
  const banner = document.getElementById("runner-conn-banner");
  try {
    await apiRequest(`/assessments/attempts/${currentRunner.attemptId}/save/`, { method: "POST", body: { answers: payload } });
    if (banner) banner.classList.add("hidden");
    if (!silent) showToast("Progress saved.", "success");
  } catch {
    if (banner) banner.classList.remove("hidden");
  }
}

async function submitAttempt(auto = false) {
  if (!currentRunner) return;
  stopTimers();
  const payload = Object.entries(currentRunner.answers).map(([qid, val]) => ({
    question_id: Number(qid),
    selected_option_ids: val.selected_option_ids || [],
    text_answer: val.text_answer || "",
  }));
  const attemptId = currentRunner.attemptId;
  try {
    await apiRequest(`/assessments/attempts/${attemptId}/submit/`, { method: "POST", body: { answers: payload } });
    showToast(auto ? "Time expired — attempt auto-submitted." : "Assessment submitted!", "success");
    currentRunner = null;
    await loadResult(attemptId);
  } catch (err) {
    showToast(err.message || "Reconnecting... please retry submit.", "error");
  }
}

function renderRunner() {
  const { title, disclaimer, questions, answers, idx } = currentRunner;
  const q = questions[idx];
  const curAns = answers[q.id] || { selected_option_ids: [], text_answer: "" };

  root.innerHTML = `
    <div id="runner-conn-banner" class="banner banner-warning hidden">Reconnecting... Your answers stay safely in memory until saved.</div>
    ${disclaimer ? `<div class="banner banner-warning">${escapeHtml(disclaimer)}</div>` : ""}
    <div class="runner-bar">
      <div><strong>${escapeHtml(title)}</strong><div class="text-xs text-muted">Question ${idx + 1} of ${questions.length}</div></div>
      <div class="flex items-center gap-3">
        <span class="timer-pill" id="runner-timer">--:--</span>
        <button type="button" class="btn btn-secondary btn-sm" id="btn-save-now">Save</button>
        <button type="button" class="btn btn-accent btn-sm" id="btn-submit-test">Submit test</button>
      </div>
    </div>

    <div class="grid-main-aside">
      <div class="card">
        <div class="flex items-center justify-between mb-3">
          ${badge(`${q.topic} · ${q.difficulty}`, "info")}
          <span class="text-xs text-muted">${q.marks} mark(s)</span>
        </div>
        <h3 class="mb-4">${escapeHtml(q.question_text)}</h3>
        ${q.question_type === "SHORT_ANSWER" || q.question_type === "CODING"
          ? `<textarea class="form-control" id="runner-text-ans" placeholder="Write your explanation or pseudocode (code is not executed)...">${escapeHtml(curAns.text_answer)}</textarea>`
          : `<div class="flex-col gap-2">
              ${q.options.map((o) => {
                const selected = curAns.selected_option_ids.includes(o.id);
                const inputType = q.question_type === "MCQ_MULTIPLE" ? "checkbox" : "radio";
                return `<label class="option-label ${selected ? "selected" : ""}">
                  <input type="${inputType}" name="qopt" value="${o.id}" ${selected ? "checked" : ""} />
                  <span>${escapeHtml(o.option_text)}</span>
                </label>`;
              }).join("")}
            </div>`}
        <div class="flex justify-between mt-6">
          <button type="button" class="btn btn-secondary btn-sm" id="btn-prev" ${idx === 0 ? "disabled" : ""}>← Previous</button>
          <button type="button" class="btn btn-primary btn-sm" id="btn-next">${idx === questions.length - 1 ? "Review & Submit" : "Save & Next →"}</button>
        </div>
      </div>

      <div class="card">
        <div class="card-title mb-3">Question Palette</div>
        <div class="palette-grid">
          ${questions.map((item, i) => {
            const a = answers[item.id];
            const isAns = a && ((a.selected_option_ids || []).length > 0 || (a.text_answer || "").trim());
            return `<button type="button" class="palette-btn ${i === idx ? "current" : isAns ? "answered" : ""}" data-jump="${i}">${i + 1}</button>`;
          }).join("")}
        </div>
      </div>
    </div>`;

  root.querySelectorAll("input[name='qopt']").forEach((inp) => {
    inp.addEventListener("change", () => {
      const val = Number(inp.value);
      if (q.question_type === "MCQ_MULTIPLE") {
        const set = new Set(curAns.selected_option_ids || []);
        if (inp.checked) set.add(val); else set.delete(val);
        currentRunner.answers[q.id] = { ...curAns, selected_option_ids: Array.from(set) };
      } else {
        currentRunner.answers[q.id] = { ...curAns, selected_option_ids: [val] };
      }
      renderRunner();
    });
  });

  const textEl = root.querySelector("#runner-text-ans");
  if (textEl) {
    textEl.addEventListener("input", () => {
      currentRunner.answers[q.id] = { ...curAns, text_answer: textEl.value };
    });
  }

  root.querySelector("#btn-prev").addEventListener("click", () => { currentRunner.idx = Math.max(0, idx - 1); renderRunner(); });
  root.querySelector("#btn-next").addEventListener("click", async () => {
    await saveAnswers(true);
    if (idx < questions.length - 1) { currentRunner.idx += 1; renderRunner(); }
    else { await submitAttempt(false); }
  });
  root.querySelector("#btn-save-now").addEventListener("click", () => saveAnswers(false));
  root.querySelector("#btn-submit-test").addEventListener("click", () => submitAttempt(false));
  root.querySelectorAll("[data-jump]").forEach((b) => b.addEventListener("click", () => { currentRunner.idx = Number(b.dataset.jump); renderRunner(); }));
}

async function loadResult(attemptId) {
  showLoading(root, "Loading attempt results...");
  try {
    const res = await apiRequest(`/assessments/attempts/${attemptId}/result/`);
    const r = res.data;
    root.innerHTML = `
      <div class="page-header">
        <div><h1>${escapeHtml(r.assessment_title)} — Result</h1><p>Completed · Time taken: ${Math.floor(r.time_taken_seconds / 60)}m ${r.time_taken_seconds % 60}s</p></div>
        <button type="button" class="btn btn-secondary btn-sm" id="back-catalog-btn">← Back to tests</button>
      </div>
      ${r.company_disclaimer ? `<div class="banner banner-warning">${escapeHtml(r.company_disclaimer)}</div>` : ""}
      <section class="grid-4">
        <div class="kpi-card"><div class="kpi-label">Score</div><div class="kpi-value">${r.total_score} / ${r.total_marks}</div><div class="kpi-meta">${Math.round(r.score_percentage)}%</div></div>
        <div class="kpi-card"><div class="kpi-label">Accuracy</div><div class="kpi-value">${Math.round(r.accuracy_percentage)}%</div><div class="kpi-meta">${r.correct_count} of ${r.total_questions} correct</div></div>
        <div class="kpi-card"><div class="kpi-label">Adaptive Next Step</div><div class="kpi-value" style="font-size:1.15rem;">${escapeHtml(r.recommendation.replace(/_/g, " "))}</div></div>
        <div class="kpi-card"><div class="kpi-label">Readiness Valid</div><div class="kpi-value" style="font-size:1.15rem;">${r.is_valid_for_readiness ? "Yes" : "Cooldown / <70%"}</div></div>
      </section>
      <div class="card">
        <div class="card-title mb-3">Answer Review &amp; Explanations</div>
        <div class="flex-col gap-3">
          ${r.answers.map((a, i) => `
            <div style="border:1px solid var(--color-border);border-radius:var(--radius-md);padding:var(--space-4);">
              <div class="flex items-center justify-between gap-2 mb-2">
                <strong>Q${i + 1}. ${escapeHtml(a.question_text)}</strong>
                ${a.is_correct === true ? badge("Correct", "success") : a.is_correct === false ? badge("Incorrect", "danger") : badge("Skipped", "neutral")}
              </div>
              ${a.explanation ? `<p class="text-sm text-secondary"><strong>Explanation:</strong> ${escapeHtml(a.explanation)}</p>` : ""}
              ${a.feedback ? `<p class="text-sm text-info mt-1">${escapeHtml(a.feedback)}</p>` : ""}
            </div>`).join("")}
        </div>
      </div>`;
    root.querySelector("#back-catalog-btn").addEventListener("click", () => loadCatalog());
  } catch (err) {
    showError(root, err.message, () => loadCatalog());
  }
}

initProtectedPage({ roles: ["STUDENT"], title: "Practice Tests", onReady: () => loadCatalog() });
