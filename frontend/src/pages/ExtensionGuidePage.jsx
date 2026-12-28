import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Check,
  Copy,
  Download,
  HelpCircle,
  Shield,
} from "lucide-react";

const INSTALL_STEPS = [
  "Extract the downloaded ZIP into a permanent folder on your computer.",
  "Open Google Chrome and navigate to chrome://extensions.",
  "Toggle Developer mode ON in the top-right corner.",
  "Click Load unpacked in the top-left corner.",
  "Select the extracted folder that directly contains manifest.json.",
  "Click the Extensions puzzle icon in Chrome's toolbar and pin BriefReady.",
];

const USE_STEPS = [
  "Open or schedule a Google Meet call from BriefReady → Meetings.",
  "Join the meeting in Chrome (https://meet.google.com/...).",
  "Click the pinned BriefReady extension icon and confirm the project/meeting.",
  "Run Mic Setup once if prompted and verify your physical microphone.",
  "Obtain participant consent and check the consent box in the popup.",
  "Click Start Recording — Meet audio stays audible while the REC badge shows.",
  "When the meeting finishes, click Stop Recording.",
  "Wait for the WAV upload and post-meeting Groq Whisper transcription.",
  "Open the meeting in BriefReady to review the transcript and Gemini insights.",
  "Approve items to update requirements, tasks, commitments, or client questions.",
];

const TROUBLESHOOTING = [
  {
    q: "Why must I click Start Recording inside the popup?",
    a: "Chrome Manifest V3 requires an explicit user gesture on the active tab before tabCapture can access meeting audio. Silent background recording is intentionally blocked.",
  },
  {
    q: "Microphone access fails or records speaker echo",
    a: "Open Extension → Mic Setup in a tab, grant access, and choose your headset or physical microphone. Windows loopback devices (like Stereo Mix) are flagged automatically.",
  },
  {
    q: "Upload fails after stopping a recording",
    a: "Your audio stays buffered safely in Chrome IndexedDB until the local backend confirms receipt. Start BriefReady on port 8000 and click Retry Upload.",
  },
  {
    q: "Transcription failed or API key missing",
    a: "Verify GROQ_API_KEY is configured in backend/.env (or your host environment variables) and check Settings → Audio Transcription (Groq Whisper). Your recording stays saved safely — click Retry Transcription on the meeting page.",
  },
  {
    q: "Extension pairing expired or revoked",
    a: "Open the extension popup → Settings → Disconnect. Generate a new 6-character code under Meetings → Pair Extension and reconnect.",
  },
];

export default function ExtensionGuidePage() {
  const [meta, setMeta] = useState({
    version: "1.0.0",
    filename: "briefready-extension-v1.0.0.zip",
    download_url: "/downloads/briefready-extension-v1.0.0.zip",
    size_kb: "41.1",
    sha256: "",
  });
  const [copiedHash, setCopiedHash] = useState(false);

  useEffect(() => {
    fetch("/downloads/briefready-extension-meta.json")
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        if (data?.version) setMeta(data);
      })
      .catch(() => {});
  }, []);

  async function handleCopyChecksum() {
    if (!meta.sha256) return;
    try {
      await navigator.clipboard.writeText(meta.sha256);
      setCopiedHash(true);
      setTimeout(() => setCopiedHash(false), 1800);
    } catch {}
  }

  return (
    <div className="max-w-3xl space-y-6">
      {/* Step 1: Download */}
      <section className="surface-card p-6">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
          <div>
            <p className="text-xs font-medium uppercase tracking-wide text-zinc-400">
              Step 1 · Download
            </p>
            <h2 className="mt-1 text-lg font-semibold tracking-tight text-navy-900">
              BriefReady Chrome Extension (v{meta.version})
            </h2>
            <p className="mt-1.5 text-xs leading-relaxed text-zinc-600">
              Manifest V3 extension that records Google Meet tab audio and your microphone on separate channels, then uploads the recording to your BriefReady backend for post-meeting Groq Whisper API transcription.
            </p>
          </div>
          <a
            href={meta.download_url}
            download={meta.filename}
            className="btn-primary shrink-0 text-xs"
          >
            <Download className="h-3.5 w-3.5" />
            Download ZIP ({meta.size_kb} KB)
          </a>
        </div>

        <div className="mt-4 flex flex-wrap items-center justify-between gap-2 rounded-md border border-zinc-200 bg-zinc-50 px-3 py-2 text-[11px] text-zinc-600">
          <span>
            Status: <strong className="text-navy-900">Unpacked release</strong> (not yet published on Chrome Web Store)
          </span>
          {meta.sha256 && (
            <button
              type="button"
              onClick={handleCopyChecksum}
              className="inline-flex items-center gap-1 font-mono text-zinc-600 hover:text-navy-900"
            >
              {copiedHash ? <Check className="h-3 w-3 text-emerald-600" /> : <Copy className="h-3 w-3" />}
              SHA-256: {meta.sha256.slice(0, 12)}…
            </button>
          )}
        </div>
      </section>

      {/* Step 2: Install */}
      <section className="surface-card p-6">
        <p className="text-xs font-medium uppercase tracking-wide text-zinc-400">
          Step 2 · Install
        </p>
        <h3 className="mt-1 text-sm font-semibold text-navy-900">
          Load unpacked in Chrome, Edge, or Brave
        </h3>
        <ol className="mt-4 space-y-2.5 text-xs text-zinc-700">
          {INSTALL_STEPS.map((text, idx) => (
            <li key={text} className="flex items-start gap-3">
              <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded border border-zinc-200 bg-zinc-50 text-[11px] font-medium text-zinc-600">
                {idx + 1}
              </span>
              <span className="leading-relaxed">{text}</span>
            </li>
          ))}
        </ol>
      </section>

      {/* Step 3: Connect */}
      <section className="surface-card p-6">
        <p className="text-xs font-medium uppercase tracking-wide text-zinc-400">
          Step 3 · Connect
        </p>
        <h3 className="mt-1 text-sm font-semibold text-navy-900">
          Pair with your local BriefReady backend
        </h3>
        <p className="mt-2 text-xs leading-relaxed text-zinc-600">
          Open{" "}
          <Link to="/meetings" className="font-medium text-brand-700 hover:underline">
            Meetings → Pair Extension
          </Link>{" "}
          to generate a 6-character pairing code (valid for 10 minutes). Paste it into the extension popup and click <strong>Connect</strong>. The extension connects to <code>http://127.0.0.1:8000</code> by default (configurable in popup Settings).
        </p>
      </section>

      {/* Step 4: Use */}
      <section className="surface-card p-6">
        <p className="text-xs font-medium uppercase tracking-wide text-zinc-400">
          Step 4 · Use
        </p>
        <h3 className="mt-1 text-sm font-semibold text-navy-900">
          Post-meeting recording workflow
        </h3>
        <ol className="mt-4 grid gap-2 text-xs text-zinc-700 sm:grid-cols-2">
          {USE_STEPS.map((text, idx) => (
            <li key={text} className="flex items-start gap-2.5 rounded-md border border-zinc-100 bg-zinc-50/70 px-3 py-2">
              <span className="font-mono text-[11px] text-zinc-400">
                {String(idx + 1).padStart(2, "0")}
              </span>
              <span className="leading-relaxed">{text}</span>
            </li>
          ))}
        </ol>
      </section>

      {/* Step 5: Troubleshooting */}
      <section className="surface-card p-6">
        <p className="text-xs font-medium uppercase tracking-wide text-zinc-400">
          Step 5 · Troubleshooting
        </p>
        <div className="mt-3 divide-y divide-zinc-100">
          {TROUBLESHOOTING.map((item) => (
            <div key={item.q} className="py-3 first:pt-0 last:pb-0">
              <h4 className="flex items-center gap-2 text-xs font-semibold text-navy-900">
                <HelpCircle className="h-3.5 w-3.5 text-zinc-400" />
                {item.q}
              </h4>
              <p className="mt-1 pl-5 text-xs leading-relaxed text-zinc-600">{item.a}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Privacy Notice */}
      <div className="surface-card flex items-start gap-3 p-4 text-xs text-zinc-600">
        <Shield className="mt-0.5 h-4 w-4 shrink-0 text-zinc-500" />
        <p className="leading-relaxed">
          Recording starts only after explicit participant consent and user click. Audio is uploaded securely to your BriefReady backend for Groq Whisper transcription (<code>GROQ_API_KEY</code>); text transcripts are sent to Google Gemini only when configured in <code>backend/.env</code>. Read the{" "}
          <Link to="/privacy" className="font-medium text-brand-700 hover:underline">
            Privacy Policy
          </Link>
          .
        </p>
      </div>
    </div>
  );
}
