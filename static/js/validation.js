// Client-Side Form Validation Helpers (server remains authoritative)
export function isEmail(val) {
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(String(val || "").trim());
}

export function isPasswordStrong(val) {
  const s = String(val || "");
  return s.length >= 8 && !/^\d+$/.test(s);
}

export function isGithubRepoUrl(val) {
  return /^https:\/\/github\.com\/[A-Za-z0-9_.-]+\/[A-Za-z0-9_.-]+(?:\.git)?\/?$/.test(String(val || "").trim());
}

export function isInRange(val, min, max) {
  if (val === "" || val === null || val === undefined) return true;
  const n = Number(val);
  return Number.isFinite(n) && n >= min && n <= max;
}

export function setFieldError(formEl, fieldName, message) {
  const input = formEl.querySelector(`[name="${fieldName}"]`);
  if (!input) return;
  let errEl = input.parentElement.querySelector(".form-error");
  if (!message) {
    errEl?.remove();
    return;
  }
  if (!errEl) {
    errEl = document.createElement("div");
    errEl.className = "form-error";
    input.parentElement.appendChild(errEl);
  }
  errEl.textContent = message;
}

export function clearFormErrors(formEl) {
  formEl.querySelectorAll(".form-error").forEach((el) => el.remove());
}

export function applyServerErrors(formEl, errors) {
  if (!errors || typeof errors !== "object") return;
  Object.entries(errors).forEach(([key, val]) => {
    const msg = Array.isArray(val) ? val.join(" ") : String(val);
    setFieldError(formEl, key, msg);
  });
}
