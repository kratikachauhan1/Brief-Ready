import { useCallback, useEffect, useState } from "react";
import { Link, useLocation, useNavigate, useParams } from "react-router-dom";
import {
  ArrowLeft,
  CheckSquare,
  FileSearch,
  Link2,
  MessageSquareText,
  Plus,
  Trash2,
  Users,
} from "lucide-react";
import { api } from "../api/client";
import ConversationForm from "../components/projects/ConversationForm";
import AlertBanner from "../components/ui/AlertBanner";
import EmptyState from "../components/ui/EmptyState";
import StatusBadge from "../components/ui/StatusBadge";
import { getSourceTypeLabel } from "../constants/projectTypes";
import { formatDateTime } from "../utils/format";

export default function ProjectDetailPage() {
  const { projectId } = useParams();
  const location = useLocation();
  const navigate = useNavigate();

  const [project, setProject] = useState(null);
  const [activeTab, setActiveTab] = useState("sources");
  const [showAddForm, setShowAddForm] = useState(false);
  const [loading, setLoading] = useState(true);
  const [savingSource, setSavingSource] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [error, setError] = useState("");
  const [banner, setBanner] = useState(location.state?.banner || "");

  const loadProject = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await api.getProject(projectId);
      setProject(data);
    } catch (err) {
      setError(err.message || "Project not found.");
    } finally {
      setLoading(false);
    }
  }, [projectId]);

  useEffect(() => {
    loadProject();
  }, [loadProject]);

  async function handleAddSource(payload) {
    setSavingSource(true);
    setBanner("");
    try {
      await api.saveSource(project.id, payload);
      setShowAddForm(false);
      setBanner("New source conversation saved to this project.");
      await loadProject();
    } finally {
      setSavingSource(false);
    }
  }

  async function handleDeleteProject() {
    if (!project) return;
    const confirmed = window.confirm(
      `Delete "${project.name}" and all associated sources? This cannot be undone.`
    );
    if (!confirmed) return;

    setDeleting(true);
    setError("");
    try {
      await api.deleteProject(project.id);
      navigate("/history");
    } catch (err) {
      setError(err.message || "Failed to delete project.");
      setDeleting(false);
    }
  }

  if (loading) {
    return (
      <div className="space-y-4">
        <div className="h-32 animate-pulse rounded-2xl bg-slate-100" />
        <div className="h-64 animate-pulse rounded-2xl bg-slate-100" />
      </div>
    );
  }

  if (!project) {
    return (
      <EmptyState
        icon={FileSearch}
        title="Project unavailable"
        description={error || "This project could not be loaded."}
        action={
          <Link to="/history" className="btn-primary">
            <ArrowLeft className="h-4 w-4" />
            Back to Project History
          </Link>
        }
      />
    );
  }

  const tabs = [
    {
      id: "sources",
      label: "Sources",
      count: project.sources.length,
      icon: MessageSquareText,
    },
    {
      id: "requirements",
      label: "Requirements",
      count: project.requirements.length,
      icon: FileSearch,
    },
    {
      id: "evidence",
      label: "Evidence",
      count: project.requirements.reduce(
        (sum, req) => sum + (req.evidence_references?.length || 0),
        0
      ),
      icon: Link2,
    },
    {
      id: "approvals",
      label: "Approvals",
      count: project.approvals.length,
      icon: CheckSquare,
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link
          to="/history"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-navy-900"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Project History
        </Link>

        <button
          type="button"
          onClick={handleDeleteProject}
          disabled={deleting}
          className="inline-flex items-center gap-1.5 rounded-xl border border-rose-200 bg-white px-3.5 py-2 text-xs font-semibold text-rose-600 transition-colors hover:bg-rose-50 disabled:opacity-50"
        >
          <Trash2 className="h-3.5 w-3.5" />
          {deleting ? "Deleting..." : "Delete Project"}
        </button>
      </div>

      {banner && (
        <AlertBanner
          variant="success"
          message={banner}
          onDismiss={() => setBanner("")}
        />
      )}
      {error && (
        <AlertBanner
          variant="error"
          message={error}
          onDismiss={() => setError("")}
        />
      )}

      {/* Header card */}
      <div className="surface-card p-6">
        <div className="flex flex-col gap-4 md:flex-row md:items-start md:justify-between">
          <div>
            <div className="flex flex-wrap items-center gap-2.5">
              <h2 className="text-2xl font-bold tracking-tight text-navy-900">
                {project.name}
              </h2>
              <StatusBadge status={project.status} />
            </div>
            <p className="mt-1 text-sm font-medium text-brand-700">
              {project.project_type}
            </p>
            {project.description && (
              <p className="mt-3 max-w-3xl text-sm leading-relaxed text-slate-600">
                {project.description}
              </p>
            )}
            <p className="mt-3 text-xs text-slate-400">
              Created {formatDateTime(project.created_at)} · Last updated{" "}
              {formatDateTime(project.updated_at)}
            </p>
          </div>

          <button
            type="button"
            onClick={() => {
              setActiveTab("sources");
              setShowAddForm((prev) => !prev);
            }}
            className="btn-primary shrink-0"
          >
            <Plus className="h-4 w-4" />
            {showAddForm ? "Hide Form" : "Add Conversation"}
          </button>
        </div>
      </div>

      {/* Tabs */}
      <div className="surface-card overflow-hidden">
        <div className="flex overflow-x-auto border-b border-slate-100 px-4">
          {tabs.map(({ id, label, count, icon: Icon }) => {
            const active = activeTab === id;
            return (
              <button
                key={id}
                type="button"
                onClick={() => setActiveTab(id)}
                className={`inline-flex shrink-0 items-center gap-2 border-b-2 px-4 py-3.5 text-sm font-semibold transition-colors ${
                  active
                    ? "border-brand-600 text-brand-700"
                    : "border-transparent text-slate-500 hover:text-navy-900"
                }`}
              >
                <Icon className="h-4 w-4" />
                {label}
                <span
                  className={`rounded-full px-2 py-0.5 text-[11px] font-bold ${
                    active
                      ? "bg-brand-100 text-brand-700"
                      : "bg-slate-100 text-slate-600"
                  }`}
                >
                  {count}
                </span>
              </button>
            );
          })}
        </div>

        <div className="space-y-6 p-6">
          {activeTab === "sources" && (
            <>
              {showAddForm && (
                <div className="rounded-2xl border border-brand-200 bg-brand-50/40 p-5">
                  <h3 className="mb-4 text-sm font-bold text-navy-900">
                    Add New Client Conversation
                  </h3>
                  <ConversationForm
                    onSubmit={handleAddSource}
                    submitting={savingSource}
                    submitLabel="Save Conversation"
                  />
                </div>
              )}

              {project.sources.length === 0 ? (
                <EmptyState
                  icon={MessageSquareText}
                  title="No conversations saved yet"
                  description="Paste client emails, discovery call notes, or chat logs to attach source evidence to this project."
                  action={
                    <button
                      type="button"
                      onClick={() => setShowAddForm(true)}
                      className="btn-primary"
                    >
                      <Plus className="h-4 w-4" />
                      Add First Conversation
                    </button>
                  }
                />
              ) : (
                <div className="space-y-4">
                  {project.sources.map((source) => (
                    <article
                      key={source.id}
                      className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-card"
                    >
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <div>
                          <h3 className="text-base font-bold text-navy-900">
                            {source.title}
                          </h3>
                          <div className="mt-1 flex flex-wrap items-center gap-3 text-xs text-slate-500">
                            <span className="rounded-full bg-slate-100 px-2.5 py-0.5 font-semibold text-navy-700">
                              {getSourceTypeLabel(source.source_type)}
                            </span>
                            {source.participants && (
                              <span className="inline-flex items-center gap-1">
                                <Users className="h-3.5 w-3.5" />
                                {source.participants}
                              </span>
                            )}
                          </div>
                        </div>
                        <span className="text-xs text-slate-400">
                          {formatDateTime(source.created_at)}
                        </span>
                      </div>

                      <div className="mt-4 max-h-80 overflow-y-auto whitespace-pre-wrap rounded-xl border border-slate-100 bg-slate-50 p-4 text-sm leading-relaxed text-navy-800">
                        {source.raw_content}
                      </div>
                    </article>
                  ))}
                </div>
              )}
            </>
          )}

          {activeTab === "requirements" && (
            <EmptyState
              icon={FileSearch}
              title="No requirements extracted yet"
              description="The SQLite requirements table is ready. AI requirement extraction is planned for the next phase, so no mock requirements are shown here."
            />
          )}

          {activeTab === "evidence" && (
            <EmptyState
              icon={Link2}
              title="No evidence references linked yet"
              description="Evidence references will link extracted requirements directly back to exact quotes inside your saved source conversations once extraction is added."
            />
          )}

          {activeTab === "approvals" && (
            <EmptyState
              icon={CheckSquare}
              title="No approval records yet"
              description="The SQLite approvals table is configured and ready for reviewer sign-offs once structured briefs are generated."
            />
          )}
        </div>
      </div>
    </div>
  );
}
