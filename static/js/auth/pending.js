import { getCurrentUser, logoutUser } from "/js/auth.js";
import { renderIcons } from "/js/components.js";
import { APP_CONFIG } from "/js/config.js";

renderIcons();

async function check() {
  try {
    const user = await getCurrentUser(true);
    if (user.account_status === "ACTIVE") {
      window.location.href = APP_CONFIG.ROLE_HOME[user.role] || "/login";
    } else if (user.account_status === "REJECTED") {
      document.getElementById("pending-msg").textContent =
        `Your account was rejected. Reason: ${user.rejection_reason || "Please contact your administrator."}`;
    } else {
      document.getElementById("pending-msg").textContent =
        `Hi ${user.first_name}, your ${user.role} account (${user.email}) is still pending admin approval.`;
    }
  } catch {
    window.location.href = "/login";
  }
}

document.getElementById("check-status-btn").addEventListener("click", check);
document.getElementById("logout-btn").addEventListener("click", logoutUser);
check();
