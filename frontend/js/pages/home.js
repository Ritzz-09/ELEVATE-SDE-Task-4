import { renderLayout } from "../layout.js";

export function renderHomePage() {
  renderLayout({
    activePath: "/",
    title: "CredVault",
    contentHtml: `
      <section class="hero-card">
        <div class="hero-badge">Trusted Digital Credentials</div>
        <h1 class="hero-title">CredVault</h1>
        <p class="hero-tagline">Certificate Issuing &amp; Verification Platform</p>
        <div class="hero-actions">
          <a href="/request" data-link class="btn btn-primary btn-lg">Request Certificate</a>
          <a href="/track" data-link class="btn btn-secondary btn-lg">Track Application</a>
          <a href="/verify" data-link class="btn btn-secondary btn-lg">Verify Certificate</a>
        </div>
      </section>

      <section class="feature-grid" aria-label="Platform capabilities">
        <div class="feature-card">
          <h3>Submit Requests Online</h3>
          <p>Citizens can submit certificate applications in seconds and receive a unique Application ID from the server.</p>
        </div>
        <div class="feature-card">
          <h3>Real-Time Status Tracking</h3>
          <p>Check live database status (Pending, Approved, or Rejected) anytime using your Application ID.</p>
        </div>
        <div class="feature-card">
          <h3>Instant Public Verification</h3>
          <p>Employers and institutions can verify certificate authenticity and revocation status in real time.</p>
        </div>
      </section>
    `
  });
}
