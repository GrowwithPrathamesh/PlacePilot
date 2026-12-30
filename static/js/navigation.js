// Reusable Role-Based Navigation Shell (Sidebar + Sticky Topbar + Mobile Drawer)
import { logoutUser } from "./auth.js";
import { escapeHtml, renderIcons } from "./components.js";
import { mountNotificationBell } from "./notifications.js";

const NAV_MENUS = {
  STUDENT: [
    { section: "Overview", items: [
      { label: "Dashboard", href: "/student/dashboard", icon: "layout-dashboard" },
      { label: "My Profile", href: "/student/profile", icon: "user-circle" },
      { label: "Career Goals", href: "/student/career-goals", icon: "target" },
    ]},
    { section: "Preparation", items: [
      { label: "Skill Assessment", href: "/student/skill-assessment", icon: "sliders-horizontal" },
      { label: "Skill Gap Analysis", href: "/student/skill-gap", icon: "bar-chart-3" },
      { label: "Learning Roadmap", href: "/student/roadmap", icon: "map" },
      { label: "Practice Tests", href: "/student/assessments", icon: "clipboard-check" },
      { label: "Company Prep", href: "/student/companies", icon: "building-2" },
    ]},
    { section: "AI Evaluation", items: [
      { label: "Resume Analysis", href: "/student/resume-analysis", icon: "file-text" },
      { label: "GitHub Projects", href: "/student/github-projects", icon: "git-branch" },
      { label: "Mock Interviews", href: "/student/mock-interviews", icon: "mic" },
    ]},
    { section: "Placements", items: [
      { label: "Readiness Score", href: "/student/readiness", icon: "gauge" },
      { label: "Drive Eligibility", href: "/student/eligibility", icon: "shield-check" },
      { label: "Privacy Settings", href: "/student/privacy", icon: "lock" },
    ]},
  ],
  TPO: [
    { section: "Placement Cell", items: [
      { label: "Dashboard", href: "/tpo/dashboard", icon: "layout-dashboard" },
      { label: "Students", href: "/tpo/students", icon: "users" },
      { label: "Placement Drives", href: "/tpo/drives", icon: "briefcase" },
      { label: "Bottleneck Funnel", href: "/tpo/bottlenecks", icon: "filter" },
      { label: "Analytics", href: "/tpo/analytics", icon: "line-chart" },
      { label: "Training Plans", href: "/tpo/training", icon: "graduation-cap" },
    ]},
  ],
  FACULTY: [
    { section: "Mentoring", items: [
      { label: "Dashboard", href: "/faculty/dashboard", icon: "layout-dashboard" },
      { label: "Assigned Students", href: "/faculty/students", icon: "users" },
      { label: "Batch Skill Gaps", href: "/faculty/skill-gaps", icon: "bar-chart-3" },
      { label: "Training Suggestions", href: "/faculty/suggestions", icon: "lightbulb" },
    ]},
  ],
  ADMIN: [
    { section: "Administration", items: [
      { label: "Dashboard", href: "/manage/dashboard", icon: "layout-dashboard" },
      { label: "Users & Approvals", href: "/manage/users", icon: "user-check" },
      { label: "Institution", href: "/manage/institution", icon: "building" },
      { label: "Master Data", href: "/manage/master-data", icon: "database" },
      { label: "System Config", href: "/manage/system-config", icon: "settings" },
      { label: "Audit Logs", href: "/manage/audit-logs", icon: "scroll-text" },
    ]},
  ],
};

function initials(name) {
  return String(name || "PP")
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((p) => p[0].toUpperCase())
    .join("");
}

export function mountShell(user, pageTitle = "PlacePilot") {
  const sidebar = document.getElementById("pp-sidebar");
  const topbar = document.getElementById("pp-topbar");
  const backdrop = document.getElementById("pp-sidebar-backdrop");
  const currentPath = window.location.pathname.replace(/\/$/, "");
  const sections = NAV_MENUS[user.role] || [];

  if (sidebar) {
    const navHtml = sections
      .map(
        (sec) => `
        <div class="nav-section-label">${escapeHtml(sec.section)}</div>
        ${sec.items
          .map((item) => {
            const active =
              currentPath === item.href ||
              currentPath.endsWith(item.href) ||
              (item.href === "/student/eligibility" && currentPath === "/student/eligibility-privacy");
            return `<a class="nav-link ${active ? "active" : ""}" href="${escapeHtml(item.href)}">
              <i data-lucide="${escapeHtml(item.icon)}"></i>
              <span>${escapeHtml(item.label)}</span>
            </a>`;
          })
          .join("")}`
      )
      .join("");

    sidebar.innerHTML = `
      <div class="sidebar-brand">
        <img class="brand-logo" src="/img/logo.png" alt="PlacePilot logo" width="38" height="38" />
        <div class="brand-text">
          <strong>PlacePilot</strong>
          <span>${escapeHtml(user.role)} Portal</span>
        </div>
      </div>
      <nav class="sidebar-nav" aria-label="Main navigation">${navHtml}</nav>
      <div class="sidebar-footer">
        <button type="button" class="btn btn-secondary btn-sm w-full" id="pp-logout-sidebar">
          <i data-lucide="log-out"></i> Sign out
        </button>
      </div>`;
    sidebar.querySelector("#pp-logout-sidebar")?.addEventListener("click", logoutUser);
  }

  if (topbar) {
    topbar.innerHTML = `
      <div class="topbar-left">
        <button type="button" class="menu-toggle" id="pp-menu-toggle" aria-label="Open menu">
          <i data-lucide="menu"></i>
        </button>
        <div class="topbar-title">${escapeHtml(pageTitle)}</div>
        ${user.is_demo ? `<span class="badge badge-demo">Demo</span>` : ""}
      </div>
      <div class="topbar-right">
        <div id="pp-notif-slot"></div>
        <div class="user-chip">
          <div class="user-avatar">${escapeHtml(initials(user.full_name))}</div>
          <span class="user-name">${escapeHtml(user.full_name)}</span>
        </div>
      </div>`;
    if (user.role === "STUDENT") {
      mountNotificationBell(topbar.querySelector("#pp-notif-slot"));
    }
    const toggleBtn = topbar.querySelector("#pp-menu-toggle");
    const closeDrawer = () => {
      sidebar?.classList.remove("open");
      backdrop?.classList.remove("open");
    };
    toggleBtn?.addEventListener("click", () => {
      sidebar?.classList.toggle("open");
      backdrop?.classList.toggle("open");
    });
    backdrop?.addEventListener("click", closeDrawer);
  }

  renderIcons();
}
