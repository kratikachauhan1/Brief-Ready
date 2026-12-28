import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { Search, Trash2, X } from "lucide-react";
import { api } from "../api/client";
import AlertBanner from "../components/ui/AlertBanner";
import EmptyState from "../components/ui/EmptyState";
import StatusBadge from "../components/ui/StatusBadge";
import {
  PRIORITIES,
  PRIORITY_META,
  PROJECT_STATUSES,
  PROJECT_STATUS_META,
  PROJECT_TYPES,
} from "../constants/projectTypes";
import { notifyProjectsUpdated } from "../utils/events";
import { formatDate } from "../utils/format";
import {
  buildUpcomingDeadlines,
  isActiveProject,
  isPendingProject,
} from "../utils/projectMetrics";

const DASHBOARD_FILTER_LABELS = {
  active: "Active Projects",
  pending: "Pending Projects",
  completed_tasks: "Completed Tasks",
  deadlines: "Upcoming Deadlines",
};

export default function ProjectsPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const dashboardFilter = searchParams.get("filter") || "";

  const [projects, setProjects] = useState([]);
  const [clients, setClients] = useState([]);
  const [tasks, setTasks] = useState([]);
  const [overview, setOverview] = useState(null);

  const [search, setSearch] = useState("");
  const [typeFilter, setTypeFilter] = useState("all");
  const [clientFilter, setClientFilter] = useState("all");
  const [statusFilter, setStatusFilter] = useState("all");
  const [priorityFilter, setPriorityFilter] = useState("all");
  const [loading, setLoading] = useState(true);
  const [deletingId, setDeletingId] = useState(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const loadData = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [projData, clientData, taskData, ovData] = await Promise.all([
        api.listProjects({
          search: search.trim(),
          projectType: typeFilter,
          clientId: clientFilter,
          status: statusFilter,
          priority: priorityFilter,
        }),
        api.listClients(),
        dashboardFilter === "completed_tasks" || dashboardFilter === "deadlines"
          ? api.listTasks()
          : Promise.resolve([]),
        dashboardFilter === "deadlines"
          ? api.getDashboardOverview().catch(() => null)
          : Promise.resolve(null),
      ]);
      setProjects(Array.isArray(projData) ? projData : []);
      setClients(Array.isArray(clientData) ? clientData : []);
      setTasks(Array.isArray(taskData) ? taskData : []);
      setOverview(ovData);
    } catch (err) {
      setError(err.message || "Failed to load projects.");
    } finally {
      setLoading(false);
    }
  }, [search, typeFilter, clientFilter, statusFilter, priorityFilter, dashboardFilter]);

  useEffect(() => {
    const t = setTimeout(loadData, 150);
    return () => clearTimeout(t);
  }, [loadData]);

  const completedTasks = useMemo(() => {
    return tasks.filter((t) => t.status === "completed");
  }, [tasks]);

  const upcomingDeadlines = useMemo(() => {
    return buildUpcomingDeadlines(overview?.upcoming_deadlines || [], tasks, 21);
  }, [overview, tasks]);

  const visibleProjects = useMemo(() => {
    if (dashboardFilter === "active") return projects.filter(isActiveProject);
    if (dashboardFilter === "pending") return projects.filter(isPendingProject);
    if (dashboardFilter === "completed_tasks") {
      return projects.filter((p) => (p.completed_task_count || 0) > 0);
    }
    if (dashboardFilter === "deadlines") {
      const ids = new Set(upcomingDeadlines.map((d) => d.project_id));
      return projects.filter((p) => ids.has(p.id));
    }
    return projects;
  }, [projects, dashboardFilter, upcomingDeadlines]);

  function clearDashboardFilter() {
    const next = new URLSearchParams(searchParams);
    next.delete("filter");
    setSearchParams(next, { replace: true });
  }

  async function handleDelete(project) {
    if (
      !window.confirm(
        `Delete "${project.name}" and all related tasks, sources, and requirements?`
      )
    ) {
      return;
    }
    setDeletingId(project.id);
    setError("");
    setNotice("");
    try {
      await api.deleteProject(project.id);
      notifyProjectsUpdated();
      setNotice(`Deleted "${project.name}".`);
      await loadData();
    } catch (err) {
      setError(err.message || "Failed to delete project.");
    } finally {
      setDeletingId(null);
    }
  }

  const activeFilterLabel = DASHBOARD_FILTER_LABELS[dashboardFilter] || "";

  return (
    <div className="space-y-5">
      {/* Active dashboard filter pill */}
      {activeFilterLabel && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-brand-200 bg-brand-50/60 px-4 py-2.5 text-xs">
          <span className="font-medium text-navy-900">
            Showing: <strong className="font-semibold">{activeFilterLabel}</strong>
          </span>
          <button
            type="button"
            onClick={clearDashboardFilter}
            className="inline-flex items-center gap-1 rounded-md px-2 py-1 font-medium text-brand-700 hover:bg-brand-100/70"
          >
            <X className="h-3.5 w-3.5" />
            Show all
          </button>
        </div>
      )}

      {/* Search & Filters */}
      <div className="surface-card space-y-3 p-4 sm:p-5">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-zinc-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search projects..."
              className="form-input pl-10"
              aria-label="Search projects"
            />
          </div>
          <div className="flex shrink-0 items-center gap-2">
            <button
              type="button"
              onClick={loadData}
              disabled={loading}
              className="btn-secondary flex-1 text-xs sm:flex-none"
            >
              {loading ? "Refreshing…" : "Refresh"}
            </button>
            <Link to="/projects/new" className="btn-primary flex-1 shrink-0 text-xs sm:flex-none">
              New Project
            </Link>
          </div>
        </div>

        <div className="grid grid-cols-2 gap-2 sm:flex sm:flex-wrap">
          <select
            value={clientFilter}
            onChange={(e) => setClientFilter(e.target.value)}
            className="form-input w-full py-1.5 text-xs sm:w-auto"
            aria-label="Filter by client"
          >
            <option value="all">All clients</option>
            {clients.map((c) => (
              <option key={c.id} value={String(c.id)}>
                {c.name}
              </option>
            ))}
          </select>

          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="form-input w-full py-1.5 text-xs sm:w-auto"
            aria-label="Filter by status"
          >
            <option value="all">All statuses</option>
            {PROJECT_STATUSES.map((s) => (
              <option key={s} value={s}>
                {PROJECT_STATUS_META[s].label}
              </option>
            ))}
          </select>

          <select
            value={priorityFilter}
            onChange={(e) => setPriorityFilter(e.target.value)}
            className="form-input w-full py-1.5 text-xs sm:w-auto"
            aria-label="Filter by priority"
          >
            <option value="all">All priorities</option>
            {PRIORITIES.map((p) => (
              <option key={p} value={p}>
                {PRIORITY_META[p].label}
              </option>
            ))}
          </select>

          <select
            value={typeFilter}
            onChange={(e) => setTypeFilter(e.target.value)}
            className="form-input w-full py-1.5 text-xs sm:w-auto"
            aria-label="Filter by category"
          >
            <option value="all">All categories</option>
            {PROJECT_TYPES.map((t) => (
              <option key={t} value={t}>
                {t}
              </option>
            ))}
          </select>
        </div>
      </div>

      {error && (
        <AlertBanner variant="error" message={error} onDismiss={() => setError("")} />
      )}
      {notice && (
        <AlertBanner variant="success" message={notice} onDismiss={() => setNotice("")} />
      )}

      {/* Contextual Completed Tasks Panel */}
      {dashboardFilter === "completed_tasks" && (
        <section className="surface-card overflow-hidden">
          <div className="border-b border-zinc-200/70 px-4 py-3.5 sm:px-5">
            <h2 className="text-sm font-semibold text-navy-900">
              Completed Tasks ({loading ? "…" : completedTasks.length})
            </h2>
          </div>
          {loading ? (
            <div className="space-y-2 p-4 sm:p-5">
              {[1, 2].map((i) => (
                <div key={i} className="h-12 animate-pulse rounded-lg bg-zinc-100" />
              ))}
            </div>
          ) : completedTasks.length === 0 ? (
            <div className="px-5 py-8 text-center text-xs text-zinc-500">
              No completed tasks yet.
            </div>
          ) : (
            <ul className="divide-y divide-zinc-200/60">
              {completedTasks.map((t) => {
                const pr = PRIORITY_META[t.priority] || PRIORITY_META.medium;
                return (
                  <li
                    key={t.id}
                    className="flex flex-col justify-between gap-2 px-4 py-3 sm:flex-row sm:items-center sm:px-5"
                  >
                    <div className="min-w-0">
                      <Link
                        to={`/projects/${t.project_id}?section=tasks`}
                        className="block truncate text-[13px] font-medium text-navy-900 hover:text-brand-700"
                      >
                        {t.title}
                      </Link>
                      <p className="truncate text-[11px] text-zinc-500">
                        {t.project_name || `Project #${t.project_id}`}
                      </p>
                    </div>
                    <div className="flex shrink-0 items-center gap-2 text-xs">
                      <span className={`rounded-md border px-2 py-0.5 text-[10px] font-medium ${pr.classes}`}>
                        {pr.label}
                      </span>
                      {t.due_date && (
                        <span className="tabular-nums text-zinc-500">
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
      )}

      {/* Contextual Upcoming Deadlines Panel */}
      {dashboardFilter === "deadlines" && (
        <section className="surface-card overflow-hidden">
          <div className="border-b border-zinc-200/70 px-4 py-3.5 sm:px-5">
            <h2 className="text-sm font-semibold text-navy-900">
              Upcoming Deadlines ({loading ? "…" : upcomingDeadlines.length})
            </h2>
          </div>
          {loading ? (
            <div className="space-y-2 p-4 sm:p-5">
              {[1, 2].map((i) => (
                <div key={i} className="h-12 animate-pulse rounded-lg bg-zinc-100" />
              ))}
            </div>
          ) : upcomingDeadlines.length === 0 ? (
            <div className="px-5 py-8 text-center text-xs text-zinc-500">
              No upcoming milestone or task deadlines in the next 21 days.
            </div>
          ) : (
            <ul className="divide-y divide-zinc-200/60">
              {upcomingDeadlines.map((d) => (
                <li
                  key={d.key}
                  className="flex flex-col justify-between gap-2 px-4 py-3 sm:flex-row sm:items-center sm:px-5"
                >
                  <div className="min-w-0">
                    <Link
                      to={`/projects/${d.project_id}?section=${
                        d.kind === "milestone" ? "milestones" : "tasks"
                      }`}
                      className="block truncate text-[13px] font-medium text-navy-900 hover:text-brand-700"
                    >
                      {d.title}
                    </Link>
                    <p className="truncate text-[11px] text-zinc-500">
                      {d.project_name} · {d.kind === "milestone" ? "Milestone" : "Task"}
                    </p>
                  </div>
                  <div className="flex shrink-0 items-center gap-2 text-xs">
                    <span className="rounded-md border border-zinc-200 bg-surface-soft px-2 py-0.5 text-[10px] font-medium capitalize text-zinc-600">
                      {d.kind}
                    </span>
                    <span className="tabular-nums text-navy-900">
                      {formatDate(d.due_date)}
                    </span>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>
      )}

      {/* Projects List: Card view on mobile, Table view on md+ */}
      <div className="surface-card overflow-hidden">
        <div className="border-b border-zinc-200/70 px-4 py-3.5 sm:px-5">
          <h2 className="text-sm font-semibold text-navy-900">
            {activeFilterLabel ? `Projects (${loading ? "…" : visibleProjects.length})` : `All Projects (${loading ? "…" : visibleProjects.length})`}
          </h2>
        </div>

        <div className="p-4 sm:p-5">
          {loading ? (
            <div className="space-y-3">
              {[1, 2, 3].map((i) => (
                <div key={i} className="h-14 animate-pulse rounded-xl bg-zinc-100" />
              ))}
            </div>
          ) : visibleProjects.length === 0 ? (
            <EmptyState
              title={activeFilterLabel ? `No matching ${activeFilterLabel.toLowerCase()}` : "No matching projects"}
              description={
                activeFilterLabel
                  ? "Try clearing the filter or create a new project."
                  : "Create a new project or adjust your filters."
              }
              action={
                activeFilterLabel ? (
                  <button type="button" onClick={clearDashboardFilter} className="btn-secondary text-xs">
                    Show all projects
                  </button>
                ) : (
                  <Link to="/projects/new" className="btn-primary text-xs">
                    Create Project
                  </Link>
                )
              }
            />
          ) : (
            <>
              {/* Mobile & small tablet card layout */}
              <div className="space-y-3 md:hidden">
                {visibleProjects.map((p) => {
                  const prMeta = PRIORITY_META[p.priority] || PRIORITY_META.medium;
                  const pct =
                    p.task_count > 0
                      ? Math.round((p.completed_task_count / p.task_count) * 100)
                      : 0;
                  return (
                    <div
                      key={p.id}
                      className="rounded-xl border border-zinc-200 bg-surface-raised p-4"
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div className="min-w-0">
                          <Link
                            to={`/projects/${p.id}`}
                            className="block truncate text-sm font-semibold text-navy-900 hover:text-brand-700"
                          >
                            {p.name}
                          </Link>
                          <p className="mt-0.5 truncate text-xs text-zinc-500">
                            {p.client_name || "Unassigned"} · {p.project_type}
                          </p>
                        </div>
                        <StatusBadge status={p.status} />
                      </div>

                      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs">
                        <div className="flex items-center gap-2">
                          <div className="h-1.5 w-16 overflow-hidden rounded-full bg-zinc-200">
                            <div
                              className="h-full rounded-full bg-brand-600"
                              style={{ width: `${pct}%` }}
                            />
                          </div>
                          <span className="tabular-nums text-zinc-600">
                            {p.completed_task_count}/{p.task_count}
                          </span>
                          <span className={`rounded-md border px-1.5 py-0.5 text-[10px] font-medium ${prMeta.classes}`}>
                            {prMeta.label}
                          </span>
                        </div>
                        {p.target_end_date && (
                          <span className="tabular-nums text-zinc-500">
                            {formatDate(p.target_end_date)}
                          </span>
                        )}
                      </div>

                      <div className="mt-3 flex items-center justify-end gap-2 border-t border-zinc-200/60 pt-3">
                        <Link
                          to={`/projects/${p.id}`}
                          className="btn-secondary flex-1 py-1.5 text-xs"
                        >
                          Open
                        </Link>
                        <button
                          type="button"
                          onClick={() => handleDelete(p)}
                          disabled={deletingId === p.id}
                          className="rounded-lg border border-zinc-200 bg-surface p-2 text-zinc-500 hover:border-rose-200 hover:bg-rose-50 hover:text-rose-600"
                          aria-label={`Delete ${p.name}`}
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </div>
                  );
                })}
              </div>

              {/* Desktop table layout */}
              <div className="hidden overflow-x-auto md:block">
                <table className="w-full min-w-[680px] text-left text-sm">
                  <thead>
                    <tr className="border-b border-zinc-200/60 text-[11px] font-medium uppercase tracking-wide text-zinc-400">
                      <th className="pb-3 pr-4">Project</th>
                      <th className="pb-3 pr-4">Client</th>
                      <th className="pb-3 pr-4">Status</th>
                      <th className="pb-3 pr-4">Priority</th>
                      <th className="pb-3 pr-4">Progress</th>
                      <th className="pb-3 pr-4">Deadline</th>
                      <th className="pb-3 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-zinc-200/60">
                    {visibleProjects.map((p) => {
                      const prMeta = PRIORITY_META[p.priority] || PRIORITY_META.medium;
                      const pct =
                        p.task_count > 0
                          ? Math.round((p.completed_task_count / p.task_count) * 100)
                          : 0;
                      const pendingTasks = Math.max(
                        (p.task_count || 0) - (p.completed_task_count || 0),
                        0
                      );

                      return (
                        <tr key={p.id} className="transition-colors hover:bg-surface-soft/60">
                          <td className="py-3.5 pr-4">
                            <Link
                              to={`/projects/${p.id}`}
                              className="text-[13.5px] font-semibold text-navy-900 hover:text-brand-700"
                            >
                              {p.name}
                            </Link>
                            <p className="mt-0.5 text-[11px] text-zinc-500">
                              {p.project_type} · {p.requirement_count} reqs · {pendingTasks} pending
                            </p>
                          </td>
                          <td className="py-3.5 pr-4 text-xs">
                            {p.client_id ? (
                              <Link
                                to={`/clients/${p.client_id}`}
                                className="font-medium text-brand-700 hover:underline"
                              >
                                {p.client_name}
                              </Link>
                            ) : (
                              <span className="text-zinc-400">Unassigned</span>
                            )}
                          </td>
                          <td className="py-3.5 pr-4">
                            <StatusBadge status={p.status} />
                          </td>
                          <td className="py-3.5 pr-4">
                            <span
                              className={`rounded-md border px-2 py-0.5 text-[11px] font-medium ${prMeta.classes}`}
                            >
                              {prMeta.label}
                            </span>
                          </td>
                          <td className="py-3.5 pr-4">
                            <div className="flex items-center gap-2">
                              <div className="h-1.5 w-16 overflow-hidden rounded-full bg-zinc-200">
                                <div
                                  className="h-full rounded-full bg-brand-600 transition-all"
                                  style={{ width: `${pct}%` }}
                                />
                              </div>
                              <span className="text-xs font-medium tabular-nums text-navy-800">
                                {p.completed_task_count}/{p.task_count}
                              </span>
                              {p.overdue_task_count > 0 && (
                                <span className="rounded bg-rose-50 px-1.5 py-0.5 text-[10px] font-semibold text-rose-700">
                                  {p.overdue_task_count} overdue
                                </span>
                              )}
                            </div>
                          </td>
                          <td className="py-3.5 pr-4 text-xs text-zinc-600">
                            {p.target_end_date ? (
                              <span className="tabular-nums">
                                {formatDate(p.target_end_date)}
                              </span>
                            ) : (
                              <span className="text-zinc-400">—</span>
                            )}
                          </td>
                          <td className="py-3.5 text-right">
                            <div className="inline-flex items-center gap-1.5">
                              <Link
                                to={`/projects/${p.id}`}
                                className="inline-flex items-center rounded-lg border border-zinc-200 bg-surface-raised px-2.5 py-1.5 text-xs font-medium text-navy-800 hover:border-zinc-300 hover:bg-zinc-100"
                              >
                                Open
                              </Link>
                              <button
                                type="button"
                                onClick={() => handleDelete(p)}
                                disabled={deletingId === p.id}
                                className="rounded-lg border border-zinc-200 bg-surface-raised p-1.5 text-zinc-500 hover:border-rose-200 hover:bg-rose-50 hover:text-rose-600"
                                aria-label={`Delete ${p.name}`}
                              >
                                <Trash2 className="h-3.5 w-3.5" />
                              </button>
                            </div>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
