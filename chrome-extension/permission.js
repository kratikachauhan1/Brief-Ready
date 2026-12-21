const grantBtn = document.getElementById("grant-btn");
const stopBtn = document.getElementById("stop-test-btn");
const micSelect = document.getElementById("mic-select");
const meterEl = document.getElementById("mic-meter");
const metaEl = document.getElementById("mic-meta");
const statusEl = document.getElementById("status");

let testStream = null;
let testCtx = null;
let rafId = null;
let peakSeen = 0;

function showStatus(msg, ok = true) {
  statusEl.className = `status ${ok ? "ok" : "err"}`;
  statusEl.textContent = msg;
}

function stopLiveTest() {
  if (rafId) cancelAnimationFrame(rafId);
  rafId = null;
  if (testStream) {
    testStream.getTracks().forEach((t) => t.stop());
    testStream = null;
  }
  if (testCtx) {
    testCtx.close().catch(() => {});
    testCtx = null;
  }
  stopBtn.disabled = true;
}

const LOOPBACK_RE = /stereo mix|what u hear|wave out|cable output|vb-audio|loopback|mix\b/i;

function isLoopbackLabel(label) {
  return LOOPBACK_RE.test(label || "");
}

async function listInputs() {
  const devices = await navigator.mediaDevices.enumerateDevices();
  const inputs = devices.filter((d) => d.kind === "audioinput");
  const saved = (await chrome.storage.local.get("brSelectedMicDeviceId"))?.brSelectedMicDeviceId || "";
  micSelect.innerHTML = `<option value="">System Default Microphone</option>`;
  let firstRealMicId = "";
  let chosenIsLoopback = false;
  for (const d of inputs) {
    const label = d.label || `Microphone (${d.deviceId.slice(0, 6)})`;
    const isLoopback = isLoopbackLabel(label);
    if (!isLoopback && !firstRealMicId && d.deviceId !== "default" && d.deviceId !== "communications") {
      firstRealMicId = d.deviceId;
    }
    const opt = document.createElement("option");
    opt.value = d.deviceId;
    opt.textContent = isLoopback ? `${label} (⚠ Loopback — NOT your voice!)` : label;
    if (d.deviceId === saved) {
      if (isLoopback) {
        chosenIsLoopback = true;
      } else {
        opt.selected = true;
      }
    }
    micSelect.appendChild(opt);
  }
  if (chosenIsLoopback && firstRealMicId) {
    micSelect.value = firstRealMicId;
    await chrome.storage.local.set({ brSelectedMicDeviceId: firstRealMicId });
  }
  return { inputs, firstRealMicId };
}

async function startLiveTest(deviceId) {
  stopLiveTest();
  peakSeen = 0;
  const constraints = {
    audio: {
      echoCancellation: true,
      noiseSuppression: true,
      autoGainControl: true,
      ...(deviceId ? { deviceId: { exact: deviceId } } : {}),
    },
    video: false,
  };
  testStream = await navigator.mediaDevices.getUserMedia(constraints);
  const track = testStream.getAudioTracks()[0];
  testCtx = new AudioContext();
  const src = testCtx.createMediaStreamSource(testStream);
  const analyser = testCtx.createAnalyser();
  analyser.fftSize = 512;
  src.connect(analyser);
  const buf = new Float32Array(analyser.fftSize);
  stopBtn.disabled = false;

  const tick = () => {
    if (!testStream) return;
    analyser.getFloatTimeDomainData(buf);
    let sumSq = 0;
    let peak = 0;
    for (let i = 0; i < buf.length; i++) {
      sumSq += buf[i] * buf[i];
      const av = Math.abs(buf[i]);
      if (av > peak) peak = av;
    }
    const rms = Math.sqrt(sumSq / buf.length);
    peakSeen = Math.max(peakSeen, peak);
    meterEl.style.width = `${Math.min(100, Math.round((rms / 0.2) * 100))}%`;
    metaEl.textContent = `${track?.label || "Microphone"} — RMS: ${rms.toFixed(3)} · Peak seen: ${peakSeen.toFixed(3)}`;
    rafId = requestAnimationFrame(tick);
  };
  rafId = requestAnimationFrame(tick);
  await chrome.storage.local.set({ brMicPermissionGranted: true });
  const chosenLabel = track?.label || "Default";
  if (isLoopbackLabel(chosenLabel)) {
    showStatus(
      `WARNING: "${chosenLabel}" is a Windows loopback device (records speaker audio, NOT your voice!). Select your physical Microphone Array / Headset Microphone above!`,
      false
    );
  } else {
    // Persist the verified non-loopback deviceId so offscreen capture uses this exact mic
    const activeDeviceId = track?.getSettings?.().deviceId || deviceId || "";
    if (activeDeviceId) {
      await chrome.storage.local.set({
        brSelectedMicDeviceId: activeDeviceId,
        brSelectedMicLabel: chosenLabel,
      });
    }
    showStatus(
      `Real microphone active (${chosenLabel}). Say "testing 1-2-3" — verify the blue bar moves and Peak > 0.05. Click Stop Test when done.`
    );
  }
}

grantBtn.addEventListener("click", async () => {
  try {
    // Prime permission first so enumerateDevices() returns full labels
    const temp = await navigator.mediaDevices.getUserMedia({ audio: true, video: false });
    temp.getTracks().forEach((t) => t.stop());
    const { firstRealMicId } = await listInputs();
    const saved = (await chrome.storage.local.get("brSelectedMicDeviceId"))?.brSelectedMicDeviceId || "";
    let chosen = micSelect.value || saved || "";
    // If nothing chosen yet (or default is loopback), auto-select first real physical mic!
    if (!chosen && firstRealMicId) {
      chosen = firstRealMicId;
      micSelect.value = chosen;
      await chrome.storage.local.set({ brSelectedMicDeviceId: chosen });
    }
    await startLiveTest(chosen || null);
  } catch (err) {
    await chrome.storage.local.set({ brMicPermissionGranted: false });
    showStatus(`Permission denied or failed (${err.name}): ${err.message}`, false);
  }
});

micSelect.addEventListener("change", async () => {
  const chosen = micSelect.value;
  await chrome.storage.local.set({ brSelectedMicDeviceId: chosen || null });
  if (testStream) {
    try {
      await startLiveTest(chosen || null);
    } catch (err) {
      showStatus(`Could not switch mic: ${err.message}`, false);
    }
  }
});

stopBtn.addEventListener("click", () => {
  stopLiveTest();
  showStatus("Mic test stopped and saved. You can now switch to Google Meet and click Start Capture.");
});

window.addEventListener("unload", stopLiveTest);
listInputs().catch(() => {});
