import { Activity } from "lucide-react";
import EmptyState from "../ui/EmptyState";
import { formatDateTime } from "../../utils/format";

export default function ActivityTimeline({ events }) {
  if (!events || events.length === 0) {
    return (
      <EmptyState
        icon={Activity}
        title="No activity recorded yet"
        description="Updates to projects, requirements, tasks, milestones, feedback, commitments, and links will appear here chronologically."
      />
    );
  }

  return (
    <div className="space-y-3">
      {events.map((ev) => (
        <div
          key={ev.id}
          className="flex items-start gap-3 rounded-2xl border border-slate-200/80 bg-white p-4 shadow-card"
        >
          <span className="mt-1 h-2.5 w-2.5 shrink-0 rounded-full bg-brand-600" />
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="text-sm font-semibold text-navy-900">{ev.summary}</p>
              <span className="rounded-md bg-slate-100 px-2 py-0.5 text-[10px] font-bold uppercase text-slate-600">
                {ev.entity_type}
              </span>
            </div>
            <p className="mt-1 text-xs text-slate-500">
              {ev.actor_name} · {formatDateTime(ev.created_at)}
            </p>
          </div>
        </div>
      ))}
    </div>
  );
}
