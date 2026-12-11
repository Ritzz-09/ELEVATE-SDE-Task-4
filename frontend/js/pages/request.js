import { ApiError, api } from "../api.js";
import { US_STATES } from "../data.js";
import { renderLayout } from "../layout.js";
import { escapeHtml, formatDate } from "../utils.js";

export function renderRequestPage() {
  const stateOptions = US_STATES.map(
    (state) => `<option value="${escapeHtml(state)}">${escapeHtml(state)}</option>`
  ).join("");

  renderLayout({
    activePath: "/request",
    title: "Request Certificate",
    contentHtml: `
      <div class="main-narrow">
        <div class="page-header">
          <div>
            <h1 class="page-title">Request Certificate</h1>
            <p class="page-subtitle">Fill out your details below to apply for a digital certificate.</p>
          </div>
        </div>

        <div class="card">
          <form id="request-form" class="form-stack" novalidate>
            <div class="form-group">
              <label for="req-name" class="form-label">Name <span class="required-mark">*</span></label>
              <input id="req-name" name="name" type="text" class="form-control" placeholder="e.g. Jordan Taylor" required />
              <div class="field-error" id="err-name"></div>
            </div>

            <div class="form-group">
              <label for="req-phone" class="form-label">Phone <span class="required-mark">*</span></label>
              <input id="req-phone" name="phone" type="tel" class="form-control" placeholder="e.g. (415) 555-0192" required />
              <div class="field-error" id="err-phone"></div>
            </div>

            <div class="form-group">
              <span class="form-label">Gender <span class="required-mark">*</span></span>
              <div class="radio-group" role="radiogroup" aria-label="Gender">
                <label class="radio-option">
                  <input type="radio" name="gender" value="Male" />
                  <span>Male</span>
                </label>
                <label class="radio-option">
                  <input type="radio" name="gender" value="Female" />
                  <span>Female</span>
                </label>
                <label class="radio-option">
                  <input type="radio" name="gender" value="Other" />
                  <span>Other</span>
                </label>
              </div>
              <div class="field-error" id="err-gender"></div>
            </div>

            <div class="form-row">
              <div class="form-group">
                <label for="req-city" class="form-label">City <span class="required-mark">*</span></label>
                <input id="req-city" name="city" type="text" class="form-control" placeholder="e.g. Seattle" required />
                <div class="field-error" id="err-city"></div>
              </div>

              <div class="form-group">
                <label for="req-state" class="form-label">State <span class="required-mark">*</span></label>
                <select id="req-state" name="state" class="form-control" required>
                  <option value="">Select a state</option>
                  ${stateOptions}
                </select>
                <div class="field-error" id="err-state"></div>
              </div>
            </div>

            <div>
              <button type="submit" id="request-submit-btn" class="btn btn-primary btn-lg">Submit</button>
            </div>
          </form>

          <div id="request-result" aria-live="polite"></div>
        </div>
      </div>
    `
  });

  const form = document.getElementById("request-form");
  const submitBtn = document.getElementById("request-submit-btn");
  const resultEl = document.getElementById("request-result");

  function setFieldErrors(errors) {
    const fields = ["name", "phone", "gender", "city", "state"];
    const inputs = {
      name: document.getElementById("req-name"),
      phone: document.getElementById("req-phone"),
      city: document.getElementById("req-city"),
      state: document.getElementById("req-state")
    };

    for (const field of fields) {
      const msg = errors[field] || "";
      document.getElementById(`err-${field}`).textContent = msg;
      if (inputs[field]) {
        inputs[field].classList.toggle("is-invalid", Boolean(msg));
      }
    }
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();

    const nameInput = document.getElementById("req-name");
    const phoneInput = document.getElementById("req-phone");
    const cityInput = document.getElementById("req-city");
    const stateSelect = document.getElementById("req-state");
    const genderChecked = form.querySelector('input[name="gender"]:checked');

    const values = {
      name: nameInput.value.trim(),
      phone: phoneInput.value.trim(),
      gender: genderChecked ? genderChecked.value : "",
      city: cityInput.value.trim(),
      state: stateSelect.value.trim()
    };

    const phoneDigits = (values.phone.match(/\d/g) || []).length;
    const errors = {
      name: values.name ? "" : "Name is required.",
      phone: !values.phone
        ? "Phone number is required."
        : !/^[+\d\s().-]+$/.test(values.phone) || phoneDigits < 7 || phoneDigits > 15
          ? "Enter a valid phone number (7 to 15 digits)."
          : "",
      gender: values.gender ? "" : "Please select a gender.",
      city: values.city ? "" : "City is required.",
      state: values.state ? "" : "Please select a state."
    };

    setFieldErrors(errors);

    if (Object.values(errors).some(Boolean)) {
      resultEl.innerHTML = "";
      return;
    }

    submitBtn.disabled = true;
    submitBtn.innerHTML = `<span class="spinner" aria-hidden="true"></span><span>Submitting...</span>`;
    resultEl.innerHTML = "";

    try {
      const created = await api.submitApplication(values);
      form.reset();
      setFieldErrors({});

      resultEl.innerHTML = `
        <div class="alert alert-success" role="status">
          <p class="alert-title">Application submitted successfully!</p>
          <p class="alert-body">
            Application ID: <span class="mono">${escapeHtml(created.applicationId)}</span>
            &middot; Status: <strong>${escapeHtml(created.status)}</strong>
            &middot; Submitted: ${escapeHtml(formatDate(created.submittedAt))}
          </p>
          <div class="alert-actions">
            <a href="/track?id=${encodeURIComponent(created.applicationId)}" data-link class="btn btn-secondary btn-sm">
              Track Application
            </a>
          </div>
        </div>
      `;
    } catch (err) {
      if (err instanceof ApiError && err.errors) {
        setFieldErrors(err.errors);
      }
      resultEl.innerHTML = `
        <div class="alert alert-danger" role="alert">
          <p class="alert-title">Submission Failed</p>
          <p class="alert-body">${escapeHtml(err.message || "Unable to submit application. Please try again.")}</p>
        </div>
      `;
    } finally {
      submitBtn.disabled = false;
      submitBtn.textContent = "Submit";
    }
  });
}
