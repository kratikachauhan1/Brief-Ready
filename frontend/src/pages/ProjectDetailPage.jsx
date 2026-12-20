import { useCallback, useEffect, useState } from "react";
import { Link, useLocation, useNavigate, useParams } from "react-router-dom";
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  CheckSquare,
  Clock,
  FileSearch,
  Link2,
  MessageSquareText,
  Plus,
  Sparkles,
  Trash2,
  Users,
} from "lucide-react";
import { api } from "../api/client";
import ConversationForm from "../components/projects/ConversationForm";
import AlertBanner from "../components/ui/AlertBanner";
import EmptyState from "../components/ui/EmptyState";
import StatusBadge from "../components/ui/StatusBadge";
import {
  ACTOR_TYPE_LABELS,
  POLARITY_LABELS,
  REQUIREMENT_STATUS_META,
  getSourceTypeLabel,
} from "../constants/projectTypes";
import { formatDateTime } from "../utils/format";

export default function ProjectDetailPage() {
  const { projectId } = useParams();
  const location = useLocation();
  const navigate = useNavigate();

  const [project, setProject] = useState(null);
  const [activeTab, setActiveTab] = useState("sources");
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [showAddForm, setShowAddForm] = useState(false);
  const [loading, setLoading] = useState(true);
  const [savingSource, setSavingSource] = useState(false);
  const [analyzingSourceId, setAnalyzingSourceId] = useState(null);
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
    setError("");
    try {
      const saved = await api.saveSource(project.id, payload);
      setShowAddForm(false);
      if (saved.analysis?.status === "completed") {
        setBanner(`Source saved. ${saved.analysis.message}`);
        setActiveTab("requirements");
      } else if (saved.analysis?.status === "skipped") {
        setBanner(`Source saved. ${saved.analysis.message}`);
      } else if (saved.analysis?.status === "failed") {
        setError(`Source saved, but AI extraction failed: ${saved.analysis.message}`);
      } else {
        setBanner("New source conversation saved to this project.");
      }
      await loadProject();
    } finally {
      setSavingSource(false);
    }
  }

  async function handleRunExtraction(sourceId) {
    setAnalyzingSourceId(sourceId);
    setError("");
    setBanner("");
    try {
      const result = await api.analyzeSource(project.id, sourceId);
      if (result.status === "completed") {
        setBanner(result.message);
        setActiveTab("requirements");
      } else if (result.status === "skipped") {
        setBanner(result.message);
      } else {
        setError(result.message || "AI extraction failed.");
      }
      await loadProject();
    } catch (err) {
      setError(err.message || "Failed to run AI extraction.");
    } finally {
      setAnalyzingSourceId(null);
    }
  }

  async function handleDeleteProject() {
    if (!project) return;
    const confirmed = window.confirm(
      `Delete "${project.name}" and all associated sources and requirements? This cannot be undone.`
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

  const allEvidence = project.requirements.flatMap((req) =>
    (req.evidence_references || []).map((ev) => ({
      ...ev,
      requirementCode: req.code || `REQ-${req.id}`,
      requirementTitle: req.title,
      requirementStatus: req.status,
    }))
  );

  const filteredRequirements =
    statusFilter === "ALL"
      ? project.requirements
      : project.requirements.filter((req) => req.status === statusFilter);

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
      count: allEvidence.length,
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
                    submitLabel="Save & Extract Requirements"
                  />
                </div>
              )}

              {project.sources.length === 0 ? (
                <EmptyState
                  icon={MessageSquareText}
                  title="No conversations saved yet"
                  description="Paste client emails, discovery call notes, or import a Google Meet transcript to extract requirements."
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
                      <div className="flex flex-wrap items-start justify-between gap-3">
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
                            <span>{formatDateTime(source.created_at)}</span>
                          </div>
                        </div>

                        <button
                          type="button"
                          onClick={() => handleRunExtraction(source.id)}
                          disabled={analyzingSourceId === source.id}
                          className="btn-secondary px-3 py-1.5 text-xs"
                        >
                          <Sparkles className="h-3.5 w-3.5 text-brand-600" />
                          {analyzingSourceId === source.id
                            ? "Analyzing..."
                            : "Run AI Extraction"}
                        </button>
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
            <>
              {project.requirements.length === 0 ? (
                <EmptyState
                  icon={FileSearch}
                  title="No requirements extracted yet"
                  description="Add a client conversation or click 'Run AI Extraction' on an existing source (requires GEMINI_API_KEY in backend/.env)."
                />
              ) : (
                <div className="space-y-4">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div className="flex flex-wrap gap-2">
                      {["ALL", "STATED", "UNCLEAR", "MISSING", "CONFLICT"].map(
                        (st) => (
                          <button
                            key={st}
                            type="button"
                            onClick={() => setStatusFilter(st)}
                            className={`rounded-full border px-3 py-1 text-xs font-semibold transition-colors ${
                              statusFilter === st
                                ? "border-brand-600 bg-brand-600 text-white"
                                : "border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
                            }`}
                          >
                            {st}
                          </button>
                        )
                      )}
                    </div>
                    <p className="text-xs text-slate-500">
                      All AI-extracted items remain <strong>Pending Review</strong> until human approval.
                    </p>
                  </div>

                  {filteredRequirements.map((req) => {
                    const statusMeta = REQUIREMENT_STATUS_META[req.status] || {
                      label: req.status,
                      classes: "bg-slate-100 text-slate-700 border-slate-200",
                    };
                    return (
                      <article
                        key={req.id}
                        className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-card"
                      >
                        <div className="flex flex-wrap items-start justify-between gap-2">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="rounded-lg bg-navy-900 px-2.5 py-0.5 font-mono text-xs font-bold text-white">
                              {req.code || `REQ-${req.id}`}
                            </span>
                            <span
                              className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-bold ${statusMeta.classes}`}
                            >
                              {statusMeta.label}
                            </span>
                            <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-navy-700">
                              {ACTOR_TYPE_LABELS[req.actor_type] || req.actor_type}
                            </span>
                            {req.polarity !== "requirement" && (
                              <span className="rounded-full bg-purple-50 px-2.5 py-0.5 text-xs font-semibold text-purple-700">
                                {POLARITY_LABELS[req.polarity] || req.polarity}
                              </span>
                            )}
                          </div>

                          <div className="flex items-center gap-2 text-xs">
                            {req.confidence_score !== null && (
                              <span className="rounded-lg border border-slate-200 bg-slate-50 px-2 py-0.5 font-semibold text-navy-700">
                                Confidence: {Math.round(req.confidence_score * 100)}%
                              </span>
                            )}
                            <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2.5 py-0.5 font-semibold text-amber-700">
                              <Clock className="h-3 w-3" />
                              {req.approval_status === "approved"
                                ? "Approved"
                                : "Pending Review"}
                            </span>
                          </div>
                        </div>

                        <h3 className="mt-3 text-base font-bold text-navy-900">
                          {req.title}
                        </h3>
                        <p className="mt-1 text-sm leading-relaxed text-slate-700">
                          {req.description}
                        </p>

                        {req.explanation && (
                          <p className="mt-2.5 text-xs leading-relaxed text-slate-500">
                            <strong className="text-navy-700">Rationale:</strong>{" "}
                            {req.explanation}
                          </p>
                        )}

                        {req.evidence_references?.length > 0 && (
                          <div className="mt-3 space-y-2">
                            {req.evidence_references.map((ev) => (
                              <div
                                key={ev.id}
                                className="rounded-xl border border-slate-200/80 bg-slate-50 p-3 text-xs"
                              >
                                <div className="flex flex-wrap items-center justify-between gap-2">
                                  <div className="flex flex-wrap items-center gap-2 font-semibold text-navy-700">
                                    {ev.speaker && <span>{ev.speaker}</span>}
                                    {ev.timestamp_label && (
                                      <span className="rounded bg-white px-1.5 py-0.5 font-mono text-[11px] text-slate-500 ring-1 ring-slate-200">
                                        {ev.timestamp_label}
                                      </span>
                                    )}
                                  </div>
                                  <span
                                    className={`inline-flex items-center gap-1 font-semibold ${
                                      ev.is_verified
                                        ? "text-emerald-700"
                                        : "text-amber-700"
                                    }`}
                                  >
                                    {ev.is_verified ? (
                                      <>
                                        <CheckCircle2 className="h-3.5 w-3.5" />
                                        Verified quote
                                      </>
                                    ) : (
                                      <>
                                        <AlertTriangle className="h-3.5 w-3.5" />
                                        Unverified quote
                                      </>
                                    )}
                                  </span>
                                </div>
                                <blockquote className="mt-1.5 border-l-2 border-brand-400 pl-3 italic text-slate-700">
                                  "{ev.excerpt}"
                                </blockquote>
                              </div>
                            ))}
                          </div>
                        )}
                      </article>
                    );
                  })}
                </div>
              )}
            </>
          )}

          {activeTab === "evidence" && (
            <>
              {allEvidence.length === 0 ? (
                <EmptyState
                  icon={Link2}
                  title="No evidence references linked yet"
                  description="Evidence references appear here after AI extraction verifies quotations against your saved source text."
                />
              ) : (
                <div className="space-y-3">
                  {allEvidence.map((ev) => (
                    <div
                      key={ev.id}
                      className="rounded-2xl border border-slate-200/80 bg-white p-4 shadow-card"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                        <div className="flex items-center gap-2">
                          <span className="rounded bg-navy-900 px-2 py-0.5 font-mono font-bold text-white">
                            {ev.requirementCode}
                          </span>
                          <span className="font-semibold text-navy-900">
                            {ev.requirementTitle}
                          </span>
                        </div>
                        <span
                          className={`inline-flex items-center gap-1 font-semibold ${
                            ev.is_verified ? "text-emerald-700" : "text-amber-700"
                          }`}
                        >
                          {ev.is_verified ? "Verified in source" : "Unverified"}
                        </span>
                      </div>
                      <blockquote className="mt-2 border-l-2 border-brand-500 pl-3 text-sm italic text-slate-700">
                        "{ev.excerpt}"
                      </blockquote>
                      {(ev.speaker || ev.timestamp_label) && (
                        <p className="mt-1.5 text-xs text-slate-500">
                          {ev.speaker || "Unknown speaker"}
                          {ev.timestamp_label ? ` · ${ev.timestamp_label}` : ""}
                        </p>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </>
          )}

          {activeTab === "approvals" && (
            <EmptyState
              icon={CheckSquare}
              title="Human review required"
              description="AI-extracted requirements are never auto-approved. Individual requirement approval actions are part of the next milestone."
            />
          )}
        </div>
      </div>
    </div>
  );
}
