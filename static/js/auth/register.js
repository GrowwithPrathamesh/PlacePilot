import { apiRequest, ensureCsrfCookie } from "/js/api.js";
import { escapeHtml, renderIcons } from "/js/components.js";
import { applyServerErrors, clearFormErrors, isEmail, isPasswordStrong, setFieldError } from "/js/validation.js";

renderIcons();
ensureCsrfCookie();

const form = document.getElementById("reg-form");
const alertBox = document.getElementById("reg-alert");
const roleSel = document.getElementById("role");
const deptSel = document.getElementById("department_id");
const submitBtn = document.getElementById("reg-submit");

function toggleRoleFields() {
  const isStudent = roleSel.value === "STUDENT";
  document.getElementById("enroll-group").classList.toggle("hidden", !isStudent);
  document.getElementById("grad-group").classList.toggle("hidden", !isStudent);
  document.getElementById("emp-group").classList.toggle("hidden", isStudent);
  const isTpo = roleSel.value === "TPO";
  deptSel.closest(".form-group").classList.toggle("hidden", isTpo);   // TPO covers the whole college
  if (isTpo) deptSel.value = "";
}
roleSel.addEventListener("change", toggleRoleFields);
toggleRoleFields();

(async () => {
  try {
    const res = await apiRequest("/auth/departments/", { skipAuthRedirect: true });
    const depts = res.data.departments || [];
    deptSel.innerHTML = depts.map((d) => `<option value="${escapeHtml(d.id)}">${escapeHtml(d.code)} — ${escapeHtml(d.name)}</option>`).join("");
  } catch {
    deptSel.innerHTML = `<option value="">Default department</option>`;
  }
})();

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  clearFormErrors(form);
  alertBox.classList.add("hidden");

  const payload = {
    first_name: form.first_name.value.trim(),
    last_name: form.last_name.value.trim(),
    email: form.email.value.trim(),
    role: form.role.value,
    department_id: form.department_id.value ? Number(form.department_id.value) : null,
    enrollment_number: form.enrollment_number.value.trim(),
    graduation_year: form.graduation_year.value ? Number(form.graduation_year.value) : 2027,
    employee_id: form.employee_id.value.trim(),
    password: form.password.value,
    confirm_password: form.confirm_password.value,
  };

  let bad = false;
  if (!payload.first_name) { setFieldError(form, "first_name", "First name is required."); bad = true; }
  if (!isEmail(payload.email)) { setFieldError(form, "email", "Enter a valid email."); bad = true; }
  if (!isPasswordStrong(payload.password)) { setFieldError(form, "password", "At least 8 characters and not purely numeric."); bad = true; }
  if (payload.password !== payload.confirm_password) { setFieldError(form, "confirm_password", "Passwords do not match."); bad = true; }
  if (payload.role === "STUDENT" && !payload.enrollment_number) { setFieldError(form, "enrollment_number", "Enrollment number required."); bad = true; }
  if (bad) return;

  submitBtn.disabled = true;
  submitBtn.textContent = "Submitting...";
  try {
    await apiRequest("/auth/register/", { method: "POST", body: payload, skipAuthRedirect: true });
    alertBox.className = "banner banner-success mb-4";
    alertBox.innerHTML = `<span>Registration submitted! Your account is awaiting admin approval. <a href="/login" class="fw-600">Back to sign in</a></span>`;
    alertBox.classList.remove("hidden");
    form.reset();
    toggleRoleFields();
  } catch (err) {
    alertBox.className = "banner banner-danger mb-4";
    alertBox.textContent = err.message || "Could not complete registration.";
    alertBox.classList.remove("hidden");
    applyServerErrors(form, err.errors);
  } finally {
    submitBtn.disabled = false;
    submitBtn.textContent = "Submit registration";
  }
});
