import { apiRequest } from "/js/api.js";
import { initProtectedPage } from "/js/app.js";
import {
  badge,
  demoBadge,
  escapeHtml,
  formatDateIST,
  openModal,
  renderIcons,
  showError,
  showLoading,
  statusBadge,
} from "/js/components.js";
import { showToast } from "/js/notifications.js";
import { createLiveSearch, setResultsBusy } from "/js/search.js";

const root = document.getElementById("page-root");
let currentTab = "pending"; // pending | all
let roleFilter = "";
let statusFilter = "";
let searchQ = "";

async function loadUsers() {
  showLoading(root, "Loading user accounts...");
  try {
    const qs = new URLSearchParams();
    if (roleFilter) qs.set("role", roleFilter);
    if (statusFilter) qs.set("status", statusFilter);
    if (searchQ) qs.set("q", searchQ);
    const [pendingRes, allRes] = await Promise.all([
      apiRequest("/manage/pending-users/"),
      apiRequest(`/manage/users/?${qs.toString()}`),
    ]);
    render(pendingRes.data.results || [], allRes.data.results || []);
  } catch (err) {
    showError(root, err.message, loadUsers);
  }
}

function openRejectModal(user) {
  openModal({
    title: `Reject Account — ${user.full_name}`,
    confirmLabel: "Reject Account",
    danger: true,
    bodyHtml: `
      <p class="text-sm text-muted mb-3">A reason is required when rejecting an account (${escapeHtml(user.email)}). This will be logged in the audit trail.</p>
      <div class="form-group">
        <label class="form-label" for="rej-reason">Rejection Reason *</label>
        <textarea id="rej-reason" class="form-control" rows="3" placeholder="e.g. Enrollment number could not be verified with college office." required></textarea>
      </div>`,
    onConfirm: async (modal) => {
      const reason = modal.querySelector("#rej-reason").value.trim();
      if (!reason) {
        showToast("Please provide a rejection reason.", "warning");
        return false;
      }
      try {
        await apiRequest(`/manage/users/${encodeURIComponent(user.id)}/reject/`, { method: "POST", body: { reason } });
        showToast("Account rejected.", "success");
        await loadUsers();
        return true;
      } catch (err) {
        showToast(err.message || "Could not reject user.", "error");
        return false;
      }
    },
  });
}

async function openBatchModal(user) {
  let batches = [];
  try {
    const res = await apiRequest("/manage/batches/");
    batches = res.data.results || [];
  } catch (err) {
    showToast(err.message || "Could not load batches.", "error");
    return;
  }
  openModal({
    title: `Change Batch — ${user.full_name}`,
    confirmLabel: "Save Batch",
    bodyHtml: `
      <p class="text-sm text-muted mb-3">Current batch: <strong>${escapeHtml(user.batch?.batch_name || "none")}</strong>. Faculty assigned to the new batch will see this student.</p>
      <div class="form-group">
        <label class="form-label" for="mb-batch">New Batch</label>
        <select class="form-control" id="mb-batch">
          ${batches.map((b) => `<option value="${escapeHtml(b.id)}" ${user.batch?.id === b.id ? "selected" : ""}>${escapeHtml(b.batch_name)}</option>`).join("")}
        </select>
      </div>`,
    onConfirm: async (modal) => {
      try {
        await apiRequest(`/manage/users/${encodeURIComponent(user.id)}/batch/`, {
          method: "PATCH",
          body: { batch_id: Number(modal.querySelector("#mb-batch").value) },
        });
        showToast("Student batch updated.", "success");
        await loadUsers();
        return true;
      } catch (err) {
        showToast(err.message || "Could not change batch.", "error");
        return false;
      }
    },
  });
}

function openManageModal(user) {
  openModal({
    title: `Manage Account — ${user.full_name}`,
    confirmLabel: "Save Changes",
    bodyHtml: `
      <div class="form-group mb-3">
        <label class="form-label">Account Status</label>
        <select class="form-control" id="mu-status">
          ${["ACTIVE", "SUSPENDED", "PENDING", "REJECTED"].map((st) => `<option value="${st}" ${user.account_status === st ? "selected" : ""}>${st}</option>`).join("")}
        </select>
      </div>
      <div class="form-group mb-3">
        <label class="form-label">Role</label>
        <select class="form-control" id="mu-role">
          ${["STUDENT", "FACULTY", "TPO", "ADMIN"].map((r) => `<option value="${r}" ${user.role === r ? "selected" : ""}>${r}</option>`).join("")}
        </select>
        <div class="form-hint">You cannot change your own role or suspend yourself.</div>
      </div>
      <div class="form-group">
        <label class="form-label">Reason / Note (optional)</label>
        <input class="form-control" id="mu-reason" placeholder="Audit trail note..." />
      </div>`,
    onConfirm: async (modal) => {
      try {
        await apiRequest(`/manage/users/${encodeURIComponent(user.id)}/status/`, {
          method: "PATCH",
          body: {
            account_status: modal.querySelector("#mu-status").value,
            role: modal.querySelector("#mu-role").value,
            reason: modal.querySelector("#mu-reason").value.trim(),
          },
        });
        showToast("User account updated.", "success");
        await loadUsers();
        return true;
      } catch (err) {
        showToast(err.message || "Update failed.", "error");
        return false;
      }
    },
  });
}

function render(pending, allUsers) {
  const rows = currentTab === "pending" ? pending : allUsers;

  root.innerHTML = `
    <div class="page-header">
      <div>
        <h1>Users & Approvals</h1>
        <p>Approve or reject pending registrations and manage user roles or account statuses.</p>
      </div>
    </div>

    <div class="tabs">
      <button type="button" class="tab-btn ${currentTab === "pending" ? "active" : ""}" data-tab="pending">Pending Verification (${pending.length})</button>
      <button type="button" class="tab-btn ${currentTab === "all" ? "active" : ""}" data-tab="all">All Accounts (${allUsers.length})</button>
    </div>

    ${currentTab === "all" ? `
      <div class="card mb-4">
        <form id="user-filter-form" class="flex gap-2 flex-wrap">
          <input type="search" id="uf-q" class="form-control" style="max-width:260px;" placeholder="Search email or name..." value="${escapeHtml(searchQ)}" />
          <select id="uf-role" class="form-control" style="max-width:150px;">
            <option value="">All Roles</option>
            ${["STUDENT", "FACULTY", "TPO", "ADMIN"].map((r) => `<option value="${r}" ${roleFilter === r ? "selected" : ""}>${r}</option>`).join("")}
          </select>
          <select id="uf-status" class="form-control" style="max-width:160px;">
            <option value="">All Statuses</option>
            ${["ACTIVE", "PENDING", "REJECTED", "SUSPENDED"].map((s) => `<option value="${s}" ${statusFilter === s ? "selected" : ""}>${s}</option>`).join("")}
          </select>
          <button type="submit" class="btn btn-primary btn-sm">Apply</button>
        </form>
      </div>` : ""}

    <div id="users-results">${usersCard(rows)}</div>`;

  bindTabs(pending, allUsers);
  bindRowActions(rows);
  bindLiveFilters();
  renderIcons();
}

function usersCard(rows) {
  return `
    <div class="card">
      ${rows.length ? `
        <div class="table-wrap">
          <table class="table">
            <thead><tr><th>User</th><th>Role</th><th>Dept / ID</th><th>Status</th><th>Registered</th><th>Actions</th></tr></thead>
            <tbody>
              ${rows.map((u) => `
                <tr>
                  <td>
                    <div class="fw-600">${escapeHtml(u.full_name)} ${demoBadge(u.is_demo)}</div>
                    <div class="text-xs text-muted">${escapeHtml(u.email)}</div>
                  </td>
                  <td>${badge(u.role, "info")}</td>
                  <td class="text-xs">
                    <div>${escapeHtml(u.department?.code || "—")}${u.role === "STUDENT" ? ` · ${escapeHtml(u.batch?.batch_name || "no batch")}` : ""}</div>
                    <div class="mono text-muted">${escapeHtml(u.enrollment_number || u.employee_id || "—")}</div>
                  </td>
                  <td>${statusBadge(u.account_status)}</td>
                  <td class="text-xs text-muted">${formatDateIST(u.created_at)}</td>
                  <td>
                    <div class="flex gap-2 flex-wrap">
                      ${u.role === "STUDENT" ? `<button type="button" class="btn btn-secondary btn-sm" data-batch="${escapeHtml(u.id)}">Batch</button>` : ""}
                      ${u.account_status === "PENDING" ? `
                        <button type="button" class="btn btn-primary btn-sm" data-verify="${escapeHtml(u.id)}">Approve</button>
                        <button type="button" class="btn btn-danger btn-sm" data-reject="${escapeHtml(u.id)}">Reject</button>` : `
                        <button type="button" class="btn btn-secondary btn-sm" data-manage="${escapeHtml(u.id)}">Manage</button>`}
                    </div>
                  </td>
                </tr>`).join("")}
            </tbody>
          </table>
        </div>` : `<div class="state-box"><p class="text-sm text-muted">${currentTab === "pending" ? "No pending registrations waiting for approval." : "No matching accounts found."}</p></div>`}
    </div>`;
}

function bindTabs(pending, allUsers) {
  root.querySelectorAll("[data-tab]").forEach((btn) => {
    btn.addEventListener("click", () => {
      currentTab = btn.dataset.tab;
      render(pending, allUsers);
    });
  });
}

function bindLiveFilters() {
  const form = root.querySelector("#user-filter-form");
  if (!form) return;
  const q = form.querySelector("#uf-q");
  const role = form.querySelector("#uf-role");
  const status = form.querySelector("#uf-status");
  const results = root.querySelector("#users-results");
  const live = createLiveSearch({
    elements: [q, role, status],
    getParams: () => ({ q: q.value.trim(), role: role.value, status: status.value }),
    fetchResults: (params, signal) => {
      const qs = new URLSearchParams();
      if (params.role) qs.set("role", params.role);
      if (params.status) qs.set("status", params.status);
      if (params.q) qs.set("q", params.q);
      return apiRequest(`/manage/users/?${qs.toString()}`, { signal });
    },
    render: (res) => {
      searchQ = q.value.trim();
      roleFilter = role.value;
      statusFilter = status.value;
      const rows = res.data.results || [];
      root.querySelector("[data-tab=all]").textContent = `All Accounts (${rows.length})`;
      results.innerHTML = usersCard(rows);
      bindRowActions(rows);
      renderIcons();
    },
    setBusy: (busy) => setResultsBusy(results, busy),
    onError: (err) => showToast(err.message || "Search failed.", "error"),
  });
  live.setBaseline();
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    live.run();
  });
}

function bindRowActions(rows) {
  root.querySelectorAll("[data-verify]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      try {
        await apiRequest(`/manage/users/${encodeURIComponent(btn.dataset.verify)}/verify/`, { method: "POST" });
        showToast("User verified and activated.", "success");
        await loadUsers();
      } catch (err) {
        showToast(err.message || "Verification failed.", "error");
      }
    });
  });
  root.querySelectorAll("[data-reject]").forEach((btn) => {
    const user = rows.find((x) => x.id === btn.dataset.reject);
    btn.addEventListener("click", () => user && openRejectModal(user));
  });
  root.querySelectorAll("[data-batch]").forEach((btn) => {
    const user = rows.find((x) => x.id === btn.dataset.batch);
    btn.addEventListener("click", () => user && openBatchModal(user));
  });
  root.querySelectorAll("[data-manage]").forEach((btn) => {
    const user = rows.find((x) => x.id === btn.dataset.manage);
    btn.addEventListener("click", () => user && openManageModal(user));
  });
}

initProtectedPage({ roles: ["ADMIN"], title: "Users & Approvals", onReady: loadUsers });
