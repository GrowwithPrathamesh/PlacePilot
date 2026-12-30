import { apiRequest, ensureCsrfCookie } from "/js/api.js";

ensureCsrfCookie();

const params = new URLSearchParams(window.location.search);
const token = params.get("token");
const reqForm = document.getElementById("fp-request-form");
const resetForm = document.getElementById("fp-reset-form");
const alertBox = document.getElementById("fp-alert");

function showAlert(msg, type = "info") {
  alertBox.className = `banner banner-${type} mb-4`;
  alertBox.textContent = msg;
  alertBox.classList.remove("hidden");
}

if (token) {
  document.getElementById("fp-title").textContent = "Set a new password";
  document.getElementById("fp-subtitle").textContent = "Choose a strong password of at least 8 characters.";
  reqForm.classList.add("hidden");
  resetForm.classList.remove("hidden");
}

reqForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  try {
    const res = await apiRequest("/auth/forgot-password/", {
      method: "POST",
      body: { email: reqForm.email.value.trim() },
      skipAuthRedirect: true,
    });
    showAlert(res.message || "If that email exists, a reset link was generated in the server console.", "success");
  } catch (err) {
    showAlert(err.message || "Unable to send reset link.", "danger");
  }
});

resetForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  try {
    const res = await apiRequest("/auth/reset-password/", {
      method: "POST",
      body: { token, new_password: resetForm.new_password.value },
      skipAuthRedirect: true,
    });
    showAlert(res.message || "Password updated! Redirecting to login...", "success");
    setTimeout(() => { window.location.href = "/login"; }, 1400);
  } catch (err) {
    showAlert(err.message || "Invalid or expired token.", "danger");
  }
});
