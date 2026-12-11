import { api } from "../api.js";
import { renderLayout } from "../layout.js";
import { escapeHtml, formatDate, loadingBanner, statusBadge } from "../utils.js";

export function renderVerifyPage() {
  renderLayout({
    activePath: "/verify",
    title: "Verify Certificate",
    contentHtml: `
      <div class="main-narrow">
        <div class="page-header">
          <div>
            <h1 class="page-title">Verify Certificate</h1>
            <p class="page-subtitle">Enter a Certificate ID to confirm its authenticity and issuance details.</p>
          </div>
        </div>

        <div class="card">
          <form id="verify-form" class="form-stack" novalidate>
            <div class="form-group">
              <label for="verify-id" class="form-label">Certificate ID <span class="required-mark">*</span></label>
              <div class="input-inline">
                <input
                  id="verify-id"
                  name="certificateId"
                  type="text"
                  class="form-control"
                  placeholder="e.g. CERT-0101"
                  required
                />
                <button type="submit" id="verify-submit-btn" class="btn btn-primary">Verify</button>
              </div>
              <div class="field-error" id="err-verify-id"></div>
            </div>
          </form>

          <div id="verify-result" aria-live="polite"></div>
        </div>
      </div>
    `
  });

  const form = document.getElementById("verify-form");
  const input = document.getElementById("verify-id");
  const submitBtn = document.getElementById("verify-submit-btn");
  const errorEl = document.getElementById("err-verify-id");
  const resultEl = document.getElementById("verify-result");

  async function runVerify() {
    const rawId = input.value.trim();
    if (!rawId) {
      errorEl.textContent = "Please enter a Certificate ID.";
      input.classList.add("is-invalid");
      resultEl.innerHTML = "";
      return;
    }

    errorEl.textContent = "";
    input.classList.remove("is-invalid");
    submitBtn.disabled = true;
    submitBtn.innerHTML = `<span class="spinner" aria-hidden="true"></span><span>Verifying...</span>`;
    resultEl.innerHTML = loadingBanner("Verifying certificate...");

    try {
      const certificate = await api.verifyCertificate(rawId);
      if (!certificate) {
        resultEl.innerHTML = `
          <div class="alert alert-danger" role="alert">
            <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:4px;">
              <p class="alert-title" style="margin:0;">Certificate Not Found</p>
              ${statusBadge("Not Found")}
            </div>
            <p class="alert-body">No certificate record matches ID <span class="mono">${escapeHtml(rawId)}</span>.</p>
          </div>
        `;
        return;
      }

      resultEl.innerHTML = `
        <div class="result-card">
          <div class="result-header">
            <span class="result-id">${escapeHtml(certificate.certificateId)}</span>
            ${statusBadge(certificate.status)}
          </div>
          <div class="detail-grid">
            <div>
              <div class="detail-item-label">Name</div>
              <div class="detail-item-value">${escapeHtml(certificate.name)}</div>
            </div>
            <div>
              <div class="detail-item-label">Phone</div>
              <div class="detail-item-value">${escapeHtml(certificate.phone)}</div>
            </div>
            <div>
              <div class="detail-item-label">Issued Date</div>
              <div class="detail-item-value">${escapeHtml(formatDate(certificate.issuedOn))}</div>
            </div>
            <div>
              <div class="detail-item-label">Status</div>
              <div class="detail-item-value">${escapeHtml(certificate.status)}</div>
            </div>
          </div>
        </div>
      `;
    } catch (err) {
      resultEl.innerHTML = `
        <div class="alert alert-danger" role="alert">
          <p class="alert-title">Verification Failed</p>
          <p class="alert-body">${escapeHtml(err.message || "Unable to verify certificate right now.")}</p>
        </div>
      `;
    } finally {
      submitBtn.disabled = false;
      submitBtn.textContent = "Verify";
    }
  }

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    runVerify();
  });

  const params = new URLSearchParams(window.location.search);
  const prefillId = params.get("id");
  if (prefillId) {
    input.value = prefillId;
    runVerify();
  }
}
