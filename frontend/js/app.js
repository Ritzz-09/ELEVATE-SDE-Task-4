import { renderLayout } from "./layout.js";
import { renderAdminApplicationsPage } from "./pages/adminApplications.js";
import { renderAdminCertificatesPage } from "./pages/adminCertificates.js";
import { renderAdminLoginPage } from "./pages/adminLogin.js";
import { renderHomePage } from "./pages/home.js";
import { renderRequestPage } from "./pages/request.js";
import { renderTrackPage } from "./pages/track.js";
import { renderVerifyPage } from "./pages/verify.js";
import { registerRoute, setNotFoundHandler, startRouter } from "./router.js";

registerRoute("/", renderHomePage);
registerRoute("/request", renderRequestPage);
registerRoute("/track", renderTrackPage);
registerRoute("/verify", renderVerifyPage);
registerRoute("/admin/login", renderAdminLoginPage);
registerRoute("/admin/applications", renderAdminApplicationsPage);
registerRoute("/admin/certificates", renderAdminCertificatesPage);

setNotFoundHandler(() => {
  renderLayout({
    activePath: "",
    title: "Page Not Found",
    contentHtml: `
      <div class="main-narrow">
        <div class="card" style="text-align:center;">
          <h1 class="page-title">Page Not Found</h1>
          <p class="page-subtitle" style="margin-bottom:20px;">The requested route does not exist.</p>
          <a href="/" data-link class="btn btn-primary">Return Home</a>
        </div>
      </div>
    `
  });
});

startRouter();
