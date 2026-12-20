import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  FileSearch,
  FolderKanban,
  FolderPlus,
  HelpCircle,
  MessageSquareText,
  RefreshCw,
  Video,
} from "lucide-react";
import { api } from "../api/client";
import AlertBanner from "../components/ui/AlertBanner";
import EmptyState from "../components/ui/EmptyState";
import StatCard from "../components/ui/StatCard";
import StatusBadge from "../components/ui/StatusBadge";
import { formatDate } from "../utils/format";

export default function DashboardPage({ health }) {
  const [stats, setStats] = useState(null);
  const [projects, setProjects] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function loadDashboard() {
    setLoading(true);
    setError("");
    try {
      const [statsData, projectsData] = await Promise.all([
        api.getDashboardStats(),
        api.listProjects(),
      ]);
      setStats(statsData);
      setProjects(projectsData);
    } catch (err) {
      setError(
        err.message ||
          "Could not load dashboard metrics. Confirm the FastAPI backend is running."
      );
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadDashboard();
  }, []);

  const recentProjects = projects.slice(0, 5);

  return (
    <div className="space-y-6">
      {/* Intro banner */}
      <div className="relative overflow-hidden rounded-2xl bg-gradient-to-br from-navy-900 via-navy-800 to-brand-900 p-6 text-white shadow-sm sm:p-7">
        <div className="relative z-10 flex flex-col gap-5 lg:flex-row lg:items-center lg:justify-between">
          <div className="max-w-2xl">
            <span className="inline-flex items-center gap-1.5 rounded-full border border-white/15 bg-white/10 px-3 py-1 text-xs font-semibold text-brand-100">
              Project Intelligence Workspace
            </span>
            <h2 className="mt-3 text-2xl font-bold tracking-tight sm:text-3xl">
              Organize client conversations for structured briefs
            </h2>
            <p className="mt-2 text-sm leading-relaxed text-slate-300">
              Create projects and save raw client conversations into SQLite.
              Metrics below reflect live database records only — no simulated AI
              extraction results are shown.
            </p>
          </div>
          <div className="flex flex-wrap gap-3">
            <Link
              to="/projects/new"
              className="inline-flex items-center gap-2 rounded-xl bg-white px-4 py-2.5 text-sm font-semibold text-navy-900 shadow-sm transition-colors hover:bg-brand-50"
            >
              <FolderPlus className="h-4 w-4 text-brand-600" />
              Create New Project
            </Link>
            <Link
              to="/conversations/new"
              className="inline-flex items-center gap-2 rounded-xl border border-white/20 bg-white/10 px-4 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-white/20"
            >
              <MessageSquareText className="h-4 w-4" />
              Paste Conversation
            </Link>
          </div>
        </div>
        <div
          className="pointer-events-none absolute -right-12 -top-16 h-56 w-56 rounded-full bg-brand-500/20 blur-3xl"
          aria-hidden="true"
        />
      </div>

      {error && (
        <AlertBanner
          variant="error"
          title="Backend connection issue"
          message={error}
          onDismiss={() => setError("")}
        />
      )}

      {/* Required 4 KPI cards */}
      <section aria-label="Key metrics">
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <StatCard
            label="Total Projects"
            value={stats?.total_projects ?? 0}
            hint={
              stats
                ? `${stats.total_sources} saved conversation source${
                    stats.total_sources === 1 ? "" : "s"
                  }`
                : "Live count from SQLite"
            }
            icon={FolderKanban}
            accent="navy"
            loading={loading}
          />
          <StatCard
            label="Requirements Extracted"
            value={stats?.requirements_extracted ?? 0}
            hint="Stored in requirements table (AI extraction pending)"
            icon={FileSearch}
            accent="purple"
            loading={loading}
          />
          <StatCard
            label="Missing Information"
            value={stats?.missing_information ?? 0}
            hint="Flagged requirements awaiting client clarification"
            icon={HelpCircle}
            accent="amber"
            loading={loading}
          />
          <StatCard
            label="Conflicts Detected"
            value={stats?.conflicts_detected ?? 0}
            hint="Conflicting statements awaiting resolution"
            icon={AlertTriangle}
            accent="rose"
            loading={loading}
          />
        </div>
      </section>

      <div className="grid gap-6 xl:grid-cols-3">
        {/* Recent projects */}
        <section className="surface-card flex flex-col xl:col-span-2">
          <div className="flex items-center justify-between border-b border-slate-100 px-6 py-4">
            <div>
              <h3 className="text-base font-bold text-navy-900">
                Recent Projects
              </h3>
              <p className="text-xs text-slate-500">
                Latest projects persisted in your workspace database
              </p>
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={loadDashboard}
                className="btn-secondary px-3 py-1.5 text-xs"
                disabled={loading}
              >
                <RefreshCw
                  className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`}
                />
                Refresh
              </button>
              <Link
                to="/history"
                className="inline-flex items-center gap-1 text-xs font-semibold text-brand-700 hover:text-brand-800"
              >
                View all
                <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </div>
          </div>

          <div className="p-6">
            {loading ? (
              <div className="space-y-3">
                {[1, 2, 3].map((row) => (
                  <div
                    key={row}
                    className="h-14 animate-pulse rounded-xl bg-slate-100"
                  />
                ))}
              </div>
            ) : recentProjects.length === 0 ? (
              <EmptyState
                icon={FolderKanban}
                title="No projects yet"
                description="Create your first project and optionally paste a client conversation to start organizing requirements."
                action={
                  <Link to="/projects/new" className="btn-primary">
                    <FolderPlus className="h-4 w-4" />
                    Create New Project
                  </Link>
                }
              />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full min-w-[540px] text-left text-sm">
                  <thead>
                    <tr className="border-b border-slate-100 text-xs font-semibold uppercase tracking-wide text-slate-400">
                      <th className="pb-3 pr-4">Project</th>
                      <th className="pb-3 pr-4">Type</th>
                      <th className="pb-3 pr-4">Sources</th>
                      <th className="pb-3 pr-4">Status</th>
                      <th className="pb-3 text-right">Updated</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {recentProjects.map((project) => (
                      <tr
                        key={project.id}
                        className="group transition-colors hover:bg-slate-50/80"
                      >
                        <td className="py-3.5 pr-4">
                          <Link
                            to={`/projects/${project.id}`}
                            className="font-semibold text-navy-900 group-hover:text-brand-700"
                          >
                            {project.name}
                          </Link>
                          {project.description && (
                            <p className="mt-0.5 line-clamp-1 text-xs text-slate-500">
                              {project.description}
                            </p>
                          )}
                        </td>
                        <td className="py-3.5 pr-4 text-xs font-medium text-slate-600">
                          {project.project_type}
                        </td>
                        <td className="py-3.5 pr-4 text-xs font-semibold text-navy-700">
                          {project.source_count}
                        </td>
                        <td className="py-3.5 pr-4">
                          <StatusBadge status={project.status} />
                        </td>
                        <td className="py-3.5 text-right text-xs text-slate-500">
                          {formatDate(project.updated_at)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </section>

        {/* Quick actions & foundation status */}
        <section className="space-y-4">
          <div className="surface-card p-6">
            <h3 className="text-base font-bold text-navy-900">Quick Actions</h3>
            <p className="mt-1 text-xs text-slate-500">
              Jump directly into core workspace flows
            </p>
            <div className="mt-4 space-y-2.5">
              <Link
                to="/projects/new"
                className="flex items-center justify-between rounded-xl border border-slate-200 p-3.5 text-sm font-semibold text-navy-800 transition-all hover:border-brand-300 hover:bg-brand-50/50"
              >
                <span className="flex items-center gap-3">
                  <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-100 text-brand-700">
                    <FolderPlus className="h-4 w-4" />
                  </span>
                  New Project
                </span>
                <ArrowRight className="h-4 w-4 text-slate-400" />
              </Link>

              <Link
                to="/conversations/new"
                className="flex items-center justify-between rounded-xl border border-slate-200 p-3.5 text-sm font-semibold text-navy-800 transition-all hover:border-brand-300 hover:bg-brand-50/50"
              >
                <span className="flex items-center gap-3">
                  <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-navy-900/5 text-navy-800">
                    <MessageSquareText className="h-4 w-4" />
                  </span>
                  Add Conversation
                </span>
                <ArrowRight className="h-4 w-4 text-slate-400" />
              </Link>

              <Link
                to="/integrations/google-meet"
                className="flex items-center justify-between rounded-xl border border-slate-200 p-3.5 text-sm font-semibold text-navy-800 transition-all hover:border-brand-300 hover:bg-brand-50/50"
              >
                <span className="flex items-center gap-3">
                  <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-slate-100 text-slate-600">
                    <Video className="h-4 w-4" />
                  </span>
                  Google Meet Setup
                </span>
                <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-semibold text-slate-600">
                  Planned
                </span>
              </Link>
            </div>
          </div>

          <div className="surface-card p-6">
            <h3 className="text-base font-bold text-navy-900">
              System Readiness
            </h3>
            <ul className="mt-4 space-y-3 text-xs">
              <li className="flex items-center justify-between">
                <span className="text-slate-600">FastAPI Backend</span>
                <span
                  className={`inline-flex items-center gap-1 font-semibold ${
                    health?.status === "ok"
                      ? "text-emerald-700"
                      : "text-rose-600"
                  }`}
                >
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  {health?.status === "ok" ? "Online" : "Offline"}
                </span>
              </li>
              <li className="flex items-center justify-between">
                <span className="text-slate-600">SQLite Schema (5 tables)</span>
                <span className="font-semibold text-emerald-700">
                  {health?.database === "connected" ? "Connected" : "Checking"}
                </span>
              </li>
              <li className="flex items-center justify-between">
                <span className="text-slate-600">AI Extraction Pipeline</span>
                <span className="rounded-full bg-slate-100 px-2 py-0.5 font-semibold text-slate-600">
                  Not implemented
                </span>
              </li>
              <li className="flex items-center justify-between">
                <span className="text-slate-600">Google Meet OAuth</span>
                <span className="rounded-full bg-slate-100 px-2 py-0.5 font-semibold text-slate-600">
                  Not connected
                </span>
              </li>
            </ul>
          </div>
        </section>
      </div>
    </div>
  );
}
