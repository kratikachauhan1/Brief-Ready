import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Calendar,
  ExternalLink,
  FolderKanban,
  FolderPlus,
  RefreshCw,
  Search,
  Trash2,
} from "lucide-react";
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

export default function ProjectsPage() {
  const [projects, setProjects] = useState([]);
  const [clients, setClients] = useState([]);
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
      const [projData, clientData] = await Promise.all([
        api.listProjects({
          search: search.trim(),
          projectType: typeFilter,
          clientId: clientFilter,
          status: statusFilter,
          priority: priorityFilter,
        }),
        api.listClients(),
      ]);
      setProjects(projData);
      setClients(clientData);
    } catch (err) {
      setError(err.message || "Failed to load projects.");
    } finally {
      setLoading(false);
    }
  }, [search, typeFilter, clientFilter, statusFilter, priorityFilter]);

  useEffect(() => {
    const t = setTimeout(loadData, 150);
    return () => clearTimeout(t);
  }, [loadData]);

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

  return (
    <div className="space-y-5">
      <div className="surface-card space-y-3 p-4 sm:p-5">
        <div className="flex flex-col gap-3 md:flex-row md:items-center">
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-zinc-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search projects by name, category, or description..."
              className="form-input pl-10"
              aria-label="Search projects"
            />
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={loadData}
              disabled={loading}
              className="btn-secondary text-xs"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
              Refresh
            </button>
            <Link to="/projects/new" className="btn-primary shrink-0 text-xs">
              <FolderPlus className="h-3.5 w-3.5" />
              New Project
            </Link>
          </div>
        </div>

        <div className="flex flex-wrap gap-2">
          <select
            value={clientFilter}
            onChange={(e) => setClientFilter(e.target.value)}
            className="form-input w-auto py-1.5 text-xs"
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
            className="form-input w-auto py-1.5 text-xs"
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
            className="form-input w-auto py-1.5 text-xs"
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
            className="form-input w-auto py-1.5 text-xs"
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

      <div className="surface-card overflow-hidden">
        <div className="border-b border-zinc-200/70 px-5 py-3.5">
          <h2 className="text-sm font-semibold text-navy-900">
            All Projects ({loading ? "…" : projects.length})
          </h2>
        </div>

        <div className="p-4 sm:p-5">
          {loading ? (
            <div className="space-y-3">
              {[1, 2, 3].map((i) => (
                <div key={i} className="h-14 animate-pulse rounded-xl bg-zinc-100" />
              ))}
            </div>
          ) : projects.length === 0 ? (
            <EmptyState
              icon={FolderKanban}
              title="No matching projects"
              description="Create a new project or adjust your filters."
              action={
                <Link to="/projects/new" className="btn-primary text-xs">
                  <FolderPlus className="h-3.5 w-3.5" />
                  Create Project
                </Link>
              }
            />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[780px] text-left text-sm">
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
                  {projects.map((p) => {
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
                            <span className="inline-flex items-center gap-1 tabular-nums">
                              <Calendar className="h-3.5 w-3.5 text-zinc-400" />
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
                              className="inline-flex items-center gap-1 rounded-lg border border-zinc-200 bg-surface-raised px-2.5 py-1.5 text-xs font-medium text-navy-800 hover:border-zinc-300 hover:bg-zinc-100"
                            >
                              <ExternalLink className="h-3.5 w-3.5" />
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
          )}
        </div>
      </div>
    </div>
  );
}
