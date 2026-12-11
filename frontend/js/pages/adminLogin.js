import { api } from "../api.js";
import { renderLayout } from "../layout.js";
import { navigate } from "../router.js";
import { escapeHtml } from "../utils.js";

export async function renderAdminLoginPage() {
  if (api.isAdminLoggedIn()) {
    try {
      const session = await api.verifyAdminSession();
      if (session) {
        navigate("/admin/applications", { replace: true });
        return;
      }
    } catch {
      // Fall through to login form if server check fails
    }
  }

  renderLayout({
    activePath: "/admin/login",
    title: "Admin Login",
    contentHtml: `
      <div class="main-narrow" style="max-width:460px;">
        <div class="page-header">
          <div>
            <h1 class="page-title">Admin Login</h1>
            <p class="page-subtitle">Sign in to manage certificate applications and issued credentials.</p>
          </div>
        </div>

        <div class="card">
          <form id="admin-login-form" class="form-stack" novalidate>
            <div class="form-group">
              <label for="admin-username" class="form-label">Username <span class="required-mark">*</span></label>
              <input id="admin-username" name="username" type="text" class="form-control" autocomplete="username" required />
              <div class="field-error" id="err-username"></div>
            </div>

            <div class="form-group">
              <label for="admin-password" class="form-label">Password <span class="required-mark">*</span></label>
              <input id="admin-password" name="password" type="password" class="form-control" autocomplete="current-password" required />
              <div class="field-error" id="err-password"></div>
            </div>

            <button type="submit" id="admin-login-btn" class="btn btn-primary btn-lg">Login</button>
          </form>

          <div id="login-error" aria-live="polite"></div>
        </div>
      </div>
    `
  });

  const form = document.getElementById("admin-login-form");
  const loginBtn = document.getElementById("admin-login-btn");
  const usernameInput = document.getElementById("admin-username");
  const passwordInput = document.getElementById("admin-password");
  const errUsername = document.getElementById("err-username");
  const errPassword = document.getElementById("err-password");
  const loginError = document.getElementById("login-error");

  form.addEventListener("submit", async (event) => {
    event.preventDefault();

    const username = usernameInput.value.trim();
    const password = passwordInput.value;

    const uErr = username ? "" : "Username is required.";
    const pErr = password.trim() ? "" : "Password is required.";

    errUsername.textContent = uErr;
    errPassword.textContent = pErr;
    usernameInput.classList.toggle("is-invalid", Boolean(uErr));
    passwordInput.classList.toggle("is-invalid", Boolean(pErr));

    if (uErr || pErr) {
      loginError.innerHTML = "";
      return;
    }

    loginBtn.disabled = true;
    loginBtn.innerHTML = `<span class="spinner" aria-hidden="true"></span><span>Signing in...</span>`;
    loginError.innerHTML = "";

    try {
      await api.adminLogin(username, password);
      navigate("/admin/applications", { replace: true });
    } catch (err) {
      loginError.innerHTML = `
        <div class="alert alert-danger" role="alert">
          <p class="alert-title">Login Failed</p>
          <p class="alert-body">${escapeHtml(err.message || "Invalid username or password.")}</p>
        </div>
      `;
    } finally {
      loginBtn.disabled = false;
      loginBtn.textContent = "Login";
    }
  });
}
