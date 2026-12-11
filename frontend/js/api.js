/**
 * CredVault REST API Client
 * Connects the frontend directly to the Python/SQLite backend API.
 */
import { normalizeLookupId } from "./utils.js";

const AUTH_TOKEN_KEY = "credvault_admin_token";
const AUTH_USER_KEY = "credvault_admin_user";

export class ApiError extends Error {
  constructor(status, message, errors = null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.errors = errors;
  }
}

function getApiBase() {
  return window.CREDVAULT_API_BASE || "";
}

function getStoredToken() {
  try {
    return localStorage.getItem(AUTH_TOKEN_KEY) || "";
  } catch {
    return "";
  }
}

function getStoredUsername() {
  try {
    return localStorage.getItem(AUTH_USER_KEY) || "";
  } catch {
    return "";
  }
}

function saveAdminAuth(token, username) {
  try {
    if (token) {
      localStorage.setItem(AUTH_TOKEN_KEY, token);
    }
    if (username) {
      localStorage.setItem(AUTH_USER_KEY, username);
    }
  } catch {
    // Ignore storage errors if disabled
  }
}

function clearAdminAuth() {
  try {
    localStorage.removeItem(AUTH_TOKEN_KEY);
    localStorage.removeItem(AUTH_USER_KEY);
  } catch {
    // Ignore storage errors
  }
}

async function request(path, { method = "GET", body = undefined, auth = false, allowNotFound = false } = {}) {
  const headers = {};
  if (body !== undefined) {
    headers["Content-Type"] = "application/json";
  }
  if (auth) {
    const token = getStoredToken();
    if (token) {
      headers["Authorization"] = `Bearer ${token}`;
    }
  }

  let response;
  try {
    response = await fetch(`${getApiBase()}${path}`, {
      method,
      headers,
      credentials: "include",
      body: body !== undefined ? JSON.stringify(body) : undefined
    });
  } catch {
    throw new ApiError(0, "Unable to reach the backend server. Please ensure the server is running.");
  }

  let payload = null;
  const contentType = response.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    try {
      payload = await response.json();
    } catch {
      payload = null;
    }
  }

  if (allowNotFound && response.status === 404) {
    return null;
  }

  if (!response.ok) {
    if (auth && response.status === 401) {
      clearAdminAuth();
    }
    const message = (payload && payload.message) || `Request failed with status ${response.status}`;
    const errors = (payload && payload.errors) || null;
    throw new ApiError(response.status, message, errors);
  }

  return payload;
}

export const api = {
  async submitApplication({ name, phone, gender, city, state }) {
    return request("/api/applications", {
      method: "POST",
      body: { name, phone, gender, city, state }
    });
  },

  async trackApplication(rawApplicationId) {
    const lookupId = normalizeLookupId(rawApplicationId);
    if (!lookupId) return null;
    return request(`/api/applications/track/${encodeURIComponent(lookupId)}`, {
      method: "GET",
      allowNotFound: true
    });
  },

  async verifyCertificate(rawCertificateId) {
    const lookupId = normalizeLookupId(rawCertificateId);
    if (!lookupId) return null;
    return request(`/api/certificates/verify/${encodeURIComponent(lookupId)}`, {
      method: "GET",
      allowNotFound: true
    });
  },

  async adminLogin(username, password) {
    const data = await request("/api/admin/login", {
      method: "POST",
      body: { username, password }
    });
    saveAdminAuth(data.token, data.username);
    return data;
  },

  async adminLogout() {
    clearAdminAuth();
    try {
      await request("/api/admin/logout", { method: "POST" });
    } catch {
      // Even if network fails, local session is cleared
    }
  },

  async verifyAdminSession() {
    try {
      const data = await request("/api/admin/session", { method: "GET", auth: true });
      if (data && data.authenticated) {
        if (data.username) {
          saveAdminAuth("", data.username);
        }
        return data;
      }
      clearAdminAuth();
      return null;
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        clearAdminAuth();
        return null;
      }
      throw err;
    }
  },

  isAdminLoggedIn() {
    return Boolean(getStoredToken());
  },

  getAdminUsername() {
    return getStoredUsername() || "admin";
  },

  async listApplications(statusFilter = "") {
    const qs = statusFilter ? `?status=${encodeURIComponent(statusFilter)}` : "";
    const data = await request(`/api/admin/applications${qs}`, {
      method: "GET",
      auth: true
    });
    return data.applications || [];
  },

  async issueApplication(applicationId) {
    return request(`/api/admin/applications/${encodeURIComponent(applicationId)}/approve`, {
      method: "PATCH",
      auth: true
    });
  },

  async rejectApplication(applicationId, reason = undefined) {
    const body = reason ? { reason } : undefined;
    return request(`/api/admin/applications/${encodeURIComponent(applicationId)}/reject`, {
      method: "PATCH",
      body,
      auth: true
    });
  },

  async listCertificates(statusFilter = "") {
    const qs = statusFilter ? `?status=${encodeURIComponent(statusFilter)}` : "";
    const data = await request(`/api/admin/certificates${qs}`, {
      method: "GET",
      auth: true
    });
    return data.certificates || [];
  },

  async revokeCertificate(certificateId) {
    return request(`/api/admin/certificates/${encodeURIComponent(certificateId)}/revoke`, {
      method: "GET",
      auth: true
    });
  }
};
