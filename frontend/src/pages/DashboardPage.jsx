import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import AlertBanner from "../components/ui/AlertBanner";
import StatusBadge from "../components/ui/StatusBadge";
import { formatDate, formatDateTime } from "../utils/format";
import {
  buildUpcomingDeadlines,
  isActiveProject,
} from "../utils/projectMetrics";

export default function DashboardPage() {
  const [overview, setOverview] = useState(null);
  const [projects, setProjects] = useState([]);
  const [tasks, setTasks] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadDashboard = async () => {
    setLoading(true);
    setError("");
    try {
      const [ovRes, projRes, taskRes] = await Promise.allSettled([
        api.getDashboardOverview(),
        api.listProjects(),
        api.listTasks(),
      ]);

      const anySucceeded =
        ovRes.status === "fulfilled" ||
        projRes.status === "fulfilled" ||
        taskRes.status === "fulfilled";

      if (ovRes.status === "fulfilled") setOverview(ovRes.value);
      if (projRes.status === "fulfilled") {
        setProjects(Array.isArray(projRes.value) ? projRes.value : []);
      }
      if (taskRes.status === "fulfilled") {
        setTasks(Array.isArray(taskRes.value) ? taskRes.value : []);
      }

      if (!anySucceeded) {
        const reason =
          ovRes.reason?.message ||
          projRes.reason?.message ||
          taskRes.reason?.message ||
          "Could not reach the BriefReady backend.";
        setError(
          reason === "Failed to fetch"
            ? "Could not connect to the backend API. Make sure the backend server is running and try again."
            : reason
        );
      } else if (
        ovRes.status === "rejected" ||
        projRes.status === "rejected" ||
        taskRes.status === "rejected"
      ) {
        const failedMsg =
          ovRes.reason?.message ||
          projRes.reason?.message ||
          taskRes.reason?.message ||
          "Some dashboard data could not be loaded.";
        setError(failedMsg);
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDashboard();
  }, []);

  const activeProjects = useMemo(
    () => projects.filter(isActiveProject),
    [projects]
  );

  const upcomingMeetings = useMemo(
    () => overview?.upcoming_meetings || [],
    [overview]
  );

  const upcomingDeadlines = useMemo(
    () => buildUpcomingDeadlines(overview?.upcoming_deadlines || [], tasks, 30),
    [overview, tasks]
  );

  return (
    <div className="flex flex-1 flex-col gap-4">
      {error && (
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="min-w-0 flex-1">
            <AlertBanner
              variant="error"
              title="Connection error"
              message={error}
              onDismiss={() => setError("")}
            />
          </div>
          <button
            type="button"
            onClick={loadDashboard}
            disabled={loading}
            className="btn-secondary shrink-0 text-xs"
          >
            Retry
          </button>
        </div>
      )}

      {/* Asymmetric 50% / 25% / 25% layout on desktop, stacked on mobile/tablet */}
      <div className="grid grid-cols-1 gap-4 lg:h-[calc(100vh-116px)] lg:min-h-[520px] lg:grid-cols-2 lg:grid-rows-2 lg:gap-5">
        {/* Left 50% — Active Projects */}
        <section className="surface-card flex min-h-[260px] flex-col overflow-hidden lg:row-span-2 lg:min-h-0">
          <div className="flex shrink-0 items-center justify-between gap-3 border-b border-zinc-200/70 px-5 py-4">
            <h2 className="text-[13px] font-semibold uppercase tracking-[0.06em] text-navy-900">
              Active Projects
            </h2>
            <Link
              to="/projects?filter=active"
              className="text-xs font-medium text-zinc-500 transition-colors hover:text-navy-900"
            >
              View all
            </Link>
          </div>

          <div className="flex-1 overflow-y-auto px-2 py-2">
            {loading ? (
              <div className="space-y-2 p-3">
                {[1, 2, 3].map((i) => (
                  <div key={i} className="h-16 animate-pulse rounded-xl bg-zinc-100" />
                ))}
              </div>
            ) : activeProjects.length === 0 ? (
              <div className="flex h-full min-h-[180px] flex-col items-center justify-center px-6 py-10 text-center">
                <p className="text-sm font-medium text-navy-900">No active projects</p>
                <p className="mt-1 text-xs text-zinc-500">
                  Projects currently in progress or review will appear here.
                </p>
              </div>
            ) : (
              <ul className="space-y-1">
                {activeProjects.map((project) => {
                  const pct =
                    project.task_count > 0
                      ? Math.round(
                          (project.completed_task_count / project.task_count) * 100
                        )
                      : 0;
                  return (
                    <li key={project.id}>
                      <Link
                        to={`/projects/${project.id}`}
                        className="block rounded-xl px-3.5 py-3.5 transition-colors hover:bg-surface-soft/80 focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-400/50"
                      >
                        <div className="flex flex-wrap items-start justify-between gap-2">
                          <div className="min-w-0 flex-1">
                            <p className="truncate text-[14px] font-semibold text-navy-900">
                              {project.name}
                            </p>
                            <p className="mt-0.5 truncate text-xs text-zinc-500">
                              {project.client_name || "No client assigned"}
                            </p>
                          </div>
                          <StatusBadge status={project.status} />
                        </div>

                        <div className="mt-3 flex flex-wrap items-center justify-between gap-3 text-xs">
                          <div className="flex items-center gap-2.5">
                            <div className="h-1.5 w-24 overflow-hidden rounded-full bg-zinc-200">
                              <div
                                className="h-full rounded-full bg-brand-600 transition-all"
                                style={{ width: `${pct}%` }}
                              />
                            </div>
                            <span className="tabular-nums text-zinc-500">
                              {project.completed_task_count}/{project.task_count} tasks
                            </span>
                          </div>
                          {project.target_end_date && (
                            <span className="tabular-nums text-zinc-500">
                              Due {formatDate(project.target_end_date)}
                            </span>
                          )}
                        </div>
                      </Link>
                    </li>
                  );
                })}
              </ul>
            )}
          </div>
        </section>

        {/* Upper-right 25% — Upcoming Meetings */}
        <section className="surface-card flex min-h-[220px] flex-col overflow-hidden lg:min-h-0">
          <div className="flex shrink-0 items-center justify-between gap-3 border-b border-zinc-200/70 px-5 py-4">
            <h2 className="text-[13px] font-semibold uppercase tracking-[0.06em] text-navy-900">
              Upcoming Meetings
            </h2>
            <Link
              to="/meetings"
              className="text-xs font-medium text-zinc-500 transition-colors hover:text-navy-900"
            >
              Open Meet
            </Link>
          </div>

          <div className="flex-1 overflow-y-auto px-2 py-2">
            {loading ? (
              <div className="space-y-2 p-3">
                {[1, 2].map((i) => (
                  <div key={i} className="h-14 animate-pulse rounded-xl bg-zinc-100" />
                ))}
              </div>
            ) : upcomingMeetings.length === 0 ? (
              <div className="flex h-full min-h-[130px] flex-col items-center justify-center px-6 py-8 text-center">
                <p className="text-sm font-medium text-navy-900">No upcoming meetings</p>
                <p className="mt-1 text-xs text-zinc-500">
                  Scheduled client calls will appear here.
                </p>
              </div>
            ) : (
              <ul className="space-y-1">
                {upcomingMeetings.map((meeting) => (
                  <li key={meeting.id}>
                    <Link
                      to={`/meetings/${meeting.id}`}
                      className="block rounded-xl px-3.5 py-3 transition-colors hover:bg-surface-soft/80 focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-400/50"
                    >
                      <div className="flex items-start justify-between gap-3">
                        <p className="min-w-0 truncate text-[13.5px] font-semibold text-navy-900">
                          {meeting.title}
                        </p>
                        <span className="shrink-0 text-[11px] tabular-nums text-zinc-500">
                          {formatDateTime(meeting.start_time)}
                        </span>
                      </div>
                      <p className="mt-0.5 truncate text-xs text-zinc-500">
                        {meeting.project_name || "No project"}
                        {meeting.client_name ? ` · ${meeting.client_name}` : ""}
                      </p>
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </section>

        {/* Lower-right 25% — Upcoming Deadlines */}
        <section className="surface-card flex min-h-[220px] flex-col overflow-hidden lg:min-h-0">
          <div className="flex shrink-0 items-center justify-between gap-3 border-b border-zinc-200/70 px-5 py-4">
            <h2 className="text-[13px] font-semibold uppercase tracking-[0.06em] text-navy-900">
              Upcoming Deadlines
            </h2>
            <Link
              to="/projects?filter=deadlines"
              className="text-xs font-medium text-zinc-500 transition-colors hover:text-navy-900"
            >
              View all
            </Link>
          </div>

          <div className="flex-1 overflow-y-auto px-2 py-2">
            {loading ? (
              <div className="space-y-2 p-3">
                {[1, 2].map((i) => (
                  <div key={i} className="h-14 animate-pulse rounded-xl bg-zinc-100" />
                ))}
              </div>
            ) : upcomingDeadlines.length === 0 ? (
              <div className="flex h-full min-h-[130px] flex-col items-center justify-center px-6 py-8 text-center">
                <p className="text-sm font-medium text-navy-900">No upcoming deadlines</p>
                <p className="mt-1 text-xs text-zinc-500">
                  Upcoming tasks and milestones will appear here.
                </p>
              </div>
            ) : (
              <ul className="space-y-1">
                {upcomingDeadlines.map((deadline) => (
                  <li key={deadline.key}>
                    <Link
                      to={`/projects/${deadline.project_id}?section=${
                        deadline.kind === "milestone" ? "milestones" : "tasks"
                      }`}
                      className="block rounded-xl px-3.5 py-3 transition-colors hover:bg-surface-soft/80 focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-400/50"
                    >
                      <div className="flex items-start justify-between gap-3">
                        <p className="min-w-0 truncate text-[13.5px] font-semibold text-navy-900">
                          {deadline.title}
                        </p>
                        <span className="shrink-0 text-xs font-medium tabular-nums text-navy-900">
                          {formatDate(deadline.due_date)}
                        </span>
                      </div>
                      <div className="mt-0.5 flex flex-wrap items-center justify-between gap-2 text-xs text-zinc-500">
                        <span className="truncate">{deadline.project_name}</span>
                        <span className="capitalize">
                          {deadline.status
                            ? deadline.status.replace(/_/g, " ")
                            : deadline.kind}
                        </span>
                      </div>
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </section>
      </div>
    </div>
  );
}
