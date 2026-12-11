import { api } from "../api.js";
import { renderLayout } from "../layout.js";
import { escapeHtml, formatDate, loadingBanner, statusBadge } from "../utils.js";

export function renderTrackPage() {
  renderLayout({
    activePath: "/track",
    title: "Track Application",
    contentHtml: `
      <div class="main-narrow">
        <div class="page-header">
          <div>
            <h1 class="page-title">Track Application</h1>
            <p class="page-subtitle">Enter your Application ID to check your live review status.</p>
          </div>
        </div>

        <div class="card">
          <form id="track-form" class="form-stack" novalidate>
            <div class="form-group">
              <label for="track-id" class="form-label">Application ID <span class="required-mark">*</span></label>
              <div class="input-inline">
                <input
                  id="track-id"
                  name="applicationId"
                  type="text"
                  class="form-control"
                  placeholder="e.g. APP-0101"
                  required
                />
                <button type="submit" id="track-submit-btn" class="btn btn-primary">Track</button>
              </div>
              <div class="field-error" id="err-track-id"></div>
            </div>
          </form>

          <div id="track-result" aria-live="polite"></div>
        </div>
      </div>
    `
  });

  const form = document.getElementById("track-form");
  const input = document.getElementById("track-id");
  const submitBtn = document.getElementById("track-submit-btn");
  const errorEl = document.getElementById("err-track-id");
  const resultEl = document.getElementById("track-result");

  async function runLookup() {
    const rawId = input.value.trim();
    if (!rawId) {
      errorEl.textContent = "Please enter an Application ID.";
      input.classList.add("is-invalid");
      resultEl.innerHTML = "";
      return;
    }

    errorEl.textContent = "";
    input.classList.remove("is-invalid");
    submitBtn.disabled = true;
    submitBtn.innerHTML = `<span class="spinner" aria-hidden="true"></span><span>Tracking...</span>`;
    resultEl.innerHTML = loadingBanner("Looking up application status...");

    try {
      const application = await api.trackApplication(rawId);
      if (!application) {
        resultEl.innerHTML = `
          <div class="alert alert-danger" role="alert">
            <p class="alert-title">Application Not Found</p>
            <p class="alert-body">No application exists with ID <span class="mono">${escapeHtml(rawId)}</span>. Please verify the ID and try again.</p>
          </div>
        `;
        return;
      }

      const rejectionRow = application.rejectionReason
        ? `
          <div style="grid-column: 1 / -1;">
            <div class="detail-item-label">Rejection Reason</div>
            <div class="detail-item-value">${escapeHtml(application.rejectionReason)}</div>
          </div>
        `
        : "";

      resultEl.innerHTML = `
        <div class="result-card">
          <div class="result-header">
            <span class="result-id">${escapeHtml(application.applicationId)}</span>
            ${statusBadge(application.status)}
          </div>
          <div class="detail-grid">
            <div>
              <div class="detail-item-label">Name</div>
              <div class="detail-item-value">${escapeHtml(application.name)}</div>
            </div>
            <div>
              <div class="detail-item-label">Status</div>
              <div class="detail-item-value">${escapeHtml(application.status)}</div>
            </div>
            <div>
              <div class="detail-item-label">Submission Date</div>
              <div class="detail-item-value">${escapeHtml(formatDate(application.submittedAt))}</div>
            </div>
            <div>
              <div class="detail-item-label">Location</div>
              <div class="detail-item-value">${escapeHtml(application.city)}, ${escapeHtml(application.state)}</div>
            </div>
            ${rejectionRow}
          </div>
        </div>
      `;
    } catch (err) {
      resultEl.innerHTML = `
        <div class="alert alert-danger" role="alert">
          <p class="alert-title">Lookup Failed</p>
          <p class="alert-body">${escapeHtml(err.message || "Unable to fetch application status.")}</p>
        </div>
      `;
    } finally {
      submitBtn.disabled = false;
      submitBtn.textContent = "Track";
    }
  }

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    runLookup();
  });

  const params = new URLSearchParams(window.location.search);
  const prefillId = params.get("id");
  if (prefillId) {
    input.value = prefillId;
    runLookup();
  }
}
