// BriefReady v1.0.0 — Popup UI Controller
// Implements all 11 honest visual states with zero fake recording or transcription progress.

const RENDER_URL = "https://brief-ready-8fgu.onrender.com";
const LOCAL_BACKEND_URL = "http://127.0.0.1:8000";
const LOCAL_FRONTEND_URL = "http://127.0.0.1:5173";

const CONSENT_NOTICE =
  "Hi all — I'm recording this meeting with BriefReady to transcribe it after our call and capture accurate requirements and action items. Please let me know if you prefer not to be recorded.";

const STAGE_LABELS = {
  waiting: "Waiting",
  uploading_wav: "Uploading recording to BriefReady backend...",
  queued_for_transcription: "Queued for Groq Whisper transcription",
  splitting_audio: "Splitting large recording into safe chunks...",
  transcribing_groq: "Transcribing audio with Groq Whisper...",
  transcribing_chunk: "Transcribing audio chunk with Groq Whisper...",
  merging_transcript: "Merging transcript segments...",
  transcribing_client_channel: "Transcribing Meet tab audio (Client)...",
  transcribing_mic_channel: "Transcribing your microphone (You)...",
  saving_transcript: "Saving transcript to BriefReady...",
  running_gemini_analysis: "Extracting AI suggestions with Gemini...",
  completed: "Transcription complete",
  completed_no_speech: "Finished (no speech detected)",
  missing_api_key: "Groq API key missing on backend",
  failed: "Processing failed",
};

const els = {
  statePill: document.getElementById("state-pill"),
  statusBanner: document.getElementById("status-banner"),
  statusTitle: document.getElementById("status-title"),
  statusDesc: document.getElementById("status-desc"),
  errorBox: document.getElementById("error-box"),
  toggleSettingsBtn: document.getElementById("toggle-settings-btn"),
  closeSettingsBtn: document.getElementById("close-settings-btn"),
  settingsDrawer: document.getElementById("settings-drawer"),
  backendUrlInput: document.getElementById("backend-url-input"),
  frontendUrlInput: document.getElementById("frontend-url-input"),
  presetRenderBtn: document.getElementById("preset-render-btn"),
  presetLocalBtn: document.getElementById("preset-local-btn"),
  saveUrlsBtn: document.getElementById("save-urls-btn"),
  unpairBtn: document.getElementById("unpair-btn"),
  unpairedPanel: document.getElementById("unpaired-panel"),
  pairCodeInput: document.getElementById("pair-code-input"),
  pairBtn: document.getElementById("pair-btn"),
  pairedPanel: document.getElementById("paired-panel"),
  workspaceInfo: document.getElementById("workspace-info"),
  meetPill: document.getElementById("meet-pill"),
  tabUrl: document.getElementById("tab-url"),
  meetingSelect: document.getElementById("meeting-select"),
  micPermText: document.getElementById("mic-perm-text"),
  micPermBtn: document.getElementById("mic-perm-btn"),
  consentCard: document.getElementById("consent-card"),
  consent: document.getElementById("consent-checkbox"),
  copyConsentBtn: document.getElementById("copy-consent-btn"),
  controlsCard: document.getElementById("controls-card"),
  timer: document.getElementById("timer"),
  sizeText: document.getElementById("size-text"),
  startBtn: document.getElementById("start-btn"),
  stopBtn: document.getElementById("stop-btn"),
  recoveryActions: document.getElementById("recovery-actions"),
  retryUploadBtn: document.getElementById("retry-upload-btn"),
  retryTxBtn: document.getElementById("retry-tx-btn"),
  resetBtn: document.getElementById("reset-btn"),
  progressWrap: document.getElementById("progress-wrap"),
  progressLabel: document.getElementById("progress-label"),
  progressPct: document.getElementById("progress-pct"),
  progressBar: document.getElementById("progress-bar"),
  metersCard: document.getElementById("meters-card"),
  tabDetectedPill: document.getElementById("tab-detected-pill"),
  tabMeter: document.getElementById("tab-meter"),
  tabStats: document.getElementById("tab-stats"),
  playbackPill: document.getElementById("playback-pill"),
  micDetectedPill: document.getElementById("mic-detected-pill"),
  micMeter: document.getElementById("mic-meter"),
  micStats: document.getElementById("mic-stats"),
  micActiveSec: document.getElementById("mic-active-sec"),
  openAppBtn: document.getElementById("open-app-btn"),
  openHelpBtn: document.getElementById("open-help-btn"),
  openPrivacyBtn: document.getElementById("open-privacy-btn"),
};

let currentState = null;
let pairingInfo = {
  paired: false,
  backendUrl: RENDER_URL,
  frontendUrl: RENDER_URL,
  workspaceName: null,
  accountEmail: null,
};
let activeTabIsMeet = false;
let meetingsCache = [];
let pollTimer = null;

function formatDuration(ms) {
  const totalSec = Math.floor((ms || 0) / 1000);
  const h = Math.floor(totalSec / 3600);
  const m = String(Math.floor((totalSec % 3600) / 60)).padStart(2, "0");
  const s = String(totalSec % 60).padStart(2, "0");
  return h > 0 ? `${h}:${m}:${s}` : `${m}:${s}`;
}

function formatMb(bytes) {
  return `${((bytes || 0) / (1024 * 1024)).toFixed(2)} MB`;
}

function rmsToPct(rms) {
  return Math.min(100, Math.round((rms / 0.2) * 100));
}

function showError(msg) {
  els.errorBox.className = msg ? "error-box show" : "error-box";
  els.errorBox.textContent = msg || "";
}

function resolveVisualState() {
  const p = currentState?.phase || "idle";
  if (!pairingInfo.paired) {
    return {
      key: "not_connected",
      pill: "Not Connected",
      pillCls: "warn",
      bannerCls: "warn",
      title: "Not connected to BriefReady",
      desc: "Generate a pairing code in BriefReady → Meetings to connect.",
    };
  }
  if (p === "starting" || p === "recording") {
    return {
      key: "recording",
      pill: p === "starting" ? "Starting" : "● Recording",
      pillCls: "rec",
      bannerCls: "rec",
      title: p === "starting" ? "Starting recording..." : "Recording active",
      desc: "Capturing Google Meet tab audio and your microphone separately. Meet playback stays audible.",
    };
  }
  if (p === "recording_stopped") {
    return {
      key: "recording_stopped",
      pill: "Stopped",
      pillCls: "busy",
      bannerCls: "busy",
      title: "Recording stopped",
      desc: "Finalizing local stereo WAV file before upload...",
    };
  }
  if (p === "uploading") {
    return {
      key: "uploading",
      pill: "Uploading",
      pillCls: "busy",
      bannerCls: "busy",
      title: "Uploading recording",
      desc: "Transferring finalized audio securely to your local BriefReady backend.",
    };
  }
  if (p === "queued") {
    return {
      key: "queued",
      pill: "Queued",
      pillCls: "busy",
      bannerCls: "busy",
      title: "Transcription queued",
      desc: "Saved safely on your backend. Starting audio transcription...",
    };
  }
  if (p === "processing") {
    return {
      key: "processing",
      pill: "Transcribing",
      pillCls: "busy",
      bannerCls: "busy",
      title: "Transcription processing",
      desc: STAGE_LABELS[currentState?.jobStage] || "Transcribing meeting audio...",
    };
  }
  if (p === "completed") {
    return {
      key: "completed",
      pill: "Completed",
      pillCls: "ok",
      bannerCls: "ready",
      title: "Transcription completed",
      desc: `${currentState?.utteranceCount || 0} utterances saved. Open BriefReady to review transcript & AI insights.`,
    };
  }
  if (p === "failed") {
    return {
      key: "failed",
      pill: "Failed",
      pillCls: "err",
      bannerCls: "err",
      title: currentState?.hasPendingUpload ? "Upload failed — retry available" : "Processing failed — retry available",
      desc: currentState?.hasPendingUpload
        ? "Audio is preserved safely in Chrome IndexedDB. Start your backend and retry."
        : "Your recording is saved locally. Resolve the issue below and click Retry Transcription.",
    };
  }
  // Idle connected states
  if (!activeTabIsMeet) {
    return {
      key: "connected_no_meeting",
      pill: "No Meet",
      pillCls: "",
      bannerCls: "neutral",
      title: "Connected — no meeting detected",
      desc: "Open a Google Meet call tab (meet.google.com) in Chrome to record.",
    };
  }
  const hasMeetingSelected = Boolean(els.meetingSelect.value);
  if (hasMeetingSelected && els.consent.checked) {
    return {
      key: "ready_to_record",
      pill: "Ready",
      pillCls: "ok",
      bannerCls: "ready",
      title: "Ready to record",
      desc: "Consent confirmed and meeting linked. Click Start Recording to capture.",
    };
  }
  return {
    key: "meeting_detected",
    pill: "Meet Detected",
    pillCls: "ok",
    bannerCls: "ready",
    title: "Google Meet detected",
    desc: hasMeetingSelected
      ? "Check the recording consent box to enable Start Recording."
      : "Select a BriefReady meeting below and confirm participant consent.",
  };
}

function render() {
  const vs = resolveVisualState();
  const st = currentState || {};
  const phase = st.phase || "idle";

  els.statePill.textContent = vs.pill;
  els.statePill.className = `state-pill ${vs.pillCls}`;
  els.statusBanner.className = `status-banner ${vs.bannerCls}`;
  els.statusTitle.textContent = vs.title;
  els.statusDesc.textContent = vs.desc;

  showError(st.error || "");

  const paired = Boolean(pairingInfo.paired);
  els.unpairedPanel.classList.toggle("hidden", paired);
  els.pairedPanel.classList.toggle("hidden", !paired);
  els.unpairBtn.classList.toggle("hidden", !paired);
  els.consentCard.classList.toggle("hidden", !paired || ["uploading", "queued", "processing", "completed"].includes(phase));
  els.controlsCard.classList.toggle("hidden", !paired);
  els.metersCard.classList.toggle("hidden", phase !== "recording" && phase !== "starting");

  if (paired) {
    els.workspaceInfo.textContent = pairingInfo.accountEmail
      ? `${pairingInfo.workspaceName || "BriefReady"} · ${pairingInfo.accountEmail}`
      : pairingInfo.workspaceName || "BriefReady Workspace";
  }

  const isBusy = ["starting", "recording", "recording_stopped", "uploading", "queued", "processing"].includes(phase);
  els.meetingSelect.disabled = isBusy;
  els.consent.disabled = isBusy;

  const canStart =
    paired &&
    activeTabIsMeet &&
    Boolean(els.meetingSelect.value) &&
    els.consent.checked &&
    (phase === "idle" || phase === "completed" || (phase === "failed" && !st.hasPendingUpload));

  els.startBtn.disabled = !canStart;
  els.stopBtn.disabled = phase !== "recording" && phase !== "starting";

  els.timer.textContent = formatDuration(st.durationMs);
  els.sizeText.textContent = formatMb(st.bytesRecorded);

  const showRecovery = ["failed", "completed"].includes(phase);
  els.recoveryActions.classList.toggle("hidden", !showRecovery);
  els.retryUploadBtn.classList.toggle("hidden", !(phase === "failed" && st.hasPendingUpload));
  els.retryTxBtn.classList.toggle("hidden", !(phase === "failed" && !st.hasPendingUpload && st.uploaded));

  const showProgress = ["uploading", "queued", "processing", "completed"].includes(phase);
  els.progressWrap.classList.toggle("hidden", !showProgress);
  if (showProgress) {
    const pct = Math.max(0, Math.min(100, Number(st.jobProgress || (phase === "uploading" ? 15 : 0))));
    els.progressLabel.textContent = STAGE_LABELS[st.jobStage] || vs.title;
    els.progressPct.textContent = phase === "uploading" ? "Sending..." : `${pct}%`;
    els.progressBar.style.width = `${phase === "uploading" ? 20 : pct}%`;
  }

  // Real level meters (only populated while recording)
  const tab = st.channels?.tab || {};
  els.tabMeter.style.width = `${rmsToPct(tab.rms || 0)}%`;
  els.tabDetectedPill.textContent = tab.detected ? "Audio OK" : "Waiting";
  els.tabDetectedPill.className = tab.detected ? "pill yes" : "pill";
  els.tabStats.textContent = `RMS ${(tab.rms || 0).toFixed(3)} · Peak ${(tab.peak || 0).toFixed(3)}`;
  els.playbackPill.textContent = st.playbackPassThrough ? "Audible" : "Off";
  els.playbackPill.className = st.playbackPassThrough ? "pill yes" : "pill";

  const mic = st.channels?.mic || {};
  els.micMeter.style.width = `${rmsToPct(mic.rms || 0)}%`;
  els.micDetectedPill.textContent = mic.loopbackWarning ? "Loopback!" : mic.detected ? "Audio OK" : "Waiting";
  els.micDetectedPill.className = mic.loopbackWarning ? "pill warn" : mic.detected ? "pill yes" : "pill";
  els.micStats.textContent = `RMS ${(mic.rms || 0).toFixed(3)} · Peak ${(mic.peak || 0).toFixed(3)}`;
  els.micActiveSec.textContent = `${((mic.activeMs || 0) / 1000).toFixed(1)}s active`;
}

async function refreshTabAndMic() {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  const url = tab?.url || "";
  activeTabIsMeet = url.startsWith("https://meet.google.com/");
  els.tabUrl.textContent = url || "Unavailable";
  els.meetPill.textContent = activeTabIsMeet ? "Meet Tab Active" : "Not Meet Tab";
  els.meetPill.className = activeTabIsMeet ? "pill yes" : "pill warn";

  const stored = await chrome.storage.local.get(["brMicPermissionGranted", "brSelectedMicLabel"]);
  els.micPermText.textContent = stored?.brMicPermissionGranted
    ? `Mic: ${stored.brSelectedMicLabel || "Granted"}`
    : "Mic: permission not configured yet";
}

async function loadMeetings() {
  if (!pairingInfo.paired) return;
  const res = await chrome.runtime.sendMessage({ type: "LIST_EXT_MEETINGS" });
  if (!res?.ok) {
    showError(res?.error || "Could not load meetings from backend.");
    return;
  }
  meetingsCache = res.meetings || [];
  const prev = els.meetingSelect.value;
  els.meetingSelect.innerHTML = `<option value="">Select a scheduled meeting...</option>`;
  for (const m of meetingsCache) {
    const opt = document.createElement("option");
    opt.value = String(m.id);
    opt.textContent = `${m.title} — ${m.project_name || "Project"}`;
    els.meetingSelect.appendChild(opt);
  }
  if (currentState?.meetingId) {
    els.meetingSelect.value = String(currentState.meetingId);
  } else if (prev) {
    els.meetingSelect.value = prev;
  } else if (meetingsCache.length > 0) {
    els.meetingSelect.value = String(meetingsCache[0].id);
  }
  render();
}

function syncPresetHighlight() {
  const b = els.backendUrlInput.value.trim().replace(/\/+$/, "");
  els.presetRenderBtn.classList.toggle("active", b === RENDER_URL);
  els.presetLocalBtn.classList.toggle("active", b === LOCAL_BACKEND_URL || b === "http://localhost:8000");
}

async function fetchState() {
  const res = await chrome.runtime.sendMessage({ type: "GET_STATE" });
  if (res?.ok) {
    currentState = res.state;
    if (res.pairing) {
      pairingInfo = res.pairing;
      if (!els.settingsDrawer.classList.contains("hidden")) return;
      els.backendUrlInput.value = pairingInfo.backendUrl || RENDER_URL;
      els.frontendUrlInput.value = pairingInfo.frontendUrl || RENDER_URL;
      syncPresetHighlight();
    }
    render();
  }
}

// --- Event bindings ---

els.toggleSettingsBtn.addEventListener("click", () => {
  els.settingsDrawer.classList.toggle("hidden");
  syncPresetHighlight();
});
els.closeSettingsBtn.addEventListener("click", () => {
  els.settingsDrawer.classList.add("hidden");
});
els.presetRenderBtn.addEventListener("click", () => {
  els.backendUrlInput.value = RENDER_URL;
  els.frontendUrlInput.value = RENDER_URL;
  syncPresetHighlight();
});
els.presetLocalBtn.addEventListener("click", () => {
  els.backendUrlInput.value = LOCAL_BACKEND_URL;
  els.frontendUrlInput.value = LOCAL_FRONTEND_URL;
  syncPresetHighlight();
});
els.backendUrlInput.addEventListener("input", syncPresetHighlight);
els.saveUrlsBtn.addEventListener("click", async () => {
  const backendUrl = els.backendUrlInput.value.trim().replace(/\/+$/, "");
  let frontendUrl = els.frontendUrlInput.value.trim().replace(/\/+$/, "");
  // BriefReady serves frontend & API from the same URL on Render/cloud deployments
  if (
    backendUrl.startsWith("https://") &&
    (!frontendUrl || frontendUrl === "http://127.0.0.1:5173" || frontendUrl === "http://localhost:5173")
  ) {
    frontendUrl = backendUrl;
    els.frontendUrlInput.value = frontendUrl;
  }
  const res = await chrome.runtime.sendMessage({
    type: "SAVE_URLS",
    backendUrl,
    frontendUrl,
  });
  if (res?.ok) {
    pairingInfo.backendUrl = res.backendUrl;
    pairingInfo.frontendUrl = res.frontendUrl;
    els.settingsDrawer.classList.add("hidden");
    render();
  }
});

els.pairBtn.addEventListener("click", async () => {
  const code = els.pairCodeInput.value.trim();
  if (!code) return;
  showError("");
  els.pairBtn.disabled = true;
  const backendUrl = els.backendUrlInput.value.trim().replace(/\/+$/, "");
  let frontendUrl = els.frontendUrlInput.value.trim().replace(/\/+$/, "");
  if (
    backendUrl.startsWith("https://") &&
    (!frontendUrl || frontendUrl === "http://127.0.0.1:5173" || frontendUrl === "http://localhost:5173")
  ) {
    frontendUrl = backendUrl;
    els.frontendUrlInput.value = frontendUrl;
  }
  const res = await chrome.runtime.sendMessage({
    type: "PAIR_EXTENSION",
    code,
    backendUrl,
    frontendUrl,
  });
  els.pairBtn.disabled = false;
  if (!res?.ok) {
    showError(res?.error || "Pairing failed.");
    return;
  }
  els.pairCodeInput.value = "";
  await fetchState();
  await loadMeetings();
});

els.unpairBtn.addEventListener("click", async () => {
  await chrome.runtime.sendMessage({ type: "UNPAIR_EXTENSION" });
  pairingInfo.paired = false;
  meetingsCache = [];
  els.settingsDrawer.classList.add("hidden");
  render();
});

els.meetingSelect.addEventListener("change", render);
els.consent.addEventListener("change", render);
els.micPermBtn.addEventListener("click", () => chrome.runtime.openOptionsPage());

els.copyConsentBtn.addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(CONSENT_NOTICE);
    els.copyConsentBtn.textContent = "Copied!";
    setTimeout(() => (els.copyConsentBtn.textContent = "Copy Notice"), 1600);
  } catch {
    showError(CONSENT_NOTICE);
  }
});

els.startBtn.addEventListener("click", async () => {
  showError("");
  els.startBtn.disabled = true;
  const meetingId = els.meetingSelect.value ? Number(els.meetingSelect.value) : null;
  const selected = meetingsCache.find((m) => m.id === meetingId);
  const res = await chrome.runtime.sendMessage({
    type: "START_CAPTURE",
    consentConfirmed: els.consent.checked,
    meetingId,
    meetingTitle: selected?.title || "Meeting",
    projectName: selected?.project_name || null,
  });
  if (!res?.ok) showError(res?.error || "Could not start recording.");
  await fetchState();
});

els.stopBtn.addEventListener("click", async () => {
  els.stopBtn.disabled = true;
  const res = await chrome.runtime.sendMessage({ type: "STOP_CAPTURE" });
  if (!res?.ok) showError(res?.error || "Could not stop recording.");
  await fetchState();
});

els.retryUploadBtn.addEventListener("click", async () => {
  els.retryUploadBtn.disabled = true;
  const res = await chrome.runtime.sendMessage({ type: "RETRY_UPLOAD" });
  els.retryUploadBtn.disabled = false;
  if (!res?.ok) showError(res?.error || "Retry upload failed.");
  await fetchState();
});

els.retryTxBtn.addEventListener("click", async () => {
  els.retryTxBtn.disabled = true;
  const res = await chrome.runtime.sendMessage({ type: "RETRY_TRANSCRIPTION" });
  els.retryTxBtn.disabled = false;
  if (!res?.ok) showError(res?.error || "Retry transcription failed.");
  await fetchState();
});

els.resetBtn.addEventListener("click", async () => {
  await chrome.runtime.sendMessage({ type: "RESET_STATE" });
  els.consent.checked = false;
  await fetchState();
});

els.openAppBtn.addEventListener("click", () => {
  const base = (pairingInfo.frontendUrl || RENDER_URL).replace(/\/+$/, "");
  const path = currentState?.meetingId ? `/meetings/${currentState.meetingId}` : "/meetings";
  chrome.tabs.create({ url: `${base}${path}` });
});

els.openHelpBtn.addEventListener("click", () => {
  const base = (pairingInfo.frontendUrl || RENDER_URL).replace(/\/+$/, "");
  chrome.tabs.create({ url: `${base}/help/extension` });
});

els.openPrivacyBtn.addEventListener("click", () => {
  const base = (pairingInfo.frontendUrl || RENDER_URL).replace(/\/+$/, "");
  chrome.tabs.create({ url: `${base}/privacy` });
});

(async () => {
  await refreshTabAndMic();
  await fetchState();
  if (pairingInfo.paired) {
    chrome.runtime.sendMessage({ type: "WHOAMI" }).then(fetchState).catch(() => {});
    await loadMeetings();
  }
  pollTimer = setInterval(fetchState, 350);
})();

window.addEventListener("unload", () => {
  if (pollTimer) clearInterval(pollTimer);
});
