const TERMS_SECTIONS = [
  {
    title: "1. Workspace Use",
    body: "BriefReady is a local-first client conversation, meeting, and project workspace designed to organize transcripts, audio recordings, requirements, tasks, and briefs. You are responsible for all content uploaded or processed inside your workspace.",
  },
  {
    title: "2. Recording Consent",
    body: "When capturing Google Meet calls using the BriefReady Chrome extension or uploading audio recordings, you agree to inform participants and obtain any legally required consent before recording or transcribing conversations.",
  },
  {
    title: "3. Third-Party APIs",
    body: "Optional audio transcription and conversation analysis connect to configured server-side API providers (such as Groq Whisper and Google Gemini) using credentials you provide in your backend environment. Usage of those services is governed by their respective terms.",
  },
  {
    title: "4. Human Review",
    body: "AI-extracted requirements, tasks, decisions, and open questions are drafts meant to support your workflow. Review and approve generated outputs before sharing briefs or commitments with clients.",
  },
  {
    title: "5. Data Ownership & Local Control",
    body: "You retain full ownership of your projects, clients, recordings, transcripts, and exported briefs. You can export project records as JSON or delete data directly within your local BriefReady environment at any time.",
  },
  {
    title: "6. Changes to These Terms",
    body: "These terms may be updated as BriefReady evolves. Continued use of the workspace and browser extension indicates acceptance of the current version.",
  },
];

export default function TermsPage() {
  return (
    <div className="max-w-3xl">
      <div className="surface-card divide-y divide-zinc-200/70 p-6">
        <div className="pb-4">
          <h2 className="text-lg font-semibold text-navy-900">Terms of Service</h2>
          <p className="mt-1 text-xs text-zinc-500">
            Last updated: December 28, 2026 · BriefReady Web App &amp; Chrome Extension v1.0.0
          </p>
        </div>
        {TERMS_SECTIONS.map((section) => (
          <section key={section.title} className="py-4 last:pb-0">
            <h3 className="text-sm font-semibold text-navy-900">{section.title}</h3>
            <p className="mt-1.5 text-xs leading-relaxed text-zinc-600">{section.body}</p>
          </section>
        ))}
      </div>
    </div>
  );
}
