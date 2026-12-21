// BriefReady v1.0.0 — Offscreen Dual-Channel Post-Meeting Recorder & Uploader
// 1. Captures Google Meet tab audio (Ch 0 = Remote Client) and physical mic (Ch 1 = You).
// 2. Routes Meet tab audio directly back to speakers so playback stays audible & unmuted.
// 3. Buffers 16 kHz stereo Int16 PCM chunks safely into IndexedDB (crash-safe for long calls).
// 4. On Stop, finalizes a valid RIFF/WAVE stereo .wav file (zero ffmpeg needed on Windows!)
//    and uploads it to the user's configured local BriefReady backend with an idempotency key.
// 5. Never silently records, never uses cloud STT, never contains API keys.

const SAMPLE_RATE = 16000;
const CHANNELS = 2;
const BITS_PER_SAMPLE = 16;
const TAB_SPEECH_RMS_THRESHOLD = 0.010;
const MIC_SPEECH_RMS_THRESHOLD = 0.006;
const LOOPBACK_RE = /stereo mix|what u hear|wave out|cable output|vb-audio|loopback/i;

const IDB_NAME = "BriefReadyRecordingsDB";
const IDB_STORE = "chunks";
const IDB_VERSION = 1;

let tabStream = null;
let micStream = null;
let captureCtx = null;
let playbackCtx = null;
let workletNode = null;
let silentGain = null;
let startedAtMs = 0;
let running = false;
let currentRecordingId = null;
let chunkSeq = 0;
let totalPcmBytes = 0;
let pendingWrites = [];
let telemetry = createEmptyTelemetry();

function createEmptyTelemetry() {
  return {
    durationMs: 0,
    bytesRecorded: 0,
    chunksRecorded: 0,
    channels: {
      tab: { rms: 0, maxRms: 0, peak: 0, detected: false, activeMs: 0, frames: 0, sampleRate: null },
      mic: { rms: 0, maxRms: 0, peak: 0, detected: false, activeMs: 0, frames: 0, sampleRate: null, label: null },
    },
    simultaneousDetected: false,
    overlapDetected: false,
    overlapMs: 0,
  };
}

function sendTelemetry() {
  chrome.runtime.sendMessage({
    type: "OFFSCREEN_TELEMETRY",
    telemetry,
  }).catch(() => {});
}

// --- IndexedDB helpers for crash-safe recording buffer & upload retry ---

function openDb() {
  return new Promise((resolve, reject) => {
    const req = indexedDB.open(IDB_NAME, IDB_VERSION);
    req.onupgradeneeded = () => {
      const db = req.result;
      if (!db.objectStoreNames.contains(IDB_STORE)) {
        const store = db.createObjectStore(IDB_STORE, { keyPath: "key" });
        store.createIndex("by_recording", "recordingId", { unique: false });
      }
    };
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
}

async function storeChunk(recordingId, seq, buffer) {
  const db = await openDb();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(IDB_STORE, "readwrite");
    const store = tx.objectStore(IDB_STORE);
    store.put({
      key: `${recordingId}:${String(seq).padStart(8, "0")}`,
      recordingId,
      seq,
      buffer,
    });
    tx.oncomplete = () => {
      db.close();
      resolve();
    };
    tx.onerror = () => {
      db.close();
      reject(tx.error);
    };
  });
}

async function loadChunksForRecording(recordingId) {
  const db = await openDb();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(IDB_STORE, "readonly");
    const idx = tx.objectStore(IDB_STORE).index("by_recording");
    const req = idx.getAll(recordingId);
    req.onsuccess = () => {
      db.close();
      const rows = (req.result || []).sort((a, b) => a.seq - b.seq);
      resolve(rows.map((r) => r.buffer));
    };
    req.onerror = () => {
      db.close();
      reject(req.error);
    };
  });
}

async function clearRecordingChunks(recordingId) {
  const db = await openDb();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(IDB_STORE, "readwrite");
    const store = tx.objectStore(IDB_STORE);
    const idx = store.index("by_recording");
    const req = idx.getAllKeys(recordingId);
    req.onsuccess = () => {
      for (const k of req.result || []) store.delete(k);
    };
    tx.oncomplete = () => {
      db.close();
      resolve();
    };
    tx.onerror = () => {
      db.close();
      reject(tx.error);
    };
  });
}

function buildWavHeader(dataByteLength) {
  const byteRate = SAMPLE_RATE * CHANNELS * (BITS_PER_SAMPLE / 8);
  const blockAlign = CHANNELS * (BITS_PER_SAMPLE / 8);
  const header = new ArrayBuffer(44);
  const view = new DataView(header);

  const writeStr = (offset, str) => {
    for (let i = 0; i < str.length; i++) view.setUint8(offset + i, str.charCodeAt(i));
  };

  writeStr(0, "RIFF");
  view.setUint32(4, 36 + dataByteLength, true);
  writeStr(8, "WAVE");
  writeStr(12, "fmt ");
  view.setUint32(16, 16, true); // PCM fmt chunk size
  view.setUint16(20, 1, true); // AudioFormat = 1 (PCM)
  view.setUint16(22, CHANNELS, true);
  view.setUint32(24, SAMPLE_RATE, true);
  view.setUint32(28, byteRate, true);
  view.setUint16(32, blockAlign, true);
  view.setUint16(34, BITS_PER_SAMPLE, true);
  writeStr(36, "data");
  view.setUint32(40, dataByteLength, true);

  return header;
}

async function assembleWavBlob(recordingId) {
  const buffers = await loadChunksForRecording(recordingId);
  const dataByteLength = buffers.reduce((sum, b) => sum + b.byteLength, 0);
  if (dataByteLength === 0) {
    throw new Error("No audio data was captured during this recording.");
  }
  const header = buildWavHeader(dataByteLength);
  const blob = new Blob([header, ...buffers], { type: "audio/wav" });
  const durationSeconds = dataByteLength / (SAMPLE_RATE * CHANNELS * (BITS_PER_SAMPLE / 8));
  return { blob, sizeBytes: blob.size, durationSeconds };
}

async function uploadRecording({ recordingId, backendUrl, meetingId, extToken, durationSeconds }) {
  const { blob, sizeBytes, durationSeconds: computedDur } = await assembleWavBlob(recordingId);
  const finalDur = durationSeconds || computedDur;
  const form = new FormData();
  form.append("file", blob, `briefready-meeting-${meetingId}-${recordingId}.wav`);
  form.append("client_upload_id", recordingId);
  form.append("duration_seconds", String(finalDur.toFixed(2)));
  form.append("run_gemini", "true");

  const base = backendUrl.replace(/\/+$/, "");
  const resp = await fetch(`${base}/api/extension/meetings/${meetingId}/upload-recording`, {
    method: "POST",
    headers: { Authorization: `Bearer ${extToken}` },
    body: form,
  });
  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) {
    throw new Error(data.detail || `Upload failed with HTTP ${resp.status}.`);
  }
  // Remove buffered audio chunks from IndexedDB only AFTER backend confirms receipt
  await clearRecordingChunks(recordingId).catch(() => {});
  return { ...data, sizeBytes, durationSeconds: finalDur };
}

async function startCapture(streamId, recordingId, micDeviceId = null) {
  if (running) {
    await stopCapture();
  }
  telemetry = createEmptyTelemetry();
  currentRecordingId = recordingId;
  chunkSeq = 0;
  totalPcmBytes = 0;
  pendingWrites = [];

  // 1. Capture Google Meet tab audio
  try {
    tabStream = await navigator.mediaDevices.getUserMedia({
      audio: {
        mandatory: {
          chromeMediaSource: "tab",
          chromeMediaSourceId: streamId,
        },
      },
      video: false,
    });
  } catch (err) {
    throw new Error(`Failed to capture Google Meet tab audio: ${err.message || err}`);
  }

  // 2. Keep Meet playback audible and unmuted in speakers/headphones
  playbackCtx = new AudioContext();
  const playbackSource = playbackCtx.createMediaStreamSource(tabStream);
  playbackSource.connect(playbackCtx.destination);
  if (playbackCtx.state === "suspended") {
    await playbackCtx.resume();
  }

  // 3. Capture real physical microphone (skip Windows loopback devices)
  const baseMicAudio = {
    echoCancellation: true,
    noiseSuppression: true,
    autoGainControl: true,
  };
  let allInputs = [];
  try {
    const devices = await navigator.mediaDevices.enumerateDevices();
    allInputs = devices.filter((d) => d.kind === "audioinput");
  } catch {
    allInputs = [];
  }

  const realInputs = allInputs.filter(
    (d) =>
      d.deviceId !== "default" &&
      d.deviceId !== "communications" &&
      d.label &&
      !LOOPBACK_RE.test(d.label)
  );
  const savedIsLoopback =
    Boolean(micDeviceId) &&
    allInputs.some((d) => d.deviceId === micDeviceId && LOOPBACK_RE.test(d.label || ""));

  let preferredMicId = !savedIsLoopback && micDeviceId ? micDeviceId : null;
  if (!preferredMicId && realInputs.length > 0) {
    preferredMicId = realInputs[0].deviceId;
  }

  async function openMic(deviceId, useExact = false) {
    const audio = deviceId
      ? { ...baseMicAudio, deviceId: useExact ? { exact: deviceId } : { ideal: deviceId } }
      : baseMicAudio;
    return navigator.mediaDevices.getUserMedia({ audio, video: false });
  }

  try {
    micStream = await openMic(preferredMicId, Boolean(preferredMicId));
  } catch {
    let recovered = false;
    for (const candidate of realInputs) {
      if (candidate.deviceId === preferredMicId) continue;
      try {
        micStream = await openMic(candidate.deviceId, true);
        recovered = true;
        break;
      } catch {
        // try next device
      }
    }
    if (!recovered) {
      try {
        micStream = await openMic(null, false);
      } catch (err2) {
        await stopCapture();
        throw new Error(
          `Microphone permission failed (${err2.name || "Error"}): ${err2.message || err2}. Open Microphone Setup in Settings to grant access.`
        );
      }
    }
  }

  // Double-check chosen track isn't loopback
  const initialMicTrack = micStream.getAudioTracks()[0];
  if (initialMicTrack && LOOPBACK_RE.test(initialMicTrack.label || "") && realInputs.length > 0) {
    for (const candidate of realInputs) {
      try {
        const replacement = await openMic(candidate.deviceId, true);
        const repTrack = replacement.getAudioTracks()[0];
        if (repTrack && !LOOPBACK_RE.test(repTrack.label || "")) {
          micStream.getTracks().forEach((t) => t.stop());
          micStream = replacement;
          break;
        }
        replacement.getTracks().forEach((t) => t.stop());
      } catch {}
    }
  }

  const tabTrack = tabStream.getAudioTracks()[0];
  const micTrack = micStream.getAudioTracks()[0];
  telemetry.channels.tab.sampleRate = tabTrack?.getSettings?.().sampleRate || playbackCtx.sampleRate;
  telemetry.channels.mic.sampleRate = micTrack?.getSettings?.().sampleRate || playbackCtx.sampleRate;
  telemetry.channels.mic.label = micTrack?.label || "Default Microphone";
  if (LOOPBACK_RE.test(telemetry.channels.mic.label)) {
    telemetry.channels.mic.loopbackWarning = true;
  }

  if (tabTrack) {
    tabTrack.addEventListener("ended", () => {
      if (running) chrome.runtime.sendMessage({ type: "OFFSCREEN_TRACK_ENDED", channel: "tab" }).catch(() => {});
    });
  }
  if (micTrack) {
    micTrack.addEventListener("ended", () => {
      if (running) chrome.runtime.sendMessage({ type: "OFFSCREEN_TRACK_ENDED", channel: "mic" }).catch(() => {});
    });
  }

  // 4. Separate stereo graph (Ch 0 = Meet Tab, Ch 1 = Microphone)
  captureCtx = new AudioContext();
  await captureCtx.audioWorklet.addModule(chrome.runtime.getURL("dual-channel-worklet.js"));

  const tabSource = captureCtx.createMediaStreamSource(tabStream);
  const micSource = captureCtx.createMediaStreamSource(micStream);
  const merger = captureCtx.createChannelMerger(2);
  tabSource.connect(merger, 0, 0);
  micSource.connect(merger, 0, 1);

  workletNode = new AudioWorkletNode(captureCtx, "dual-channel-diagnostic", {
    numberOfInputs: 1,
    numberOfOutputs: 1,
    channelCount: 2,
    channelCountMode: "explicit",
    channelInterpretation: "discrete",
  });

  silentGain = captureCtx.createGain();
  silentGain.gain.value = 0;

  merger.connect(workletNode);
  workletNode.connect(silentGain);
  silentGain.connect(captureCtx.destination);

  startedAtMs = Date.now();
  running = true;

  let flushResolver = null;
  workletNode.port.onmessage = (event) => {
    const d = event.data;
    if (d.type === "flushed") {
      if (flushResolver) flushResolver();
      return;
    }
    if (d.type === "pcm" && currentRecordingId) {
      const seq = chunkSeq++;
      const buf = d.buffer;
      totalPcmBytes += buf.byteLength;
      telemetry.bytesRecorded = totalPcmBytes + 44;
      telemetry.chunksRecorded = chunkSeq;
      const p = storeChunk(currentRecordingId, seq, buf).catch(() => {});
      pendingWrites.push(p);
      if (pendingWrites.length > 50) pendingWrites = pendingWrites.slice(-20);
      return;
    }
    if (!running || d.type !== "metrics") return;

    const deltaMs = d.durationDeltaMs || 0;
    const tabActive = d.tabRms >= TAB_SPEECH_RMS_THRESHOLD;
    const micActive = d.micRms >= MIC_SPEECH_RMS_THRESHOLD;

    telemetry.durationMs = Date.now() - startedAtMs;
    telemetry.channels.tab.rms = Number(d.tabRms.toFixed(5));
    telemetry.channels.tab.maxRms = Math.max(telemetry.channels.tab.maxRms, Number(d.tabRms.toFixed(5)));
    telemetry.channels.tab.peak = Math.max(telemetry.channels.tab.peak, Number(d.tabPeak.toFixed(5)));
    telemetry.channels.tab.frames += 1;
    if (tabActive) {
      telemetry.channels.tab.detected = true;
      telemetry.channels.tab.activeMs += Math.round(deltaMs);
    }

    telemetry.channels.mic.rms = Number(d.micRms.toFixed(5));
    telemetry.channels.mic.maxRms = Math.max(telemetry.channels.mic.maxRms, Number(d.micRms.toFixed(5)));
    telemetry.channels.mic.peak = Math.max(telemetry.channels.mic.peak, Number(d.micPeak.toFixed(5)));
    telemetry.channels.mic.frames += 1;
    if (micActive) {
      telemetry.channels.mic.detected = true;
      telemetry.channels.mic.activeMs += Math.round(deltaMs);
    }

    if (telemetry.channels.tab.detected && telemetry.channels.mic.detected) {
      telemetry.simultaneousDetected = true;
    }
    if (tabActive && micActive) {
      telemetry.overlapDetected = true;
      telemetry.overlapMs += Math.round(deltaMs);
    }

    sendTelemetry();
  };

  // Expose flush hook for stopCapture
  startCapture._waitFlush = () =>
    new Promise((resolve) => {
      flushResolver = resolve;
      if (workletNode) {
        workletNode.port.postMessage({ type: "flush" });
      } else {
        resolve();
      }
      setTimeout(resolve, 600);
    });

  if (captureCtx.state === "suspended") {
    await captureCtx.resume();
  }

  return {
    ok: true,
    recordingId: currentRecordingId,
    playbackPassThrough: true,
    tabSampleRate: telemetry.channels.tab.sampleRate,
    micSampleRate: telemetry.channels.mic.sampleRate,
    micLabel: telemetry.channels.mic.label,
  };
}

async function stopCapture() {
  if (running && startCapture._waitFlush) {
    try {
      await startCapture._waitFlush();
    } catch {}
    startCapture._waitFlush = null;
  }
  running = false;
  await Promise.allSettled(pendingWrites);
  pendingWrites = [];

  let tabTracksStopped = 0;
  let micTracksStopped = 0;

  if (workletNode) {
    try {
      workletNode.port.onmessage = null;
      workletNode.disconnect();
    } catch {}
    workletNode = null;
  }
  if (silentGain) {
    try {
      silentGain.disconnect();
    } catch {}
    silentGain = null;
  }
  if (tabStream) {
    for (const track of tabStream.getTracks()) {
      track.stop();
      tabTracksStopped += 1;
    }
    tabStream = null;
  }
  if (micStream) {
    for (const track of micStream.getTracks()) {
      track.stop();
      micTracksStopped += 1;
    }
    micStream = null;
  }
  if (captureCtx) {
    try {
      await captureCtx.close();
    } catch {}
    captureCtx = null;
  }
  if (playbackCtx) {
    try {
      await playbackCtx.close();
    } catch {}
    playbackCtx = null;
  }

  return {
    ok: true,
    recordingId: currentRecordingId,
    bytesRecorded: totalPcmBytes > 0 ? totalPcmBytes + 44 : 0,
    chunksRecorded: chunkSeq,
    durationSeconds: totalPcmBytes / (SAMPLE_RATE * CHANNELS * (BITS_PER_SAMPLE / 8)),
    tabTracksStopped,
    micTracksStopped,
  };
}

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  if (!msg || msg.target !== "offscreen") return false;
  (async () => {
    try {
      if (msg.type === "OFFSCREEN_START") {
        const res = await startCapture(msg.streamId, msg.recordingId, msg.micDeviceId || null);
        sendResponse(res);
      } else if (msg.type === "OFFSCREEN_STOP") {
        const res = await stopCapture();
        sendResponse(res);
      } else if (msg.type === "OFFSCREEN_UPLOAD") {
        const res = await uploadRecording(msg.payload);
        sendResponse({ ok: true, ...res });
      } else if (msg.type === "OFFSCREEN_DISCARD") {
        if (msg.recordingId) await clearRecordingChunks(msg.recordingId).catch(() => {});
        sendResponse({ ok: true });
      } else {
        sendResponse({ ok: false, error: `Unknown offscreen message: ${msg.type}` });
      }
    } catch (err) {
      sendResponse({ ok: false, error: err.message || String(err) });
    }
  })();
  return true;
});
