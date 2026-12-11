import { ApiError, api } from "../api.js";
import { renderAdminToolbar, renderLayout } from "../layout.js";
import { navigate } from "../router.js";
import { escapeHtml, formatShortDate, loadingBanner, statusBadge } from "../utils.js";

const STATUS_FILTERS = ["", "Pending", "Approved", "Rejected"];

export async function renderAdminApplicationsPage() {
  renderLayout({
    activePath: "/admin/applications",
    title: "Applications",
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
      activePath: "/admin/applications",
      title: "Applications",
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
      activePath: "/admin/applications",
      title: "Applications",
      contentHtml: `
        ${renderAdminToolbar("/admin/applications")}
        <div class="page-header">
          <div>
            <h1 class="page-title">Applications</h1>
            <p class="page-subtitle">Review incoming certificate requests and approve or reject applications.</p>
          </div>
        </div>

        <div class="filter-bar" role="group" aria-label="Filter applications by status">
          ${STATUS_FILTERS.map((status) => {
            const label = status || "All";
            const isActive = activeFilter === status;
            return `<button type="button" class="filter-pill ${isActive ? "active" : ""}" data-filter-status="${escapeHtml(status)}">${escapeHtml(label)}</button>`;
          }).join("")}
        </div>

        <div id="admin-apps-feedback" aria-live="polite">${pendingFeedbackHtml}</div>

        <div class="table-card" id="applications-table-card">
          ${loadingBanner("Loading applications...")}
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

    const tableCard = document.getElementById("applications-table-card");

    let applications;
    try {
      applications = await api.listApplications(activeFilter);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        navigate("/admin/login", { replace: true });
        return;
      }
      tableCard.innerHTML = `
        <div style="padding:20px;">
          <div class="alert alert-danger" style="margin-top:0;" role="alert">
            <p class="alert-title">Failed to Load Applications</p>
            <p class="alert-body">${escapeHtml(err.message || "Unable to load applications.")}</p>
          </div>
        </div>
      `;
      return;
    }

    const rowsHtml = applications.length
      ? applications
          .map((app) => {
            const isPending = app.status === "Pending";
            return `
              <tr>
                <td class="mono">${escapeHtml(app.applicationId)}</td>
                <td>${escapeHtml(app.name)}</td>
                <td>${escapeHtml(app.phone)}</td>
                <td>${escapeHtml(app.gender)}</td>
                <td>${escapeHtml(app.city)}</td>
                <td>${escapeHtml(app.state)}</td>
                <td>${escapeHtml(formatShortDate(app.submittedAt))}</td>
                <td>${statusBadge(app.status)}</td>
                <td>
                  <div class="action-group">
                    <button
                      type="button"
                      class="btn btn-success btn-sm"
                      data-action="issue"
                      data-app-id="${escapeHtml(app.applicationId)}"
                      ${isPending ? "" : "disabled"}
                    >Issue</button>
                    <button
                      type="button"
                      class="btn btn-outline-danger btn-sm"
                      data-action="reject"
                      data-app-id="${escapeHtml(app.applicationId)}"
                      ${isPending ? "" : "disabled"}
                    >Reject</button>
                  </div>
                </td>
              </tr>
            `;
          })
          .join("")
      : `
          <tr>
            <td colspan="9" style="text-align:center;color:var(--text-muted);padding:28px;">
              No applications found${activeFilter ? ` with status "${escapeHtml(activeFilter)}"` : ""}.
            </td>
          </tr>
        `;

    tableCard.innerHTML = `
      <div class="table-responsive">
        <table>
          <thead>
            <tr>
              <th>Application ID</th>
              <th>Name</th>
              <th>Phone</th>
              <th>Gender</th>
              <th>City</th>
              <th>State</th>
              <th>Submitted</th>
              <th>Status</th>
              <th>Action</th>
            </tr>
          </thead>
          <tbody id="applications-tbody">
            ${rowsHtml}
          </tbody>
        </table>
      </div>
    `;

    const tbody = document.getElementById("applications-tbody");
    tbody.addEventListener("click", async (event) => {
      const button = event.target.closest("button[data-action]");
      if (!button || button.disabled) return;

      const action = button.getAttribute("data-action");
      const appId = button.getAttribute("data-app-id");
      const rowButtons = button.closest("tr").querySelectorAll("button[data-action]");
      rowButtons.forEach((btn) => {
        btn.disabled = true;
      });
      button.innerHTML = `<span class="spinner" aria-hidden="true"></span><span>${action === "issue" ? "Issuing..." : "Rejecting..."}</span>`;

      try {
        if (action === "issue") {
          const result = await api.issueApplication(appId);
          pendingFeedbackHtml = `
            <div class="alert alert-success" style="margin-top:0;margin-bottom:18px;" role="status">
              <p class="alert-body">
                Application <span class="mono">${escapeHtml(result.applicationId)}</span> approved and certificate
                <span class="mono">${escapeHtml(result.certificateId)}</span> issued.
              </p>
            </div>
          `;
        } else if (action === "reject") {
          const result = await api.rejectApplication(appId);
          pendingFeedbackHtml = `
            <div class="alert alert-info" style="margin-top:0;margin-bottom:18px;" role="status">
              <p class="alert-body">Application <span class="mono">${escapeHtml(result.applicationId)}</span> has been rejected.</p>
            </div>
          `;
        }
        await loadAndRender();
      } catch (err) {
        if (err instanceof ApiError && err.status === 401) {
          navigate("/admin/login", { replace: true });
          return;
        }
        pendingFeedbackHtml = `
          <div class="alert alert-danger" style="margin-top:0;margin-bottom:18px;" role="alert">
            <p class="alert-body">${escapeHtml(err.message || "Action failed. Please try again.")}</p>
          </div>
        `;
        await loadAndRender();
      }
    });
  }

  await loadAndRender();
}
