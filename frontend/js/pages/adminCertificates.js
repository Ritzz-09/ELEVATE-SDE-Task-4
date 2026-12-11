import { ApiError, api } from "../api.js";
import { renderAdminToolbar, renderLayout } from "../layout.js";
import { navigate } from "../router.js";
import { escapeHtml, formatDate, loadingBanner, statusBadge } from "../utils.js";

const STATUS_FILTERS = ["", "Valid", "Revoked"];

export async function renderAdminCertificatesPage() {
  renderLayout({
    activePath: "/admin/certificates",
    title: "Certificates",
    contentHtml: `
      <div class="card">
        ${loadingBanner("Verifying admin session...")}
      </div>
    `
  });

  try {
    const session = await api.verifyAdminSession();
    if (!session) {
      navigate("/admin/login", { replace: true });
      return;
    }
  } catch (err) {
    renderLayout({
      activePath: "/admin/certificates",
      title: "Certificates",
      contentHtml: `
        <div class="alert alert-danger" role="alert">
          <p class="alert-title">Connection Error</p>
          <p class="alert-body">${escapeHtml(err.message || "Unable to verify admin session.")}</p>
        </div>
      `
    });
    return;
  }

  let activeFilter = "";
  let pendingFeedbackHtml = "";

  async function loadAndRender() {
    renderLayout({
      activePath: "/admin/certificates",
      title: "Certificates",
      contentHtml: `
        ${renderAdminToolbar("/admin/certificates")}
        <div class="page-header">
          <div>
            <h1 class="page-title">Certificates</h1>
            <p class="page-subtitle">View all issued digital certificates and revoke credentials when needed.</p>
          </div>
        </div>

        <div class="filter-bar" role="group" aria-label="Filter certificates by status">
          ${STATUS_FILTERS.map((status) => {
            const label = status || "All";
            const isActive = activeFilter === status;
            return `<button type="button" class="filter-pill ${isActive ? "active" : ""}" data-filter-status="${escapeHtml(status)}">${escapeHtml(label)}</button>`;
          }).join("")}
        </div>

        <div id="admin-certs-feedback" aria-live="polite">${pendingFeedbackHtml}</div>

        <div class="table-card" id="certificates-table-card">
          ${loadingBanner("Loading certificates...")}
        </div>
      `
    });

    pendingFeedbackHtml = "";

    document.querySelectorAll("[data-filter-status]").forEach((btn) => {
      btn.addEventListener("click", () => {
        activeFilter = btn.getAttribute("data-filter-status") || "";
        loadAndRender();
      });
    });

    const tableCard = document.getElementById("certificates-table-card");

    let certificates;
    try {
      certificates = await api.listCertificates(activeFilter);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        navigate("/admin/login", { replace: true });
        return;
      }
      tableCard.innerHTML = `
        <div style="padding:20px;">
          <div class="alert alert-danger" style="margin-top:0;" role="alert">
            <p class="alert-title">Failed to Load Certificates</p>
            <p class="alert-body">${escapeHtml(err.message || "Unable to load certificates.")}</p>
          </div>
        </div>
      `;
      return;
    }

    const rowsHtml = certificates.length
      ? certificates
          .map((cert) => {
            const isValid = cert.status === "Valid";
            return `
              <tr>
                <td class="mono">${escapeHtml(cert.certificateId)}</td>
                <td class="mono">${escapeHtml(cert.applicationId)}</td>
                <td>${escapeHtml(cert.name)}</td>
                <td>${escapeHtml(cert.phone)}</td>
                <td>${escapeHtml(cert.city)}</td>
                <td>${escapeHtml(cert.state)}</td>
                <td>${escapeHtml(formatDate(cert.issuedOn))}</td>
                <td>${statusBadge(cert.status)}</td>
                <td>
                  <button
                    type="button"
                    class="btn btn-outline-danger btn-sm"
                    data-action="revoke"
                    data-cert-id="${escapeHtml(cert.certificateId)}"
                    ${isValid ? "" : "disabled"}
                  >Revoke</button>
                </td>
              </tr>
            `;
          })
          .join("")
      : `
          <tr>
            <td colspan="9" style="text-align:center;color:var(--text-muted);padding:28px;">
              No certificates found${activeFilter ? ` with status "${escapeHtml(activeFilter)}"` : ""}.
            </td>
          </tr>
        `;

    tableCard.innerHTML = `
      <div class="table-responsive">
        <table>
          <thead>
            <tr>
              <th>Certificate ID</th>
              <th>Application ID</th>
              <th>Name</th>
              <th>Phone</th>
              <th>City</th>
              <th>State</th>
              <th>Issued On</th>
              <th>Status</th>
              <th>Action</th>
            </tr>
          </thead>
          <tbody id="certificates-tbody">
            ${rowsHtml}
          </tbody>
        </table>
      </div>
    `;

    const tbody = document.getElementById("certificates-tbody");
    tbody.addEventListener("click", async (event) => {
      const button = event.target.closest("button[data-action='revoke']");
      if (!button || button.disabled) return;

      const certId = button.getAttribute("data-cert-id");
      button.disabled = true;
      button.innerHTML = `<span class="spinner" aria-hidden="true"></span><span>Revoking...</span>`;

      try {
        const result = await api.revokeCertificate(certId);
        pendingFeedbackHtml = `
          <div class="alert alert-danger" style="margin-top:0;margin-bottom:18px;" role="status">
            <p class="alert-body">Certificate <span class="mono">${escapeHtml(result.certificateId)}</span> status changed to <strong>${escapeHtml(result.status)}</strong>.</p>
          </div>
        `;
        await loadAndRender();
      } catch (err) {
        if (err instanceof ApiError && err.status === 401) {
          navigate("/admin/login", { replace: true });
          return;
        }
        pendingFeedbackHtml = `
          <div class="alert alert-danger" style="margin-top:0;margin-bottom:18px;" role="alert">
            <p class="alert-body">${escapeHtml(err.message || "Failed to revoke certificate.")}</p>
          </div>
        `;
        await loadAndRender();
      }
    });
  }

  await loadAndRender();
}
