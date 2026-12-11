import { api } from "./api.js";
import { navigate } from "./router.js";
import { escapeHtml } from "./utils.js";

export function renderLayout({ activePath, title, contentHtml }) {
  document.title = title ? `${title} | CredVault` : "CredVault — Certificate Issuing & Verification Platform";
  const isAdmin = api.isAdminLoggedIn();
  const isAdminRoute = activePath.startsWith("/admin") && activePath !== "/admin/login";

  const root = document.getElementById("app");
  root.innerHTML = `
    <header class="navbar">
      <div class="navbar-inner">
        <a href="/" data-link class="brand">
          <span class="brand-icon" aria-hidden="true">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
              <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>
              <path d="m9 12 2 2 4-4"/>
            </svg>
          </span>
          <span>CredVault</span>
        </a>
        <nav class="nav-links" aria-label="Main navigation">
          <a href="/" data-link class="nav-link ${activePath === "/" ? "active" : ""}">Home</a>
          <a href="/request" data-link class="nav-link ${activePath === "/request" ? "active" : ""}">Request Certificate</a>
          <a href="/track" data-link class="nav-link ${activePath === "/track" ? "active" : ""}">Track Application</a>
          <a href="/verify" data-link class="nav-link ${activePath === "/verify" ? "active" : ""}">Verify Certificate</a>
          ${
            isAdmin
              ? `<a href="/admin/applications" data-link class="nav-link nav-link-admin ${isAdminRoute ? "active" : ""}">Admin Portal</a>`
              : `<a href="/admin/login" data-link class="nav-link nav-link-admin ${activePath === "/admin/login" ? "active" : ""}">Admin Login</a>`
          }
        </nav>
      </div>
    </header>
    <main class="main-content">
      ${contentHtml}
    </main>
    <footer class="footer">
      CredVault &mdash; Digital Certificate Issuing &amp; Verification Platform
    </footer>
  `;

  const logoutBtn = document.getElementById("admin-logout-btn");
  if (logoutBtn) {
    logoutBtn.addEventListener("click", async () => {
      logoutBtn.disabled = true;
      logoutBtn.textContent = "Logging out...";
      await api.adminLogout();
      navigate("/admin/login", { replace: true });
    });
  }
}

export function renderAdminToolbar(activePath) {
  const username = escapeHtml(api.getAdminUsername());
  return `
    <div class="admin-toolbar">
      <div class="admin-tabs" role="tablist" aria-label="Admin sections">
        <a href="/admin/applications" data-link class="admin-tab ${activePath === "/admin/applications" ? "active" : ""}">Applications</a>
        <a href="/admin/certificates" data-link class="admin-tab ${activePath === "/admin/certificates" ? "active" : ""}">Certificates</a>
      </div>
      <div class="admin-toolbar-right">
        <span class="admin-user-pill">Signed in as <strong>${username}</strong></span>
        <button type="button" id="admin-logout-btn" class="btn btn-secondary btn-sm">Logout</button>
      </div>
    </div>
  `;
}
