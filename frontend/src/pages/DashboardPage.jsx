import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight,
  Calendar,
  CalendarClock,
  CheckCircle2,
  FolderKanban,
  Plus,
  Sparkles,
} from "lucide-react";
import { api } from "../api/client";
import AlertBanner from "../components/ui/AlertBanner";
import StatCard from "../components/ui/StatCard";
import StatusBadge from "../components/ui/StatusBadge";
import { PRIORITY_META } from "../constants/projectTypes";
import { formatDate, formatDateTime } from "../utils/format";

export default function DashboardPage() {
  const [overview, setOverview] = useState(null);
  const [projects, setProjects] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      setError("");
      try {
        const [ov, proj] = await Promise.all([
          api.getDashboardOverview(),
          api.listProjects(),
        ]);
        if (!active) return;
        setOverview(ov);
        setProjects(proj || []);
      } catch (err) {
        if (active) {
          setError(err.message || "Could not load workspace overview. Ensure the backend is running on port 8000.");
        }
      } finally {
        if (active) setLoading(false);
      }
    }
    load();
    return () => {
      active = false;
    };
  }, []);

  const m = overview?.metrics || {};
  const recentProjects = projects.slice(0, 6);
  const tasks = overview?.tasks_requiring_attention || [];
  const deadlines = overview?.upcoming_deadlines || [];
  const meetings = overview?.upcoming_meetings || [];
  const activity = overview?.recent_activity || [];

  return (
    <div className="space-y-6">
      {error && (
        <AlertBanner
          variant="error"
          title="Connection error"
          message={error}
          onDismiss={() => setError("")}
        />
      )}

      {/* Key Operational Metrics */}
      <section className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          label="Active Projects"
          value={m.active_projects ?? 0}
          hint={`${m.total_projects ?? 0} total in workspace`}
          loading={loading}
        />
        <StatCard
          label="Total Clients"
          value={m.total_clients ?? 0}
          hint="Profiles and contacts"
          loading={loading}
        />
        <StatCard
          label="Pending Tasks"
          value={m.pending_tasks ?? 0}
          hint={
            m.overdue_tasks > 0
              ? `${m.overdue_tasks} overdue`
              : "None overdue"
          }
          loading={loading}
        />
        <StatCard
          label="Upcoming Deadlines"
          value={m.upcoming_deadlines ?? 0}
          hint={
            m.pending_approvals > 0
              ? `${m.pending_approvals} meeting suggestions to review`
              : "Next 21 days"
          }
          loading={loading}
        />
      </section>

      {m.pending_approvals > 0 && (
        <Link
          to="/meetings"
          className="surface-card flex items-center justify-between gap-4 border-brand-200 bg-brand-50/40 px-4 py-3 text-sm transition-colors hover:bg-brand-50"
        >
          <div className="flex items-center gap-2.5 text-navy-900">
            <Sparkles className="h-4 w-4 text-brand-600" />
            <span>
              <strong>{m.pending_approvals}</strong> extracted meeting suggestion
              {m.pending_approvals === 1 ? "" : "s"} awaiting review before updating projects.
            </span>
          </div>
          <span className="inline-flex shrink-0 items-center gap-1 text-xs font-medium text-brand-700">
            Review in Meetings <ArrowRight className="h-3.5 w-3.5" />
          </span>
        </Link>
      )}

      {/* Main 2-column grid */}
      <div className="grid gap-6 lg:grid-cols-3">
        {/* Left: Active Projects & Tasks Requiring Attention */}
        <div className="space-y-6 lg:col-span-2">
          <section className="surface-card overflow-hidden">
            <div className="flex items-center justify-between border-b border-zinc-100 px-5 py-3.5">
              <h2 className="text-sm font-semibold text-navy-900">Active Projects</h2>
              <Link
                to="/projects"
                className="inline-flex items-center gap-1 text-xs font-medium text-zinc-500 hover:text-navy-900"
              >
                View all <ArrowRight className="h-3 w-3" />
              </Link>
            </div>
            {loading ? (
              <div className="space-y-2 p-5">
                {[1, 2, 3].map((i) => (
                  <div key={i} className="h-10 animate-pulse rounded bg-zinc-100" />
                ))}
              </div>
            ) : recentProjects.length === 0 ? (
              <div className="px-5 py-10 text-center text-xs text-zinc-500">
                <FolderKanban className="mx-auto mb-2 h-5 w-5 text-zinc-400" />
                No projects yet.{" "}
                <Link to="/projects/new" className="font-medium text-brand-700 hover:underline">
                  Create your first project
                </Link>
                .
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full min-w-[540px] text-left text-sm">
                  <thead>
                    <tr className="border-b border-zinc-100 text-[11px] font-medium uppercase tracking-wide text-zinc-400">
                      <th className="px-5 py-2.5">Project</th>
                      <th className="px-3 py-2.5">Client</th>
                      <th className="px-3 py-2.5">Status</th>
                      <th className="px-5 py-2.5 text-right">Target</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-zinc-100">
                    {recentProjects.map((p) => (
                      <tr key={p.id} className="transition-colors hover:bg-zinc-50/70">
                        <td className="px-5 py-3">
                          <Link
                            to={`/projects/${p.id}`}
                            className="text-[13px] font-medium text-navy-900 hover:text-brand-700"
                          >
                            {p.name}
                          </Link>
                        </td>
                        <td className="px-3 py-3 text-xs text-zinc-500">
                          {p.client_name || "—"}
                        </td>
                        <td className="px-3 py-3">
                          <StatusBadge status={p.status} />
                        </td>
                        <td className="px-5 py-3 text-right text-xs tabular-nums text-zinc-500">
                          {p.target_end_date ? formatDate(p.target_end_date) : "—"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          <section className="surface-card overflow-hidden">
            <div className="flex items-center justify-between border-b border-zinc-100 px-5 py-3.5">
              <h2 className="text-sm font-semibold text-navy-900">Tasks Requiring Attention</h2>
              <Link
                to="/tasks"
                className="inline-flex items-center gap-1 text-xs font-medium text-zinc-500 hover:text-navy-900"
              >
                Open board <ArrowRight className="h-3 w-3" />
              </Link>
            </div>
            {loading ? (
              <div className="space-y-2 p-5">
                {[1, 2, 3].map((i) => (
                  <div key={i} className="h-9 animate-pulse rounded bg-zinc-100" />
                ))}
              </div>
            ) : tasks.length === 0 ? (
              <div className="px-5 py-8 text-center text-xs text-zinc-500">
                <CheckCircle2 className="mx-auto mb-2 h-5 w-5 text-zinc-400" />
                All caught up — no pending tasks.
              </div>
            ) : (
              <ul className="divide-y divide-zinc-100">
                {tasks.map((t) => {
                  const pr = PRIORITY_META[t.priority] || PRIORITY_META.medium;
                  return (
                    <li
                      key={t.id}
                      className="flex items-center justify-between gap-3 px-5 py-2.5 text-[13px] transition-colors hover:bg-zinc-50/70"
                    >
                      <div className="min-w-0">
                        <Link
                          to={`/projects/${t.project_id}`}
                          className="truncate font-medium text-navy-900 hover:text-brand-700"
                        >
                          {t.title}
                        </Link>
                        <p className="truncate text-xs text-zinc-400">
                          {t.project_name} · {t.status.replace(/_/g, " ")}
                        </p>
                      </div>
                      <div className="flex shrink-0 items-center gap-2">
                        <span className={`rounded-md border px-1.5 py-0.5 text-[10px] font-medium ${pr.classes}`}>
                          {pr.label}
                        </span>
                        {t.due_date && (
                          <span
                            className={`text-xs tabular-nums ${
                              t.is_overdue ? "font-medium text-rose-600" : "text-zinc-500"
                            }`}
                          >
                            {formatDate(t.due_date)}
                          </span>
                        )}
                      </div>
                    </li>
                  );
                })}
              </ul>
            )}
          </section>
        </div>

        {/* Right: Upcoming Meetings, Deadlines & Recent Activity */}
        <div className="space-y-6">
          <section className="surface-card overflow-hidden">
            <div className="flex items-center justify-between border-b border-zinc-100 px-5 py-3.5">
              <h2 className="text-sm font-semibold text-navy-900">Upcoming Meetings</h2>
              <Link
                to="/meetings"
                className="inline-flex items-center gap-1 text-xs font-medium text-zinc-500 hover:text-navy-900"
              >
                All <ArrowRight className="h-3 w-3" />
              </Link>
            </div>
            {loading ? (
              <div className="p-5"><div className="h-16 animate-pulse rounded bg-zinc-100" /></div>
            ) : meetings.length === 0 ? (
              <div className="px-5 py-7 text-center text-xs text-zinc-500">
                <CalendarClock className="mx-auto mb-2 h-4 w-4 text-zinc-400" />
                No upcoming meetings scheduled.
              </div>
            ) : (
              <ul className="divide-y divide-zinc-100">
                {meetings.map((mt) => (
                  <li key={mt.id} className="px-5 py-3 text-xs transition-colors hover:bg-zinc-50/70">
                    <Link
                      to={`/meetings/${mt.id}`}
                      className="font-medium text-navy-900 hover:text-brand-700"
                    >
                      {mt.title}
                    </Link>
                    <p className="mt-0.5 text-zinc-500">
                      {mt.project_name}
                      {mt.client_name ? ` · ${mt.client_name}` : ""}
                    </p>
                    <p className="mt-1 tabular-nums text-zinc-400">
                      {formatDateTime(mt.start_time)}
                    </p>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section className="surface-card overflow-hidden">
            <div className="flex items-center justify-between border-b border-zinc-100 px-5 py-3.5">
              <h2 className="text-sm font-semibold text-navy-900">Upcoming Deadlines</h2>
            </div>
            {deadlines.length === 0 ? (
              <div className="px-5 py-7 text-center text-xs text-zinc-500">
                <Calendar className="mx-auto mb-2 h-4 w-4 text-zinc-400" />
                No milestone deadlines in the next 21 days.
              </div>
            ) : (
              <ul className="divide-y divide-zinc-100">
                {deadlines.map((d) => (
                  <li key={d.id} className="flex items-start justify-between gap-2 px-5 py-2.5 text-xs">
                    <div className="min-w-0">
                      <Link
                        to={`/projects/${d.project_id}`}
                        className="font-medium text-navy-900 hover:text-brand-700"
                      >
                        {d.title}
                      </Link>
                      <p className="truncate text-zinc-400">{d.project_name}</p>
                    </div>
                    <span className={`shrink-0 tabular-nums ${d.is_overdue ? "font-medium text-rose-600" : "text-zinc-500"}`}>
                      {formatDate(d.due_date)}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section className="surface-card overflow-hidden">
            <div className="flex items-center justify-between border-b border-zinc-100 px-5 py-3.5">
              <h2 className="text-sm font-semibold text-navy-900">Recent Activity</h2>
            </div>
            {activity.length === 0 ? (
              <div className="px-5 py-7 text-center text-xs text-zinc-500">
                Activity will appear here as you manage projects.
              </div>
            ) : (
              <ul className="divide-y divide-zinc-100">
                {activity.slice(0, 6).map((a) => (
                  <li key={a.id} className="px-5 py-2.5 text-xs">
                    <p className="leading-relaxed text-zinc-700">{a.summary}</p>
                    <p className="mt-0.5 text-[11px] text-zinc-400">
                      {formatDateTime(a.created_at)}
                    </p>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <div className="flex gap-2">
            <Link to="/projects/new" className="btn-secondary flex-1 text-xs">
              <Plus className="h-3.5 w-3.5" /> Project
            </Link>
            <Link to="/meetings" className="btn-secondary flex-1 text-xs">
              <CalendarClock className="h-3.5 w-3.5" /> Meetings
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
