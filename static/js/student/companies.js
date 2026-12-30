import { apiRequest } from "/js/api.js";
import { initProtectedPage } from "/js/app.js";
import { badge, demoBadge, escapeHtml, showError, showLoading } from "/js/components.js";

const root = document.getElementById("page-root");

async function loadCompanies() {
  showLoading(root, "Loading company prep guides...");
  try {
    const res = await apiRequest("/companies/");
    const companies = res.data.results || [];
    root.innerHTML = `
      <div class="page-header">
        <div><h1>Company Preparation</h1><p>Focus topics, roles, and clearly labelled practice sets inspired by typical hiring patterns.</p></div>
      </div>
      <div class="card mb-4"><p class="text-sm text-muted" style="margin:0;">How it works: your TPO adds a company when a placement drive is announced. Open a company to see its required skills, eligibility and stages. Until a company is added, use <a href="/student/assessments">Practice Tests</a> (DSA, OOP, DBMS, aptitude) — they are the same topics most companies test.</p>
      </div>
      <div class="banner banner-warning">Practice sets based on typical patterns — not official company questions.</div>
      <div class="grid-2">
        ${companies.map((c) => `
          <div class="card flex-col gap-3">
            <div class="flex items-start justify-between gap-2">
              <div><h3>${escapeHtml(c.name)}</h3><div class="text-xs text-muted">${escapeHtml(c.industry)}</div></div>
              ${demoBadge(c.is_demo)}
            </div>
            <p class="text-sm">${escapeHtml(c.description)}</p>
            <div class="flex flex-wrap gap-2">
              ${(c.preparation_topics || []).map((t) => badge(t, "info")).join("")}
            </div>
            <div class="flex gap-2 mt-2">
              <a class="btn btn-primary btn-sm" href="/student/assessments">Open practice sets (${c.practice_sets_count})</a>
              <a class="btn btn-secondary btn-sm" href="/student/eligibility">Check drive eligibility</a>
            </div>
          </div>`).join("")}
      </div>`;
  } catch (err) {
    showError(root, err.message, loadCompanies);
  }
}

initProtectedPage({ roles: ["STUDENT"], title: "Company Prep", onReady: loadCompanies });
