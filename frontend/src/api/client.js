export const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || "/api"
).replace(/\/+$/, "");

async function request(path, options = {}) {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    },
    ...options,
  });

  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    try {
      const errorData = await response.json();
      if (typeof errorData.detail === "string") {
        message = errorData.detail;
      } else if (Array.isArray(errorData.detail) && errorData.detail.length > 0) {
        message = errorData.detail
          .map((item) => item.msg || String(item))
          .join(", ");
      }
    } catch {
      // Keep fallback message when response body is not JSON.
    }
    const err = new Error(message);
    err.status = response.status;
    throw err;
  }

  return response.json();
}

export const api = {
  getHealth: () => request("/health"),
  getDashboardStats: () => request("/dashboard/stats"),
  listProjects: (params = {}) => {
    const query = new URLSearchParams();
    if (params.search) query.set("search", params.search);
    if (params.projectType && params.projectType !== "all") {
      query.set("project_type", params.projectType);
    }
    const qs = query.toString();
    return request(`/projects${qs ? `?${qs}` : ""}`);
  },
  getProject: (id) => request(`/projects/${id}`),
  createProject: (payload) =>
    request("/projects", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateProject: (id, payload) =>
    request(`/projects/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deleteProject: (id) =>
    request(`/projects/${id}`, {
      method: "DELETE",
    }),
  listSources: (projectId) => request(`/projects/${projectId}/sources`),
  saveSource: (projectId, payload) =>
    request(`/projects/${projectId}/sources`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  analyzeSource: (projectId, sourceId) =>
    request(`/projects/${projectId}/sources/${sourceId}/analyze`, {
      method: "POST",
    }),
  getGoogleMeetStatus: () => request("/integrations/google-meet/status"),
  getGoogleMeetAuthUrl: () => request("/integrations/google-meet/auth-url"),
  disconnectGoogleMeet: () =>
    request("/integrations/google-meet/disconnect", {
      method: "POST",
    }),
  listGoogleMeetings: () => request("/integrations/google-meet/meetings"),
  importGoogleMeeting: (payload) =>
    request("/integrations/google-meet/import", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
};
