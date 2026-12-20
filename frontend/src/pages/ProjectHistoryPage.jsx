import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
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
import { PROJECT_TYPES } from "../constants/projectTypes";
import { formatDateTime } from "../utils/format";

export default function ProjectHistoryPage() {
  const [projects, setProjects] = useState([]);
  const [search, setSearch] = useState("");
  const [typeFilter, setTypeFilter] = useState("all");
  const [loading, setLoading] = useState(true);
  const [deletingId, setDeletingId] = useState(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const loadProjects = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await api.listProjects({
        search: search.trim(),
        projectType: typeFilter,
      });
      setProjects(data);
    } catch (err) {
      setError(err.message || "Failed to load project history.");
    } finally {
      setLoading(false);
    }
  }, [search, typeFilter]);

  useEffect(() => {
    const timer = setTimeout(() => {
      loadProjects();
    }, 150);
    return () => clearTimeout(timer);
  }, [loadProjects]);

  async function handleDelete(project) {
    const confirmed = window.confirm(
      `Delete "${project.name}" and all associated conversations? This cannot be undone.`
    );
    if (!confirmed) return;

    setDeletingId(project.id);
    setError("");
    setNotice("");
    try {
      await api.deleteProject(project.id);
      setNotice(`Deleted "${project.name}".`);
      await loadProjects();
    } catch (err) {
      setError(err.message || "Failed to delete project.");
    } finally {
      setDeletingId(null);
    }
  }

  return (
    <div className="space-y-6">
      <div className="surface-card p-5">
        <div className="flex flex-col gap-3 md:flex-row md:items-center">
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search projects by name, type, or description..."
              className="form-input pl-10"
              aria-label="Search projects"
            />
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <select
              value={typeFilter}
              onChange={(e) => setTypeFilter(e.target.value)}
              className="form-input w-auto min-w-[180px]"
              aria-label="Filter by project type"
            >
              <option value="all">All project types</option>
              {PROJECT_TYPES.map((type) => (
                <option key={type} value={type}>
                  {type}
                </option>
              ))}
            </select>

            <button
              type="button"
              onClick={loadProjects}
              disabled={loading}
              className="btn-secondary"
            >
              <RefreshCw
                className={`h-4 w-4 ${loading ? "animate-spin" : ""}`}
              />
              Refresh
            </button>
          </div>
        </div>
      </div>

      {error && (
        <AlertBanner
          variant="error"
          message={error}
          onDismiss={() => setError("")}
        />
      )}
      {notice && (
        <AlertBanner
          variant="success"
          message={notice}
          onDismiss={() => setNotice("")}
        />
      )}

      <div className="surface-card overflow-hidden">
        <div className="flex items-center justify-between border-b border-slate-100 px-6 py-4">
          <h2 className="text-base font-bold text-navy-900">
            Saved Projects ({loading ? "…" : projects.length})
          </h2>
          <Link to="/projects/new" className="btn-primary px-3.5 py-2 text-xs">
            <FolderPlus className="h-4 w-4" />
            Create Project
          </Link>
        </div>

        <div className="p-6">
          {loading ? (
            <div className="space-y-3">
              {[1, 2, 3, 4].map((item) => (
                <div
                  key={item}
                  className="h-14 animate-pulse rounded-xl bg-slate-100"
                />
              ))}
            </div>
          ) : projects.length === 0 ? (
            <EmptyState
              icon={FolderKanban}
              title={
                search || typeFilter !== "all"
                  ? "No matching projects"
                  : "No projects saved yet"
              }
              description={
                search || typeFilter !== "all"
                  ? "Try clearing your search or selecting a different project type."
                  : "Start by creating a project and saving your first client conversation."
              }
              action={
                search || typeFilter !== "all" ? (
                  <button
                    type="button"
                    onClick={() => {
                      setSearch("");
                      setTypeFilter("all");
                    }}
                    className="btn-secondary"
                  >
                    Clear Filters
                  </button>
                ) : (
                  <Link to="/projects/new" className="btn-primary">
                    <FolderPlus className="h-4 w-4" />
                    Create New Project
                  </Link>
                )
              }
            />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[720px] text-left text-sm">
                <thead>
                  <tr className="border-b border-slate-100 text-xs font-semibold uppercase tracking-wide text-slate-400">
                    <th className="pb-3 pr-4">Project</th>
                    <th className="pb-3 pr-4">Type</th>
                    <th className="pb-3 pr-4">Status</th>
                    <th className="pb-3 pr-4 text-center">Sources</th>
                    <th className="pb-3 pr-4 text-center">Requirements</th>
                    <th className="pb-3 pr-4">Last Updated</th>
                    <th className="pb-3 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {projects.map((project) => (
                    <tr
                      key={project.id}
                      className="transition-colors hover:bg-slate-50/80"
                    >
                      <td className="py-4 pr-4">
                        <Link
                          to={`/projects/${project.id}`}
                          className="font-semibold text-navy-900 hover:text-brand-700"
                        >
                          {project.name}
                        </Link>
                        {project.description && (
                          <p className="mt-0.5 line-clamp-1 max-w-xs text-xs text-slate-500">
                            {project.description}
                          </p>
                        )}
                      </td>
                      <td className="py-4 pr-4 text-xs font-medium text-slate-600">
                        {project.project_type}
                      </td>
                      <td className="py-4 pr-4">
                        <StatusBadge status={project.status} />
                      </td>
                      <td className="py-4 pr-4 text-center text-xs font-semibold text-navy-800">
                        {project.source_count}
                      </td>
                      <td className="py-4 pr-4 text-center text-xs font-semibold text-navy-800">
                        {project.requirement_count}
                      </td>
                      <td className="py-4 pr-4 text-xs text-slate-500">
                        {formatDateTime(project.updated_at)}
                      </td>
                      <td className="py-4 text-right">
                        <div className="inline-flex items-center gap-2">
                          <Link
                            to={`/projects/${project.id}`}
                            className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-semibold text-navy-700 hover:border-brand-300 hover:bg-brand-50 hover:text-brand-700"
                          >
                            <ExternalLink className="h-3.5 w-3.5" />
                            Open
                          </Link>
                          <button
                            type="button"
                            onClick={() => handleDelete(project)}
                            disabled={deletingId === project.id}
                            className="inline-flex items-center justify-center rounded-lg border border-slate-200 p-1.5 text-slate-500 transition-colors hover:border-rose-200 hover:bg-rose-50 hover:text-rose-600 disabled:opacity-50"
                            aria-label={`Delete ${project.name}`}
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
