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
  getDashboardOverview: () => request("/dashboard/overview"),

  // Workspace
  getWorkspace: () => request("/workspace"),
  updateWorkspace: (payload) =>
    request("/workspace", {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  // Clients
  listClients: (search = "") => {
    const qs = search ? `?search=${encodeURIComponent(search)}` : "";
    return request(`/clients${qs}`);
  },
  getClient: (id) => request(`/clients/${id}`),
  createClient: (payload) =>
    request("/clients", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateClient: (id, payload) =>
    request(`/clients/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deleteClient: (id) =>
    request(`/clients/${id}`, {
      method: "DELETE",
    }),
  createClientLink: (clientId, payload) =>
    request(`/clients/${clientId}/links`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  // Projects
  listProjects: (params = {}) => {
    const query = new URLSearchParams();
    if (params.search) query.set("search", params.search);
    if (params.projectType && params.projectType !== "all") {
      query.set("project_type", params.projectType);
    }
    if (params.clientId && params.clientId !== "all") {
      query.set("client_id", params.clientId);
    }
    if (params.status && params.status !== "all") {
      query.set("status", params.status);
    }
    if (params.priority && params.priority !== "all") {
      query.set("priority", params.priority);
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

  // Sources & AI Extraction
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

  // Milestones
  listMilestones: (projectId) => request(`/projects/${projectId}/milestones`),
  createMilestone: (projectId, payload) =>
    request(`/projects/${projectId}/milestones`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateMilestone: (projectId, milestoneId, payload) =>
    request(`/projects/${projectId}/milestones/${milestoneId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deleteMilestone: (projectId, milestoneId) =>
    request(`/projects/${projectId}/milestones/${milestoneId}`, {
      method: "DELETE",
    }),

  // Tasks
  listTasks: (params = {}) => {
    const query = new URLSearchParams();
    if (params.projectId && params.projectId !== "all") {
      query.set("project_id", params.projectId);
    }
    if (params.status && params.status !== "all") {
      query.set("status", params.status);
    }
    if (params.priority && params.priority !== "all") {
      query.set("priority", params.priority);
    }
    if (params.overdue) query.set("overdue", "true");
    if (params.search) query.set("search", params.search);
    const qs = query.toString();
    return request(`/tasks${qs ? `?${qs}` : ""}`);
  },
  createTask: (payload) =>
    request("/tasks", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateTask: (taskId, payload) =>
    request(`/tasks/${taskId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deleteTask: (taskId) =>
    request(`/tasks/${taskId}`, {
      method: "DELETE",
    }),
  listProjectTasks: (projectId) => request(`/projects/${projectId}/tasks`),
  createProjectTask: (projectId, payload) =>
    request(`/projects/${projectId}/tasks`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateProjectTask: (projectId, taskId, payload) =>
    request(`/projects/${projectId}/tasks/${taskId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deleteProjectTask: (projectId, taskId) =>
    request(`/projects/${projectId}/tasks/${taskId}`, {
      method: "DELETE",
    }),

  // Client Feedback
  listFeedback: (projectId) => request(`/projects/${projectId}/feedback`),
  createFeedback: (projectId, payload) =>
    request(`/projects/${projectId}/feedback`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateFeedback: (projectId, feedbackId, payload) =>
    request(`/projects/${projectId}/feedback/${feedbackId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deleteFeedback: (projectId, feedbackId) =>
    request(`/projects/${projectId}/feedback/${feedbackId}`, {
      method: "DELETE",
    }),

  // Decisions & Commitments
  listCommitments: (projectId) => request(`/projects/${projectId}/commitments`),
  createCommitment: (projectId, payload) =>
    request(`/projects/${projectId}/commitments`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateCommitment: (projectId, commitmentId, payload) =>
    request(`/projects/${projectId}/commitments/${commitmentId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deleteCommitment: (projectId, commitmentId) =>
    request(`/projects/${projectId}/commitments/${commitmentId}`, {
      method: "DELETE",
    }),

  // Documents & Links
  listProjectLinks: (projectId) => request(`/projects/${projectId}/links`),
  createProjectLink: (projectId, payload) =>
    request(`/projects/${projectId}/links`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  deleteLink: (linkId) =>
    request(`/links/${linkId}`, {
      method: "DELETE",
    }),

  // Activity History
  listProjectActivity: (projectId, limit = 100) =>
    request(`/projects/${projectId}/activity?limit=${limit}`),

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

  // Meetings & Post-Meeting Faster-Whisper Transcription
  listMeetings: (params = {}) => {
    const query = new URLSearchParams();
    if (params.projectId && params.projectId !== "all") {
      query.set("project_id", params.projectId);
    }
    if (params.clientId && params.clientId !== "all") {
      query.set("client_id", params.clientId);
    }
    if (params.status && params.status !== "all") {
      query.set("status", params.status);
    }
    const qs = query.toString();
    return request(`/meetings${qs ? `?${qs}` : ""}`);
  },
  scheduleMeeting: (payload) =>
    request("/meetings", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  refreshMeetingLink: (meetingId) =>
    request(`/meetings/${meetingId}/refresh-link`, {
      method: "POST",
    }),
  updateMeeting: (meetingId, payload) =>
    request(`/meetings/${meetingId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deleteMeeting: (meetingId) =>
    request(`/meetings/${meetingId}`, {
      method: "DELETE",
    }),
  getMeeting: (meetingId) => request(`/meetings/${meetingId}`),
  getMeetingTranscript: (meetingId) =>
    request(`/meetings/${meetingId}/transcript`),
  getMeetingJobStatus: (meetingId) =>
    request(`/meetings/${meetingId}/transcription/status`),
  uploadMeetingRecording: async (meetingId, formData) => {
    const response = await fetch(`${API_BASE_URL}/meetings/${meetingId}/upload-recording`, {
      method: "POST",
      body: formData,
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      const err = new Error(data.detail || `Upload failed (${response.status})`);
      err.status = response.status;
      throw err;
    }
    return data;
  },
  retryMeetingTranscription: (meetingId, runGemini = true) =>
    request(`/meetings/${meetingId}/transcription/retry?run_gemini=${runGemini ? "true" : "false"}`, {
      method: "POST",
    }),
  stopMeetingTranscription: (meetingId, runGemini = true) =>
    request(
      `/meetings/${meetingId}/transcription/stop?run_gemini=${runGemini ? "true" : "false"}`,
      { method: "POST" }
    ),
  getTranscriptionConfig: () => request("/transcription/config"),
  getWhisperModelStatus: () => request("/transcription/model/status"),
  prepareWhisperModel: () =>
    request("/transcription/model/prepare", { method: "POST" }),
  createExtensionPairingCode: () =>
    request("/extension/pairing-code", { method: "POST" }),
  listExtensionDevices: () => request("/extension/devices"),
  revokeExtensionDevice: (deviceId) =>
    request(`/extension/devices/${deviceId}`, { method: "DELETE" }),

  // Manual Transcript Import (.txt, .docx, .vtt) & Approval Queue
  listTranscripts: (params = {}) => {
    const query = new URLSearchParams();
    if (params.projectId) query.set("project_id", params.projectId);
    if (params.clientId) query.set("client_id", params.clientId);
    const qs = query.toString();
    return request(`/transcripts${qs ? `?${qs}` : ""}`);
  },
  getTranscript: (sourceId) => request(`/transcripts/${sourceId}`),
  importTranscriptFile: async (formData) => {
    const response = await fetch(`${API_BASE_URL}/transcripts/import`, {
      method: "POST",
      body: formData,
    });
    if (!response.ok) {
      let message = `Upload failed (${response.status})`;
      try {
        const errData = await response.json();
        if (typeof errData.detail === "string") message = errData.detail;
      } catch {
        // ignore non-JSON body
      }
      const err = new Error(message);
      err.status = response.status;
      throw err;
    }
    return response.json();
  },
  importTranscriptText: (payload) =>
    request("/transcripts/import-text", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  extractTranscript: (sourceId) =>
    request(`/transcripts/${sourceId}/extract`, { method: "POST" }),
  editSuggestion: (suggestionId, payload) =>
    request(`/transcripts/suggestions/${suggestionId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  approveSuggestion: (suggestionId, payload = null) =>
    request(`/transcripts/suggestions/${suggestionId}/approve`, {
      method: "POST",
      ...(payload ? { body: JSON.stringify(payload) } : {}),
    }),
  dismissSuggestion: (suggestionId) =>
    request(`/transcripts/suggestions/${suggestionId}/dismiss`, {
      method: "POST",
    }),

  // Round 3: Audio Recording Upload & Intelligence
  listAudioRecordings: (projectId = null) => {
    const qs = projectId ? `?project_id=${encodeURIComponent(projectId)}` : "";
    return request(`/audio${qs}`);
  },
  getAudioRecording: (recordingId) => request(`/audio/${recordingId}`),
  uploadAudioRecordingWithProgress: (formData, onProgress) =>
    new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open("POST", `${API_BASE_URL}/audio/upload`);
      xhr.upload.onprogress = (ev) => {
        if (ev.lengthComputable && typeof onProgress === "function") {
          onProgress(Math.round((ev.loaded / ev.total) * 100));
        }
      };
      xhr.onload = () => {
        let data = {};
        try {
          data = JSON.parse(xhr.responseText || "{}");
        } catch {
          // ignore
        }
        if (xhr.status >= 200 && xhr.status < 300) {
          resolve(data);
        } else {
          const err = new Error(data.detail || `Audio upload failed (${xhr.status})`);
          err.status = xhr.status;
          reject(err);
        }
      };
      xhr.onerror = () => reject(new Error("Network error during audio upload."));
      xhr.send(formData);
    }),
  retryAudioRecording: (recordingId, runGemini = true) =>
    request(`/audio/${recordingId}/retry?run_gemini=${runGemini ? "true" : "false"}`, {
      method: "POST",
    }),
  extractAudioRecording: (recordingId) =>
    request(`/audio/${recordingId}/extract`, { method: "POST" }),
  deleteAudioRecording: (recordingId) =>
    request(`/audio/${recordingId}`, { method: "DELETE" }),
  getAudioStreamUrl: (recordingId) => `${API_BASE_URL}/audio/${recordingId}/stream`,
  getAudioDownloadUrl: (recordingId) => `${API_BASE_URL}/audio/${recordingId}/download`,

  // Round 3: WhatsApp Chat Import & Intelligence
  listWhatsAppImports: (projectId = null) => {
    const qs = projectId ? `?project_id=${encodeURIComponent(projectId)}` : "";
    return request(`/whatsapp${qs}`);
  },
  getWhatsAppImport: (importId) => request(`/whatsapp/${importId}`),
  previewWhatsAppFile: async (formData) => {
    const response = await fetch(`${API_BASE_URL}/whatsapp/preview`, {
      method: "POST",
      body: formData,
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      const err = new Error(data.detail || `Preview failed (${response.status})`);
      err.status = response.status;
      throw err;
    }
    return data;
  },
  importWhatsAppFile: async (formData) => {
    const response = await fetch(`${API_BASE_URL}/whatsapp/import`, {
      method: "POST",
      body: formData,
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      const err = new Error(data.detail || `Import failed (${response.status})`);
      err.status = response.status;
      throw err;
    }
    return data;
  },
  analyzeWhatsAppImport: (importId) =>
    request(`/whatsapp/${importId}/analyze`, { method: "POST" }),
  deleteWhatsAppImport: (importId) =>
    request(`/whatsapp/${importId}`, { method: "DELETE" }),

  // Round 3: Unified Timeline, Scope Change & Conflict Intelligence
  getIntelligenceOverview: (projectId) =>
    request(`/projects/${projectId}/intelligence/overview`),
  getProjectTimeline: (projectId, params = {}) => {
    const q = new URLSearchParams();
    if (params.kind && params.kind !== "all") q.set("kind", params.kind);
    if (params.search) q.set("search", params.search);
    if (params.order) q.set("order", params.order);
    const qs = q.toString();
    return request(`/projects/${projectId}/timeline${qs ? `?${qs}` : ""}`);
  },
  listChangeAlerts: (projectId, params = {}) => {
    const q = new URLSearchParams();
    if (params.kind && params.kind !== "all") q.set("kind", params.kind);
    if (params.status && params.status !== "all") q.set("status", params.status);
    const qs = q.toString();
    return request(`/projects/${projectId}/change-alerts${qs ? `?${qs}` : ""}`);
  },
  detectProjectChanges: (projectId, focusSourceId = null) => {
    const qs = focusSourceId ? `?focus_source_id=${focusSourceId}` : "";
    return request(`/projects/${projectId}/change-alerts/detect${qs}`, {
      method: "POST",
    });
  },
  decideChangeAlert: (projectId, alertId, payload) =>
    request(`/projects/${projectId}/change-alerts/${alertId}/decide`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  listAuditLogs: (projectId, limit = 100) =>
    request(`/projects/${projectId}/audit-logs?limit=${limit}`),
  checkSimilarTasks: (projectId, title, description = "") => {
    const q = new URLSearchParams({ title, description });
    return request(`/projects/${projectId}/tasks/similar?${q.toString()}`);
  },
};
