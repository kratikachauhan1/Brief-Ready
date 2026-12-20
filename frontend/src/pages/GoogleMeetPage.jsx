import { Link } from "react-router-dom";
import {
  ArrowRight,
  Calendar,
  Clock,
  Lock,
  MessageSquareText,
  ShieldCheck,
  Video,
} from "lucide-react";

const PLANNED_STEPS = [
  {
    icon: ShieldCheck,
    title: "Google OAuth 2.0 Connection",
    description:
      "Authorize read-only access to meeting metadata and Google Meet transcripts.",
  },
  {
    icon: Calendar,
    title: "Meeting & Transcript Discovery",
    description:
      "Select past client calls directly from your calendar and attach them to a BriefReady project.",
  },
  {
    icon: Lock,
    title: "Source-Linked Storage",
    description:
      "Imported transcripts will be stored in the existing sources table using source_type='google_meet'.",
  },
];

export default function GoogleMeetPage() {
  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div className="surface-card overflow-hidden">
        <div className="flex flex-col gap-5 border-b border-slate-100 bg-gradient-to-r from-navy-900 to-navy-800 p-6 text-white sm:flex-row sm:items-center sm:justify-between sm:p-8">
          <div className="flex items-start gap-4">
            <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-white/10 text-brand-200 ring-1 ring-white/15">
              <Video className="h-6 w-6" />
            </div>
            <div>
              <span className="inline-flex items-center gap-1.5 rounded-full bg-amber-400/20 px-2.5 py-0.5 text-xs font-semibold text-amber-200 ring-1 ring-amber-300/30">
                <Clock className="h-3 w-3" />
                Not Connected — Planned Integration
              </span>
              <h2 className="mt-2 text-xl font-bold tracking-tight">
                Google Meet Integration
              </h2>
              <p className="mt-1 max-w-xl text-sm text-slate-300">
                Google Meet API integration is intentionally not enabled in this
                foundation phase. No mock meetings or fake transcripts are
                displayed here.
              </p>
            </div>
          </div>
        </div>

        <div className="space-y-6 p-6 sm:p-8">
          <div>
            <h3 className="text-sm font-bold uppercase tracking-wider text-navy-500">
              Planned Integration Workflow
            </h3>
            <div className="mt-4 grid gap-4 md:grid-cols-3">
              {PLANNED_STEPS.map(({ icon: Icon, title, description }) => (
                <div
                  key={title}
                  className="rounded-2xl border border-slate-200/80 bg-slate-50/70 p-4"
                >
                  <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-white text-brand-600 shadow-sm ring-1 ring-slate-200">
                    <Icon className="h-[18px] w-[18px]" />
                  </div>
                  <h4 className="mt-3 text-sm font-bold text-navy-900">
                    {title}
                  </h4>
                  <p className="mt-1 text-xs leading-relaxed text-slate-500">
                    {description}
                  </p>
                </div>
              ))}
            </div>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-5">
            <h3 className="text-sm font-bold text-navy-900">
              Environment Variables Reserved in <code>.env.example</code>
            </h3>
            <p className="mt-1 text-xs text-slate-500">
              These placeholders are already prepared for when OAuth integration
              is implemented:
            </p>
            <div className="mt-3 flex flex-wrap gap-2">
              {[
                "GOOGLE_CLIENT_ID",
                "GOOGLE_CLIENT_SECRET",
                "GOOGLE_REDIRECT_URI",
              ].map((envKey) => (
                <code
                  key={envKey}
                  className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-medium text-navy-800"
                >
                  {envKey}
                </code>
              ))}
            </div>
          </div>

          <div className="flex flex-col items-start justify-between gap-4 rounded-2xl border border-brand-200/70 bg-brand-50/60 p-5 sm:flex-row sm:items-center">
            <div>
              <p className="text-sm font-bold text-navy-900">
                Need to save a meeting transcript right now?
              </p>
              <p className="mt-0.5 text-xs text-slate-600">
                Use Manual Conversation Input to paste your Google Meet notes
                and persist them directly to SQLite.
              </p>
            </div>
            <Link to="/conversations/new" className="btn-primary shrink-0">
              <MessageSquareText className="h-4 w-4" />
              Paste Transcript Manually
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
