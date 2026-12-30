import { apiRequest, ensureCsrfCookie } from "/js/api.js";
import { escapeHtml, renderIcons } from "/js/components.js";
import { clearFormErrors, isEmail, setFieldError } from "/js/validation.js";

renderIcons();
ensureCsrfCookie();

const form = document.getElementById("login-form");
const alertBox = document.getElementById("login-alert");
const submitBtn = document.getElementById("login-submit");

function showAlert(msg, type = "danger") {
  alertBox.className = `banner banner-${type} mb-4`;
  alertBox.innerHTML = `<span>${escapeHtml(msg)}</span>`;
  alertBox.classList.remove("hidden");
}

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  clearFormErrors(form);
  alertBox.classList.add("hidden");

  const email = form.email.value.trim();
  const password = form.password.value;
  if (!isEmail(email)) {
    setFieldError(form, "email", "Enter a valid email address.");
    return;
  }
  if (!password) {
    setFieldError(form, "password", "Password is required.");
    return;
  }

  submitBtn.disabled = true;
  submitBtn.textContent = "Signing in...";
  try {
    const res = await apiRequest("/auth/login/", {
      method: "POST",
      body: { email, password },
      skipAuthRedirect: true,
    });
    const params = new URLSearchParams(window.location.search);
    const next = params.get("next");
    const target = res.data.account_status === "PENDING" ? "/pending" : (next && next.startsWith("/") ? next : res.data.redirect);
    window.location.href = target;
  } catch (err) {
    showAlert(err.message || "Invalid email or password.");
    submitBtn.disabled = false;
    submitBtn.textContent = "Sign in";
  }
});
