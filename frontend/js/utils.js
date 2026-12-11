export function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

export function normalizeLookupId(rawValue) {
  return String(rawValue ?? "")
    .trim()
    .replace(/^#+/, "")
    .toUpperCase();
}

export function formatDate(value) {
  if (!value) return "—";
  const str = String(value);
  if (/^\d{4}-\d{2}-\d{2}$/.test(str)) {
    return str;
  }
  const date = new Date(str);
  if (Number.isNaN(date.getTime())) {
    return str;
  }
  return date.toLocaleString(undefined, {
    year: "numeric",
    month: "short",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit"
  });
}

export function formatShortDate(value) {
  if (!value) return "—";
  const str = String(value);
  if (/^\d{4}-\d{2}-\d{2}/.test(str)) {
    return str.slice(0, 10);
  }
  return formatDate(value);
}

export function statusBadge(status) {
  const map = {
    Approved: "badge-success",
    Valid: "badge-success",
    Pending: "badge-warning",
    Rejected: "badge-danger",
    Revoked: "badge-danger",
    "Not Found": "badge-neutral"
  };
  const cls = map[status] || "badge-neutral";
  return `<span class="badge ${cls}">${escapeHtml(status)}</span>`;
}

export function loadingBanner(message = "Loading...") {
  return `
    <div class="loading-state" role="status" aria-live="polite">
      <span class="spinner" aria-hidden="true"></span>
      <span>${escapeHtml(message)}</span>
    </div>
  `;
}
