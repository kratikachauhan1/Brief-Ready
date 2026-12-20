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

  // Requirement Review
  updateRequirement: (projectId, requirementId, payload) =>
    request(`/projects/${projectId}/requirements/${requirementId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  resolveConflict: (projectId, requirementId, payload) =>
    request(`/projects/${projectId}/requirements/${requirementId}/resolve-conflict`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  approveRequirement: (projectId, requirementId, payload) =>
    request(`/projects/${projectId}/requirements/${requirementId}/approve`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  // Checklist
  getChecklist: (projectId) => request(`/projects/${projectId}/checklist`),
  updateChecklist: (projectId, items) =>
    request(`/projects/${projectId}/checklist`, {
      method: "PUT",
      body: JSON.stringify({ items }),
    }),

  // Client Questions
  listQuestions: (projectId) => request(`/projects/${projectId}/questions`),
  generateQuestions: (projectId) =>
    request(`/projects/${projectId}/questions/generate`, {
      method: "POST",
    }),
  createQuestion: (projectId, payload) =>
    request(`/projects/${projectId}/questions`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateQuestion: (projectId, questionId, payload) =>
    request(`/projects/${projectId}/questions/${questionId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deleteQuestion: (projectId, questionId) =>
    request(`/projects/${projectId}/questions/${questionId}`, {
      method: "DELETE",
    }),

  // Project Brief & PDF Export
  getBrief: (projectId) => request(`/projects/${projectId}/brief`),
  updateBrief: (projectId, payload) =>
    request(`/projects/${projectId}/brief`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  approveBrief: (projectId, payload) =>
    request(`/projects/${projectId}/brief/approve`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getBriefPdfUrl: (projectId) => `${API_BASE_URL}/projects/${projectId}/brief/pdf`,

  // Google Meet
  getGoogleMeetStatus: () => request("/integrations/google-meet/status"),
  getGoogleMeetAuthUrl: () => request("/integrations/google-meet/auth-url"),
  disconnectGoogleMeet: () =>
    request("/integrations/google-meet/disconnect", {
      method: "POST",
    }),
  listGoogleMeetings: () => request("/integrations/google-meet/meetings"),
  listGoogleCalendarEvents: () =>
    request("/integrations/google-meet/calendar-events"),
  importGoogleMeeting: (payload) =>
    request("/integrations/google-meet/import", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
};
