import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight,
  CalendarClock,
  Check,
  CheckSquare,
  Chrome,
  Copy,
  Cpu,
  Download,
  FileText,
  HelpCircle,
  ListChecks,
  Mic,
  ShieldCheck,
  Sparkles,
} from "lucide-react";

const WORKFLOW_STEPS = [
  {
    step: "01",
    title: "Schedule & join Google Meet",
    desc: "Link every client meeting directly to a project so transcripts, tasks, and decisions stay in context.",
    icon: CalendarClock,
  },
  {
    step: "02",
    title: "Capture separate audio channels",
    desc: "Our Manifest V3 extension records remote Meet tab audio and your microphone separately while playback stays audible.",
    icon: Mic,
  },
  {
    step: "03",
    title: "Transcribe via Groq Whisper API",
    desc: "Audio uploads securely to your BriefReady backend and transcribes via Groq Whisper (whisper-large-v3) — automatic chunking for long calls, zero bots.",
    icon: Cpu,
  },
  {
    step: "04",
    title: "Review requirements & questions",
    desc: "Optional Gemini analysis extracts requirements, open client questions, and tasks linked to verbatim quotes.",
    icon: Sparkles,
  },
  {
    step: "05",
    title: "Approve & export project brief",
    desc: "Every update requires your explicit approval. Keep your checklist complete and export a clean PDF brief.",
    icon: FileText,
  },
];

const EXTENSION_STEPS = [
  {
    num: "1",
    title: "Download the ZIP",
    desc: "Save briefready-extension-v1.0.0.zip to your computer using the button below.",
  },
  {
    num: "2",
    title: "Extract to a folder",
    desc: "Right-click the archive and extract it so manifest.json sits directly inside the folder.",
  },
  {
    num: "3",
    title: "Open chrome://extensions",
    desc: "Navigate to chrome://extensions in Chrome, Edge, or Brave.",
  },
  {
    num: "4",
    title: "Enable Developer mode",
    desc: "Toggle Developer mode ON in the top-right corner of the Extensions page.",
  },
  {
    num: "5",
    title: "Load unpacked & pin",
    desc: "Click Load unpacked, choose the extracted folder, and pin BriefReady to your toolbar.",
  },
  {
    num: "6",
    title: "Pair & verify mic",
    desc: "Open Meetings → Pair Extension in BriefReady, enter the 6-character code, and run Mic Setup once.",
  },
];

export default function HomePage() {
  const [meta, setMeta] = useState({
    version: "1.0.0",
    filename: "briefready-extension-v1.0.0.zip",
    download_url: "/downloads/briefready-extension-v1.0.0.zip",
    size_kb: "32.2",
    sha256: "",
  });
  const [copiedHash, setCopiedHash] = useState(false);

  // Smooth scroll-reveal for below-the-fold sections
  useEffect(() => {
    const nodes = document.querySelectorAll(".reveal");
    if (!("IntersectionObserver" in window)) {
      nodes.forEach((n) => n.classList.add("is-visible"));
      return;
    }
    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add("is-visible");
            observer.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.12, rootMargin: "0px 0px -32px 0px" }
    );
    nodes.forEach((n) => observer.observe(n));
    return () => observer.disconnect();
  }, []);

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
    <div className="min-h-screen bg-canvas text-navy-900">
      {/* Global Home Topbar ONLY — zero workspace sidebar on the public Home Page */}
      <header className="sticky top-0 z-30 border-b border-zinc-200/80 bg-white/95 backdrop-blur-sm">
        <div className="mx-auto flex h-14 max-w-6xl items-center justify-between px-4 sm:px-6 lg:px-8">
          <Link to="/" className="flex items-center gap-2 focus:outline-none">
            <div className="flex h-6 w-6 items-center justify-center rounded-md bg-navy-900 text-white">
              <FileText className="h-3.5 w-3.5" />
            </div>
            <span className="text-[14px] font-semibold tracking-tight text-navy-900">
              BriefReady
            </span>
          </Link>

          <nav className="hidden items-center gap-6 text-[13px] font-medium text-zinc-600 md:flex">
            <a href="#workflow" className="transition-colors hover:text-navy-900">
              Workflow
            </a>
            <a href="#tools" className="transition-colors hover:text-navy-900">
              Core Tools
            </a>
            <a href="#extension-setup" className="transition-colors hover:text-navy-900">
              Extension Setup
            </a>
            <Link to="/privacy" className="transition-colors hover:text-navy-900">
              Privacy
            </Link>
          </nav>

          <div className="flex items-center gap-2.5">
            <a
              href="#extension-setup"
              className="btn-secondary hidden px-3 py-1.5 text-xs sm:inline-flex"
            >
              <Chrome className="h-3.5 w-3.5 text-zinc-500" />
              Get Extension
            </a>
            <Link to="/overview" className="btn-primary px-3.5 py-1.5 text-xs">
              Open Workspace
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
        </div>
      </header>

      <main>
        {/* Hero */}
        <section className="border-b border-zinc-200 bg-surface-soft">
          <div className="mx-auto grid max-w-6xl gap-12 px-4 py-16 sm:px-6 sm:py-24 lg:grid-cols-12 lg:items-center lg:px-8">
            <div className="animate-fade-up lg:col-span-6">
              <span className="inline-flex items-center gap-1.5 rounded-md border border-zinc-200 bg-zinc-50 px-2.5 py-1 text-[11px] font-medium text-zinc-600">
                <ShieldCheck className="h-3.5 w-3.5 text-brand-600" />
                Post-meeting Groq Whisper API · Human-reviewed briefs
              </span>

              <h1 className="mt-5 text-3xl font-semibold tracking-tight text-navy-900 sm:text-5xl sm:leading-[1.08]">
                Client calls turned into clear, reviewed project briefs.
              </h1>

              <p className="mt-4 max-w-lg text-[15px] leading-relaxed text-zinc-600">
                BriefReady helps freelancers and small agencies capture Google Meet calls, transcribe locally after the meeting, surface open client questions, and keep every requirement backed by verbatim quotes.
              </p>

              <div className="mt-7 flex flex-wrap items-center gap-3">
                <Link to="/overview" className="btn-primary px-4 py-2.5 text-sm">
                  Open Workspace
                  <ArrowRight className="h-4 w-4" />
                </Link>
                <a href="#extension-setup" className="btn-secondary px-4 py-2.5 text-sm">
                  <Download className="h-4 w-4 text-zinc-500" />
                  Install Extension
                </a>
                <a
                  href="#workflow"
                  className="px-2 py-2.5 text-sm font-medium text-zinc-500 hover:text-navy-900"
                >
                  See how it works
                </a>
              </div>

              <div className="mt-8 flex flex-wrap gap-x-6 gap-y-2 text-xs text-zinc-500">
                <span className="inline-flex items-center gap-1.5">
                  <Check className="h-3.5 w-3.5 text-emerald-600" /> Cloud Groq Whisper (API-only)
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <Check className="h-3.5 w-3.5 text-emerald-600" /> No cloud recording bots
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <Check className="h-3.5 w-3.5 text-emerald-600" /> Human approval before edits
                </span>
              </div>
            </div>

            {/* Clean Architectural Product Preview */}
            <div className="animate-fade-up lg:col-span-6" style={{ animationDelay: "90ms" }}>
              <div className="overflow-hidden rounded-xl border border-zinc-200 bg-canvas shadow-[0_8px_30px_rgba(9,9,11,0.06)]">
                <div className="flex items-center justify-between border-b border-zinc-200 bg-white px-4 py-2.5">
                  <div className="flex items-center gap-2">
                    <div className="flex gap-1.5">
                      <span className="h-2.5 w-2.5 rounded-full bg-zinc-200" />
                      <span className="h-2.5 w-2.5 rounded-full bg-zinc-200" />
                      <span className="h-2.5 w-2.5 rounded-full bg-zinc-200" />
                    </div>
                    <span className="ml-1 text-[11px] font-medium text-zinc-500">
                      Patient Portal Redesign
                    </span>
                  </div>
                  <span className="rounded border border-zinc-200 bg-zinc-50 px-1.5 py-0.5 text-[10px] font-medium text-zinc-600">
                    In Progress
                  </span>
                </div>

                <div className="grid grid-cols-12 gap-3 p-4">
                  {/* Flat section rail preview */}
                  <div className="col-span-4 space-y-1 rounded-lg border border-zinc-200 bg-white p-2 text-[11px]">
                    <p className="px-2 pb-1 text-[9px] font-semibold uppercase tracking-wider text-zinc-400">
                      Core Workflow
                    </p>
                    <div className="flex items-center justify-between rounded bg-zinc-100 px-2 py-1.5 font-medium text-navy-900">
                      <span>Requirement Review</span>
                      <span className="text-[10px] text-zinc-500">9</span>
                    </div>
                    <div className="flex items-center justify-between rounded px-2 py-1.5 text-zinc-600">
                      <span>Client Questions</span>
                      <span className="text-[10px] text-zinc-400">4</span>
                    </div>
                    <div className="flex items-center justify-between rounded px-2 py-1.5 text-zinc-600">
                      <span>Checklist</span>
                    </div>
                    <div className="flex items-center justify-between rounded px-2 py-1.5 text-zinc-600">
                      <span>Project Brief</span>
                    </div>
                  </div>

                  {/* Direct content preview */}
                  <div className="col-span-8 space-y-2.5">
                    <div className="rounded-lg border border-zinc-200 bg-white p-3">
                      <div className="flex items-center justify-between text-[10px]">
                        <span className="font-mono font-semibold text-navy-900">REQ-102</span>
                        <span className="rounded border border-rose-200 bg-rose-50 px-1.5 py-0.5 font-medium text-rose-700">
                          CONFLICT
                        </span>
                      </div>
                      <p className="mt-1.5 text-xs font-medium text-navy-900">
                        SMS 2FA gate before lab PDF downloads
                      </p>
                      <p className="mt-1 border-l-2 border-zinc-200 pl-2 text-[11px] italic text-zinc-500">
                        &ldquo;We must require two-factor SMS verification before revealing sensitive lab PDFs.&rdquo;
                      </p>
                    </div>

                    <div className="rounded-lg border border-zinc-200 bg-white p-3">
                      <div className="flex items-center justify-between text-[10px]">
                        <span className="font-medium text-zinc-500">Client Question</span>
                        <span className="text-brand-700">Open</span>
                      </div>
                      <p className="mt-1 text-xs font-medium text-navy-900">
                        Fallback behavior if the clinic calendar API times out?
                      </p>
                    </div>

                    <div className="flex items-center justify-between rounded-lg border border-zinc-200 bg-white px-3 py-2 text-[11px]">
                      <span className="font-medium text-zinc-700">Scope Checklist</span>
                      <span className="tabular-nums text-emerald-700">3 / 4 confirmed</span>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* Scroll Section 1: Visual Workflow Walkthrough */}
        <section id="workflow" className="reveal mx-auto max-w-6xl px-4 py-16 sm:px-6 sm:py-20 lg:px-8">
          <div className="max-w-xl">
            <p className="text-xs font-semibold uppercase tracking-wider text-brand-700">
              How BriefReady Works
            </p>
            <h2 className="mt-2 text-2xl font-semibold tracking-tight text-navy-900 sm:text-3xl">
              From client conversation to signed-off scope in five steps.
            </h2>
            <p className="mt-2.5 text-sm leading-relaxed text-zinc-600">
              Built around post-meeting reliability: record cleanly on your device, transcribe accurately via your backend Groq Whisper API, and approve every project update explicitly.
            </p>
          </div>

          <div className="mt-10 grid gap-3 md:grid-cols-5">
            {WORKFLOW_STEPS.map(({ step, title, desc, icon: Icon }) => (
              <div
                key={step}
                className="flex flex-col rounded-lg border border-zinc-200 bg-surface p-5 transition-all duration-200 hover:-translate-y-0.5 hover:border-zinc-300 hover:shadow-card-hover"
              >
                <div className="flex items-center justify-between">
                  <div className="flex h-8 w-8 items-center justify-center rounded-md border border-zinc-200 bg-zinc-50 text-navy-900">
                    <Icon className="h-4 w-4" />
                  </div>
                  <span className="font-mono text-[11px] font-medium text-zinc-400">
                    {step}
                  </span>
                </div>
                <h3 className="mt-4 text-[13px] font-semibold text-navy-900">
                  {title}
                </h3>
                <p className="mt-1.5 text-xs leading-relaxed text-zinc-500">
                  {desc}
                </p>
              </div>
            ))}
          </div>
        </section>

        {/* Core Freelancer Tools Callout */}
        <section id="tools" className="reveal border-y border-zinc-200 bg-surface-soft py-16">
          <div className="mx-auto max-w-6xl px-4 sm:px-6 lg:px-8">
            <div className="max-w-xl">
              <p className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
                Built for Freelancers
              </p>
              <h2 className="mt-2 text-2xl font-semibold tracking-tight text-navy-900">
                Every core scoping tool sits one click away.
              </h2>
            </div>

            <div className="mt-8 grid gap-4 md:grid-cols-3">
              <div className="rounded-lg border border-zinc-200 bg-canvas p-5">
                <CheckSquare className="h-5 w-5 text-brand-600" />
                <h3 className="mt-3 text-sm font-semibold text-navy-900">
                  Requirement Review
                </h3>
                <p className="mt-1.5 text-xs leading-relaxed text-zinc-600">
                  Spot stated, unclear, missing, and conflicting client statements immediately — each linked to its exact meeting quote.
                </p>
              </div>

              <div className="rounded-lg border border-zinc-200 bg-canvas p-5">
                <HelpCircle className="h-5 w-5 text-brand-600" />
                <h3 className="mt-3 text-sm font-semibold text-navy-900">
                  Questions for the Client
                </h3>
                <p className="mt-1.5 text-xs leading-relaxed text-zinc-600">
                  Keep a dedicated follow-up question list generated from scope gaps so nothing slips before your next client call.
                </p>
              </div>

              <div className="rounded-lg border border-zinc-200 bg-canvas p-5">
                <ListChecks className="h-5 w-5 text-brand-600" />
                <h3 className="mt-3 text-sm font-semibold text-navy-900">
                  Scope Checklist &amp; Brief
                </h3>
                <p className="mt-1.5 text-xs leading-relaxed text-zinc-600">
                  Track discovery milestones, verify readiness items, and generate a clean PDF project brief ready for sign-off.
                </p>
              </div>
            </div>
          </div>
        </section>

        {/* Scroll Section 2: Extension Setup Guide */}
        <section id="extension-setup" className="reveal mx-auto max-w-6xl px-4 py-16 sm:px-6 sm:py-20 lg:px-8">
          <div className="flex flex-col gap-6 rounded-xl border border-zinc-200 bg-white p-6 sm:p-8 lg:flex-row lg:items-start lg:justify-between">
            <div className="max-w-lg">
              <div className="inline-flex items-center gap-1.5 rounded-md border border-zinc-200 bg-zinc-50 px-2.5 py-1 text-[11px] font-medium text-zinc-600">
                <Chrome className="h-3.5 w-3.5 text-zinc-500" />
                Chrome / Edge / Brave · Manifest V3
              </div>
              <h2 className="mt-3 text-2xl font-semibold tracking-tight text-navy-900">
                Install the BriefReady Browser Extension
              </h2>
              <p className="mt-2 text-sm leading-relaxed text-zinc-600">
                The extension records Google Meet tab audio and your microphone on separate channels, keeps call playback audible, and uploads directly to your local BriefReady backend after the call.
              </p>

              <div className="mt-5 flex flex-wrap items-center gap-3">
                <a
                  href={meta.download_url}
                  download={meta.filename}
                  className="btn-primary px-4 py-2 text-xs sm:text-sm"
                >
                  <Download className="h-4 w-4" />
                  Download Extension ZIP (v{meta.version})
                </a>
                <Link
                  to="/help/extension"
                  className="btn-secondary px-3.5 py-2 text-xs sm:text-sm"
                >
                  Full Setup &amp; Troubleshooting
                </Link>
              </div>

              <div className="mt-4 flex flex-wrap items-center gap-3 text-[11px] text-zinc-500">
                <span>Size: {meta.size_kb} KB</span>
                <span>·</span>
                <span>Unpacked release (not yet on Chrome Web Store)</span>
                {meta.sha256 && (
                  <>
                    <span>·</span>
                    <button
                      type="button"
                      onClick={handleCopyChecksum}
                      className="inline-flex items-center gap-1 font-mono hover:text-navy-900"
                    >
                      {copiedHash ? (
                        <Check className="h-3 w-3 text-emerald-600" />
                      ) : (
                        <Copy className="h-3 w-3" />
                      )}
                      {meta.sha256.slice(0, 12)}…
                    </button>
                  </>
                )}
              </div>
            </div>

            <ol className="grid flex-1 gap-2.5 sm:grid-cols-2 lg:max-w-xl">
              {EXTENSION_STEPS.map((st) => (
                <li
                  key={st.num}
                  className="rounded-lg border border-zinc-200/90 bg-canvas p-3.5"
                >
                  <div className="flex items-center gap-2">
                    <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded border border-zinc-200 bg-white text-[11px] font-semibold text-navy-900">
                      {st.num}
                    </span>
                    <h3 className="text-xs font-semibold text-navy-900">
                      {st.title}
                    </h3>
                  </div>
                  <p className="mt-1.5 text-[11.5px] leading-relaxed text-zinc-500">
                    {st.desc}
                  </p>
                </li>
              ))}
            </ol>
          </div>
        </section>
      </main>

      {/* Footer */}
      <footer className="border-t border-zinc-200 bg-white py-8">
        <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-4 px-4 text-xs text-zinc-500 sm:flex-row sm:px-6 lg:px-8">
          <div className="flex items-center gap-2 font-medium text-navy-900">
            <div className="flex h-5 w-5 items-center justify-center rounded bg-navy-900 text-white">
              <FileText className="h-3 w-3" />
            </div>
            BriefReady
            <span className="font-normal text-zinc-400">· Local-first project workspace</span>
          </div>
          <div className="flex flex-wrap items-center gap-5">
            <Link to="/overview" className="hover:text-navy-900">
              Overview
            </Link>
            <Link to="/projects" className="hover:text-navy-900">
              Projects
            </Link>
            <Link to="/meetings" className="hover:text-navy-900">
              Meetings
            </Link>
            <Link to="/help/extension" className="hover:text-navy-900">
              Extension Guide
            </Link>
            <Link to="/privacy" className="hover:text-navy-900">
              Privacy
            </Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
