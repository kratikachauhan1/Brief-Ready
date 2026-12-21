// BriefReady v1.0.0 — Stereo Dual-Channel AudioWorkletProcessor
// Input channel 0 (Left)  = Google Meet tab audio (remote client / participants)
// Input channel 1 (Right) = Freelancer microphone audio ("You")
// Emits:
//   1. Real-time RMS/peak diagnostic metrics (~150 ms) for genuine level meters
//   2. Interleaved stereo Int16 PCM downsampled to 16 kHz (~256 ms) for local WAV recording

const TARGET_SAMPLE_RATE = 16000;
const PCM_CHUNK_FRAMES = 4096; // 4096 stereo frames @ 16 kHz = 256 ms per chunk (16 KB)

class DualChannelDiagnosticProcessor extends AudioWorkletProcessor {
  constructor() {
    super();
    this._framesSinceReport = 0;
    this._reportIntervalFrames = Math.round(sampleRate * 0.15);
    this._tabSumSq = 0;
    this._micSumSq = 0;
    this._tabPeak = 0;
    this._micPeak = 0;
    this._tabCount = 0;
    this._micCount = 0;

    this._ratio = sampleRate / TARGET_SAMPLE_RATE;
    this._phase = 0;
    this._pcmBuf = new Int16Array(PCM_CHUNK_FRAMES * 2);
    this._pcmIdx = 0;
    this._stopping = false;

    this.port.onmessage = (event) => {
      if (event.data?.type === "flush") {
        this._flushPcm();
        this._stopping = true;
        this.port.postMessage({ type: "flushed" });
      }
    };
  }

  _floatToInt16(v) {
    const clamped = Math.max(-1, Math.min(1, v));
    return clamped < 0 ? Math.round(clamped * 32768) : Math.round(clamped * 32767);
  }

  _flushPcm() {
    if (this._pcmIdx > 0) {
      const partial = this._pcmBuf.slice(0, this._pcmIdx);
      this.port.postMessage({ type: "pcm", buffer: partial.buffer }, [partial.buffer]);
      this._pcmIdx = 0;
    }
  }

  process(inputs) {
    if (this._stopping) return false;
    const input = inputs[0];
    if (!input || input.length === 0) return true;

    const tabCh = input[0];
    const micCh = input[1];
    const blockSize = (tabCh || micCh)?.length || 128;

    for (let i = 0; i < blockSize; i++) {
      const lv = tabCh ? tabCh[i] : 0;
      const rv = micCh ? micCh[i] : 0;

      if (tabCh) {
        this._tabSumSq += lv * lv;
        const al = Math.abs(lv);
        if (al > this._tabPeak) this._tabPeak = al;
      }
      if (micCh) {
        this._micSumSq += rv * rv;
        const ar = Math.abs(rv);
        if (ar > this._micPeak) this._micPeak = ar;
      }

      this._phase += 1;
      if (this._phase >= this._ratio) {
        this._phase -= this._ratio;
        this._pcmBuf[this._pcmIdx++] = this._floatToInt16(lv); // Ch 0 = Meet Tab (Client)
        this._pcmBuf[this._pcmIdx++] = this._floatToInt16(rv); // Ch 1 = Microphone (You)
        if (this._pcmIdx >= this._pcmBuf.length) {
          const out = new Int16Array(this._pcmBuf);
          this.port.postMessage({ type: "pcm", buffer: out.buffer }, [out.buffer]);
          this._pcmIdx = 0;
        }
      }
    }

    if (tabCh) this._tabCount += tabCh.length;
    if (micCh) this._micCount += micCh.length;
    this._framesSinceReport += blockSize;

    if (this._framesSinceReport >= this._reportIntervalFrames) {
      const tabRms = this._tabCount > 0 ? Math.sqrt(this._tabSumSq / this._tabCount) : 0;
      const micRms = this._micCount > 0 ? Math.sqrt(this._micSumSq / this._micCount) : 0;

      this.port.postMessage({
        type: "metrics",
        tabRms,
        tabPeak: this._tabPeak,
        tabSamples: this._tabCount,
        micRms,
        micPeak: this._micPeak,
        micSamples: this._micCount,
        durationDeltaMs: (this._framesSinceReport / sampleRate) * 1000,
      });

      this._framesSinceReport = 0;
      this._tabSumSq = 0;
      this._micSumSq = 0;
      this._tabPeak = 0;
      this._micPeak = 0;
      this._tabCount = 0;
      this._micCount = 0;
    }

    return true;
  }
}

registerProcessor("dual-channel-diagnostic", DualChannelDiagnosticProcessor);
