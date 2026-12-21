// BriefReady v1.0.0 — MV3 Service Worker
// Coordinates pairing, Google Meet detection, post-meeting dual-channel audio recording,
// safe IndexedDB buffering, duplicate-safe upload to local BriefReady backend,
// real Faster-Whisper job status polling, and all 11 explicit recording lifecycle states.

const DEFAULT_BACKEND_URL = "http://127.0.0.1:8000";
const DEFAULT_FRONTEND_URL = "http://127.0.0.1:5173";
const OFFSCREEN_PATH = "offscreen.html";

// 11 Explicit Extension UI States:
// not_connected | connected_no_meeting | meeting_detected | ready_to_record |
// recording | recording_stopped | uploading | queued | processing | completed | failed

const DEFAULT_STATE = {
  phase: "idle", // idle | starting | recording | recording_stopped | uploading | queued | processing | completed | failed
  error: null,
  recordingId: null,
  meetingId: null,
  meetingTitle: null,
  projectName: null,
  startedAt: null,
  stoppedAt: null,
  durationMs: 0,
  bytesRecorded: 0,
  targetTabId: null,
  targetTabUrl: null,
  consentConfirmed: false,
  playbackPassThrough: false,
  micDeviceLabel: null,
  hasPendingUpload: false,
  uploaded: false,
  jobStage: null,
  jobProgress: 0,
  utteranceCount: 0,
  sourceId: null,
  geminiStatus: null,
  fasterWhisperInstalled: null,
  channels: {
    tab: { rms: 0, maxRms: 0, peak: 0, detected: false, activeMs: 0, frames: 0, sampleRate: null },
    mic: { rms: 0, maxRms: 0, peak: 0, detected: false, activeMs: 0, frames: 0, sampleRate: null, label: null },
  },
  simultaneousDetected: false,
  tabSwitchesDuringCapture: 0,
  events: [],
};

let state = structuredClone(DEFAULT_STATE);
let pollTimer = null;

async function persistState() {
  try {
    await chrome.storage.session.set({ brCaptureState: state });
  } catch {}
}

async function loadState() {
  try {
    const res = await chrome.storage.session.get("brCaptureState");
    if (res?.brCaptureState) {
      state = { ...structuredClone(DEFAULT_STATE), ...res.brCaptureState };
    }
  } catch {}
}

function addEvent(type, message) {
  state.events = [...state.events.slice(-49), { ts: new Date().toISOString(), type, message }];
}

function updateBadge(phase) {
  if (phase === "recording" || phase === "starting") {
    chrome.action.setBadgeText({ text: "REC" });
    chrome.action.setBadgeBackgroundColor({ color: "#dc2626" });
    chrome.action.setTitle({ title: "BriefReady: Recording active" });
  } else if (phase === "uploading") {
    chrome.action.setBadgeText({ text: "UP" });
    chrome.action.setBadgeBackgroundColor({ color: "#7c3aed" });
    chrome.action.setTitle({ title: "BriefReady: Uploading recording" });
  } else if (phase === "queued" || phase === "processing") {
    chrome.action.setBadgeText({ text: "..." });
    chrome.action.setBadgeBackgroundColor({ color: "#2563eb" });
    chrome.action.setTitle({ title: "BriefReady: Transcribing locally with Faster-Whisper" });
  } else if (phase === "completed") {
    chrome.action.setBadgeText({ text: "OK" });
    chrome.action.setBadgeBackgroundColor({ color: "#059669" });
    chrome.action.setTitle({ title: "BriefReady: Transcription complete" });
  } else if (phase === "failed") {
    chrome.action.setBadgeText({ text: "ERR" });
    chrome.action.setBadgeBackgroundColor({ color: "#be123c" });
    chrome.action.setTitle({ title: "BriefReady: Action required" });
  } else {
    chrome.action.setBadgeText({ text: "" });
    chrome.action.setTitle({ title: "BriefReady — Google Meet Recorder" });
  }
}

async function hasOffscreenDocument() {
  if ("getContexts" in chrome.runtime) {
    const contexts = await chrome.runtime.getContexts({
      contextTypes: ["OFFSCREEN_DOCUMENT"],
      documentUrls: [chrome.runtime.getURL(OFFSCREEN_PATH)],
    });
    return contexts.length > 0;
  }
  return false;
}

async function ensureOffscreenDocument() {
  if (await hasOffscreenDocument()) return;
  await chrome.offscreen.createDocument({
    url: OFFSCREEN_PATH,
    reasons: [chrome.offscreen.Reason.USER_MEDIA],
    justification:
      "Record Google Meet tab audio and microphone as separate channels locally for post-meeting Faster-Whisper transcription.",
  });
}

async function closeOffscreenSafely() {
  try {
    if (await hasOffscreenDocument()) {
      await chrome.offscreen.closeDocument();
      return true;
    }
    return false;
  } catch {
    return false;
  }
}

async function getConfig() {
  const stored = await chrome.storage.local.get([
    "brExtToken",
    "brBackendUrl",
    "brFrontendUrl",
    "brExtDeviceLabel",
    "brWorkspaceName",
    "brAccountEmail",
  ]);
  return {
    backendUrl: (stored.brBackendUrl || DEFAULT_BACKEND_URL).replace(/\/+$/, ""),
    frontendUrl: (stored.brFrontendUrl || DEFAULT_FRONTEND_URL).replace(/\/+$/, ""),
    extToken: stored.brExtToken || null,
    deviceLabel: stored.brExtDeviceLabel || null,
    workspaceName: stored.brWorkspaceName || null,
    accountEmail: stored.brAccountEmail || null,
  };
}

async function handlePairExtension(code, backendUrl, frontendUrl) {
  const base = (backendUrl || DEFAULT_BACKEND_URL).replace(/\/+$/, "");
  const webBase = (frontendUrl || DEFAULT_FRONTEND_URL).replace(/\/+$/, "");
  const resp = await fetch(`${base}/api/extension/pair`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ code: code.trim().toUpperCase(), label: "Chrome Extension" }),
  });
  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) {
    throw new Error(data.detail || `Pairing failed (HTTP ${resp.status}).`);
  }
  await chrome.storage.local.set({
    brExtToken: data.token,
    brBackendUrl: base,
    brFrontendUrl: webBase,
    brExtDeviceLabel: data.label,
    brWorkspaceName: data.workspace_name || "Local Workspace",
    brAccountEmail: data.account_email || "local@briefready.app",
  });
  return {
    paired: true,
    backendUrl: base,
    frontendUrl: webBase,
    deviceLabel: data.label,
    workspaceName: data.workspace_name || "Local Workspace",
    accountEmail: data.account_email || "local@briefready.app",
  };
}

async function handleUnpairExtension() {
  await chrome.storage.local.remove([
    "brExtToken",
    "brExtDeviceLabel",
    "brWorkspaceName",
    "brAccountEmail",
  ]);
  return { paired: false };
}

async function handleWhoami() {
  const cfg = await getConfig();
  if (!cfg.extToken) return { paired: false };
  const resp = await fetch(`${cfg.backendUrl}/api/extension/whoami`, {
    headers: { Authorization: `Bearer ${cfg.extToken}` },
  });
  if (resp.status === 401) {
    await handleUnpairExtension();
    throw new Error("Extension pairing expired or revoked. Please enter a new pairing code.");
  }
  if (!resp.ok) {
    throw new Error(`Backend returned HTTP ${resp.status}.`);
  }
  const data = await resp.json();
  await chrome.storage.local.set({
    brExtDeviceLabel: data.device_label,
    brWorkspaceName: data.workspace_name,
    brAccountEmail: data.account_email,
  });
  return data;
}

async function handleListMeetings() {
  const cfg = await getConfig();
  if (!cfg.extToken) return { paired: false, meetings: [] };
  const resp = await fetch(`${cfg.backendUrl}/api/extension/meetings`, {
    headers: { Authorization: `Bearer ${cfg.extToken}` },
  });
  if (resp.status === 401) {
    await handleUnpairExtension();
    throw new Error("Extension token expired or revoked. Please reconnect.");
  }
  if (!resp.ok) {
    throw new Error(`Could not load meetings (HTTP ${resp.status}).`);
  }
  const meetings = await resp.json();
  return { paired: true, meetings };
}

function makeRecordingId() {
  const rand = crypto.getRandomValues(new Uint8Array(6));
  const hex = Array.from(rand).map((b) => b.toString(16).padStart(2, "0")).join("");
  return `rec-${Date.now()}-${hex}`;
}

function stopJobPolling() {
  if (pollTimer) {
    clearInterval(pollTimer);
    pollTimer = null;
  }
}

async function pollTranscriptionStatusOnce() {
  await loadState();
  if (!state.meetingId || (state.phase !== "queued" && state.phase !== "processing")) {
    stopJobPolling();
    return;
  }
  const cfg = await getConfig();
  if (!cfg.extToken) {
    stopJobPolling();
    return;
  }
  try {
    const resp = await fetch(`${cfg.backendUrl}/api/extension/meetings/${state.meetingId}/status`, {
      headers: { Authorization: `Bearer ${cfg.extToken}` },
    });
    if (!resp.ok) return;
    const data = await resp.json();
    state.jobStage = data.stage;
    state.jobProgress = Number(data.progress || 0);
    state.utteranceCount = Number(data.utterance_count || 0);
    state.sourceId = data.source_id || null;
    state.geminiStatus = data.gemini_status || null;
    state.fasterWhisperInstalled = Boolean(data.faster_whisper_installed);

    if (data.status === "queued") {
      state.phase = "queued";
    } else if (data.status === "processing") {
      state.phase = "processing";
    } else if (data.status === "completed") {
      state.phase = "completed";
      state.jobProgress = 100;
      addEvent("completed", `Transcription completed (${state.utteranceCount} utterances).`);
      stopJobPolling();
    } else if (data.status === "failed") {
      state.phase = "failed";
      state.error = data.error || "Local Faster-Whisper transcription failed.";
      addEvent("failed", state.error);
      stopJobPolling();
    }
    updateBadge(state.phase);
    await persistState();
  } catch {
    // Transient network error while backend restarts — keep polling quietly
  }
}

function startJobPolling() {
  stopJobPolling();
  pollTranscriptionStatusOnce();
  pollTimer = setInterval(pollTranscriptionStatusOnce, 2000);
}

async function handleStartCapture(msg) {
  await loadState();
  if (state.phase === "recording" || state.phase === "starting") {
    throw new Error("Recording is already active.");
  }
  if (!msg.consentConfirmed) {
    throw new Error("Please confirm participant recording consent before starting.");
  }

  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (!tab || !tab.id) throw new Error("No active browser tab found.");
  const url = tab.url || "";
  if (!url.startsWith("https://meet.google.com/")) {
    throw new Error("Switch to your Google Meet tab (https://meet.google.com/...) before starting recording.");
  }

  const cfg = await getConfig();
  if (!cfg.extToken) {
    throw new Error("Connect this extension to your local BriefReady backend first.");
  }
  const meetingId = msg.meetingId ? Number(msg.meetingId) : null;
  if (!meetingId) {
    throw new Error("Select a BriefReady meeting to associate this recording with.");
  }

  const recordingId = makeRecordingId();
  state = structuredClone(DEFAULT_STATE);
  state.phase = "starting";
  state.recordingId = recordingId;
  state.meetingId = meetingId;
  state.meetingTitle = msg.meetingTitle || "Meeting Recording";
  state.projectName = msg.projectName || null;
  state.targetTabId = tab.id;
  state.targetTabUrl = url;
  state.consentConfirmed = true;
  addEvent("start_requested", `Starting dual-channel recording for "${state.meetingTitle}".`);
  updateBadge("starting");
  await persistState();

  let streamId;
  try {
    streamId = await chrome.tabCapture.getMediaStreamId({ targetTabId: tab.id });
    if (!streamId) throw new Error("Tab capture returned an empty stream ID.");
  } catch (err) {
    state.phase = "failed";
    state.error = `Tab audio capture blocked: ${err.message || err}. Click the extension icon while focused on the Google Meet tab.`;
    addEvent("error", state.error);
    updateBadge("failed");
    await persistState();
    throw new Error(state.error);
  }

  try {
    await ensureOffscreenDocument();
    const storedPrefs = await chrome.storage.local.get("brSelectedMicDeviceId");
    const res = await chrome.runtime.sendMessage({
      target: "offscreen",
      type: "OFFSCREEN_START",
      streamId,
      recordingId,
      micDeviceId: storedPrefs?.brSelectedMicDeviceId || null,
    });
    if (!res?.ok) throw new Error(res?.error || "Offscreen recorder failed to start.");

    state.phase = "recording";
    state.startedAt = new Date().toISOString();
    state.playbackPassThrough = Boolean(res.playbackPassThrough);
    state.micDeviceLabel = res.micLabel || null;
    addEvent("recording", `Recording active (Meet tab @ ${res.tabSampleRate} Hz + Mic: ${res.micLabel || "Default"}).`);
    updateBadge("recording");
    await persistState();
    return state;
  } catch (err) {
    await closeOffscreenSafely();
    state.phase = "failed";
    state.error = err.message || String(err);
    addEvent("error", state.error);
    updateBadge("failed");
    await persistState();
    throw err;
  }
}

async function performUpload() {
  const cfg = await getConfig();
  if (!cfg.extToken) throw new Error("Extension is not paired. Reconnect in Settings.");
  if (!state.recordingId || !state.meetingId) {
    throw new Error("No local recording available to upload.");
  }

  state.phase = "uploading";
  state.error = null;
  state.jobStage = "uploading_wav";
  state.jobProgress = 0;
  addEvent("uploading", `Uploading ${(state.bytesRecorded / (1024 * 1024)).toFixed(2)} MB stereo WAV to local backend...`);
  updateBadge("uploading");
  await persistState();

  try {
    await ensureOffscreenDocument();
    const res = await chrome.runtime.sendMessage({
      target: "offscreen",
      type: "OFFSCREEN_UPLOAD",
      payload: {
        recordingId: state.recordingId,
        backendUrl: cfg.backendUrl,
        meetingId: state.meetingId,
        extToken: cfg.extToken,
        durationSeconds: state.durationMs / 1000,
      },
    });
    await closeOffscreenSafely();
    if (!res?.ok) throw new Error(res?.error || "Upload failed.");

    state.hasPendingUpload = false;
    state.uploaded = true;
    state.fasterWhisperInstalled = Boolean(res.faster_whisper_installed);
    state.jobStage = res.stage || "queued_for_transcription";
    state.jobProgress = Number(res.progress || 5);
    state.phase = res.status === "failed" ? "failed" : res.status === "processing" ? "processing" : "queued";
    if (res.error) state.error = res.error;
    addEvent("uploaded", res.duplicate ? "Recording already received (duplicate prevented)." : "Recording uploaded safely.");
    updateBadge(state.phase);
    await persistState();

    if (state.phase === "queued" || state.phase === "processing") {
      startJobPolling();
    }
    return state;
  } catch (err) {
    await closeOffscreenSafely();
    state.phase = "failed";
    state.hasPendingUpload = true;
    state.error = `Upload failed: ${err.message || err}. Your recording is safely buffered in Chrome — click Retry Upload when the backend is running.`;
    addEvent("upload_failed", state.error);
    updateBadge("failed");
    await persistState();
    throw err;
  }
}

async function handleStopCapture(reason = "user_requested") {
  await loadState();
  if (state.phase !== "recording" && state.phase !== "starting") {
    updateBadge(state.phase);
    return state;
  }
  state.phase = "recording_stopped";
  state.stoppedAt = new Date().toISOString();
  state.playbackPassThrough = false;
  state.channels.tab.rms = 0;
  state.channels.mic.rms = 0;
  addEvent("stop_requested", `Stopping recording (${reason})...`);
  updateBadge("recording_stopped");
  await persistState();

  let stopInfo = null;
  try {
    if (await hasOffscreenDocument()) {
      stopInfo = await chrome.runtime.sendMessage({ target: "offscreen", type: "OFFSCREEN_STOP" });
    }
  } catch {}

  if (stopInfo?.bytesRecorded) {
    state.bytesRecorded = stopInfo.bytesRecorded;
    state.durationMs = Math.round((stopInfo.durationSeconds || 0) * 1000) || state.durationMs;
  }
  state.hasPendingUpload = Boolean(stopInfo?.bytesRecorded > 0);
  addEvent(
    "recording_stopped",
    `Finalized local recording (${(state.bytesRecorded / (1024 * 1024)).toFixed(2)} MB, tab tracks closed: ${stopInfo?.tabTracksStopped ?? 0}, mic tracks closed: ${stopInfo?.micTracksStopped ?? 0}).`
  );
  await persistState();

  if (state.hasPendingUpload) {
    return performUpload().catch(() => state);
  } else {
    await closeOffscreenSafely();
    state.phase = "failed";
    state.error = "No audio data was captured. Verify your microphone and Meet tab audio are active, then try again.";
    updateBadge("failed");
    await persistState();
    return state;
  }
}

async function handleRetryTranscription() {
  await loadState();
  const cfg = await getConfig();
  if (!cfg.extToken || !state.meetingId) {
    throw new Error("Reconnect to BriefReady and select a meeting first.");
  }
  const resp = await fetch(`${cfg.backendUrl}/api/extension/meetings/${state.meetingId}/transcription/retry`, {
    method: "POST",
    headers: { Authorization: `Bearer ${cfg.extToken}` },
  });
  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) {
    throw new Error(data.detail || `Retry failed (HTTP ${resp.status}).`);
  }
  state.phase = data.status === "processing" ? "processing" : "queued";
  state.jobStage = data.stage || "queued_for_transcription";
  state.jobProgress = Number(data.progress || 5);
  state.error = null;
  addEvent("retry", "Retrying local Faster-Whisper transcription...");
  updateBadge(state.phase);
  await persistState();
  startJobPolling();
  return state;
}

chrome.tabs.onActivated.addListener(async (activeInfo) => {
  await loadState();
  if (state.phase !== "recording") return;
  if (activeInfo.tabId !== state.targetTabId) {
    state.tabSwitchesDuringCapture += 1;
    addEvent("tab_switched", `Switched tab — recording continues in background.`);
    await persistState();
  }
});

chrome.tabs.onRemoved.addListener(async (tabId) => {
  await loadState();
  if (state.phase === "recording" && tabId === state.targetTabId) {
    await handleStopCapture("meet_tab_closed");
  }
});

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  if (!msg || msg.target === "offscreen") return false;
  (async () => {
    try {
      if (msg.type === "GET_STATE") {
        await loadState();
        const cfg = await getConfig();
        sendResponse({
          ok: true,
          state,
          pairing: {
            paired: Boolean(cfg.extToken),
            backendUrl: cfg.backendUrl,
            frontendUrl: cfg.frontendUrl,
            deviceLabel: cfg.deviceLabel,
            workspaceName: cfg.workspaceName,
            accountEmail: cfg.accountEmail,
          },
        });
      } else if (msg.type === "SAVE_URLS") {
        const backendUrl = (msg.backendUrl || DEFAULT_BACKEND_URL).replace(/\/+$/, "");
        const frontendUrl = (msg.frontendUrl || DEFAULT_FRONTEND_URL).replace(/\/+$/, "");
        await chrome.storage.local.set({ brBackendUrl: backendUrl, brFrontendUrl: frontendUrl });
        sendResponse({ ok: true, backendUrl, frontendUrl });
      } else if (msg.type === "PAIR_EXTENSION") {
        const res = await handlePairExtension(msg.code, msg.backendUrl, msg.frontendUrl);
        sendResponse({ ok: true, ...res });
      } else if (msg.type === "UNPAIR_EXTENSION") {
        stopJobPolling();
        const res = await handleUnpairExtension();
        sendResponse({ ok: true, ...res });
      } else if (msg.type === "WHOAMI") {
        const res = await handleWhoami();
        sendResponse({ ok: true, ...res });
      } else if (msg.type === "LIST_EXT_MEETINGS") {
        const res = await handleListMeetings();
        sendResponse({ ok: true, ...res });
      } else if (msg.type === "START_CAPTURE") {
        const next = await handleStartCapture(msg);
        sendResponse({ ok: true, state: next });
      } else if (msg.type === "STOP_CAPTURE") {
        const next = await handleStopCapture("user_requested");
        sendResponse({ ok: true, state: next });
      } else if (msg.type === "RETRY_UPLOAD") {
        const next = await performUpload();
        sendResponse({ ok: true, state: next });
      } else if (msg.type === "RETRY_TRANSCRIPTION") {
        const next = await handleRetryTranscription();
        sendResponse({ ok: true, state: next });
      } else if (msg.type === "OFFSCREEN_TELEMETRY") {
        await loadState();
        if (state.phase === "recording") {
          const t = msg.telemetry;
          state.durationMs = t.durationMs;
          state.bytesRecorded = t.bytesRecorded;
          state.channels = t.channels;
          state.simultaneousDetected = t.simultaneousDetected;
          await persistState();
        }
        sendResponse({ ok: true });
      } else if (msg.type === "OFFSCREEN_TRACK_ENDED") {
        await handleStopCapture(`track_ended_${msg.channel}`);
        sendResponse({ ok: true });
      } else if (msg.type === "RESET_STATE") {
        if (state.phase !== "recording" && state.phase !== "starting" && state.phase !== "uploading") {
          stopJobPolling();
          if (state.recordingId && state.hasPendingUpload) {
            await ensureOffscreenDocument().catch(() => {});
            await chrome.runtime.sendMessage({
              target: "offscreen",
              type: "OFFSCREEN_DISCARD",
              recordingId: state.recordingId,
            }).catch(() => {});
            await closeOffscreenSafely();
          }
          state = structuredClone(DEFAULT_STATE);
          updateBadge("idle");
          await persistState();
        }
        sendResponse({ ok: true, state });
      } else {
        sendResponse({ ok: false, error: `Unknown message: ${msg.type}` });
      }
    } catch (err) {
      sendResponse({ ok: false, error: err.message || String(err) });
    }
  })();
  return true;
});

loadState().then(() => {
  updateBadge(state.phase);
  if (state.phase === "queued" || state.phase === "processing") {
    startJobPolling();
  }
});
