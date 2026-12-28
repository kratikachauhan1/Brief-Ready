const SECTIONS = [
  {
    title: "1. Audio Capture & Consent",
    body: "The BriefReady Chrome extension captures Google Meet tab audio (Channel 0) and your selected physical microphone (Channel 1) only after you check the participant consent box and explicitly click Start Recording. A persistent red REC badge stays visible on the toolbar icon while recording. BriefReady never records silently.",
  },
  {
    title: "2. Local Storage & Buffering",
    body: "During recording, audio chunks are buffered locally in Chrome IndexedDB so transient errors never lose recordings. Once your local BriefReady backend confirms upload receipt, the temporary IndexedDB buffer is cleared. Uploaded WAV files and SQLite records remain strictly on your computer.",
  },
  {
    title: "3. Backend Groq Whisper API Transcription",
    body: "After a meeting or audio call ends, recordings are uploaded securely to your configured BriefReady backend and transcribed via the Groq Whisper API (whisper-large-v3) using a server-side GROQ_API_KEY. No API keys are ever stored in the Chrome extension or frontend browser. No local transcription models are downloaded or executed.",
  },
  {
    title: "4. Optional External Gemini Analysis",
    body: "When a developer configures GEMINI_API_KEY in backend/.env, text transcripts (never raw audio) are sent directly from the local backend to the Google Gemini API solely to extract draft requirements, tasks, decisions, and open questions. Extracted items require human approval before updating project records. If Gemini is unavailable, transcripts remain safely stored locally.",
  },
  {
    title: "5. Google OAuth & Limited Use",
    body: "Optional Google Calendar & Meet OAuth tokens are stored exclusively on the local backend in SQLite and never sent to the Chrome extension. Use of data from Google APIs complies with Google's API Services User Data Policy, including Limited Use requirements.",
  },
  {
    title: "6. Deletion & Controls",
    body: "Disconnect the extension anytime from popup Settings or Meetings → Revoke. Disconnect Google OAuth from the Google Meet page. Deleting files in backend/recordings/ and backend/briefready.db permanently removes local recordings and records.",
  },
];

export default function PrivacyPolicyPage() {
  return (
    <div className="max-w-3xl">
      <div className="surface-card divide-y divide-zinc-100 p-6">
        <div className="pb-4">
          <h2 className="text-lg font-semibold text-navy-900">Privacy Policy</h2>
          <p className="mt-1 text-xs text-zinc-400">
            Last updated: December 28, 2026 · Applies to BriefReady Web App &amp; Chrome Extension v1.0.0
          </p>
        </div>
        {SECTIONS.map((s) => (
          <section key={s.title} className="py-4 last:pb-0">
            <h3 className="text-sm font-semibold text-navy-900">{s.title}</h3>
            <p className="mt-1.5 text-xs leading-relaxed text-zinc-600">{s.body}</p>
          </section>
        ))}
      </div>
    </div>
  );
}
