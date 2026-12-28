import { Link } from "react-router-dom";

const STEPS = [
  {
    num: "01",
    title: "Schedule & join Google Meet",
    description:
      "Link every client meeting directly to a project so transcripts, tasks, and decisions stay in context.",
  },
  {
    num: "02",
    title: "Capture separate audio channels",
    description:
      "Our Manifest V3 extension records remote Meet tab audio and your microphone separately while playback stays audible.",
  },
  {
    num: "03",
    title: "Transcribe via Groq Whisper API",
    description:
      "Audio uploads securely to your BriefReady backend and transcribes via Groq Whisper (whisper-large-v3) — automatic chunking for long calls, zero bots.",
  },
  {
    num: "04",
    title: "Review requirements & questions",
    description:
      "Optional Gemini analysis extracts requirements, open client questions, and tasks linked to verbatim quotes.",
  },
  {
    num: "05",
    title: "Approve & export project brief",
    description:
      "Every update requires your explicit approval. Keep your checklist complete and export a clean PDF brief.",
  },
];

export default function HowItWorksPage() {
  return (
    <div className="mx-auto w-full max-w-5xl space-y-8 py-2 sm:py-4">
      <header className="max-w-2xl space-y-2.5">
        <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-zinc-500">
          Workflow
        </p>
        <h2 className="text-2xl font-semibold tracking-tight text-navy-900 sm:text-4xl sm:leading-[1.12]">
          From client conversation to signed-off scope in five steps.
        </h2>
        <p className="pt-1 text-sm leading-relaxed text-zinc-600">
          Built around post-meeting reliability: record cleanly on your device, transcribe accurately via your backend Groq Whisper API, and approve every project update explicitly.
        </p>
      </header>

      <ol className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-6">
        {STEPS.map((step, index) => {
          // Balanced layout: 3 cards on top row, 2 wider cards on second row (lg+)
          const spanClass = index < 3 ? "lg:col-span-2" : "lg:col-span-3";
          return (
            <li
              key={step.num}
              className={`surface-card flex flex-col justify-between p-5 transition-all duration-200 hover:-translate-y-0.5 hover:border-zinc-300 hover:shadow-card-hover sm:p-6 ${spanClass}`}
            >
              <div>
                <span className="font-mono text-2xl font-semibold tracking-tight text-zinc-300 dark:text-zinc-600">
                  {step.num}
                </span>
                <h3 className="mt-4 text-[15px] font-semibold tracking-tight text-navy-900">
                  {step.title}
                </h3>
                <p className="mt-2 text-[13px] leading-relaxed text-zinc-600">
                  {step.description}
                </p>
              </div>
            </li>
          );
        })}
      </ol>

      <div className="flex justify-start pt-1">
        <Link to="/" className="btn-secondary px-4 py-2 text-xs sm:text-sm">
          Back to Home
        </Link>
      </div>
    </div>
  );
}
