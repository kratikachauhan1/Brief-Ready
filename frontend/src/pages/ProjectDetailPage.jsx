import { useCallback, useEffect, useState } from "react";
import { Link, useLocation, useNavigate, useParams } from "react-router-dom";
import {
  Activity,
  ArrowLeft,
  Building2,
  Calendar,
  CalendarClock,
  CheckSquare,
  FileText,
  Flag,
  Handshake,
  HelpCircle,
  LayoutDashboard,
  Link2,
  ListChecks,
  MessageSquareText,
  MessageSquareWarning,
  Plus,
  Save,
  Sparkles,
  Trash2,
  Users,
} from "lucide-react";
import { api } from "../api/client";
import ScheduleMeetingModal from "../components/meetings/ScheduleMeetingModal";
import ActivityTimeline from "../components/pm/ActivityTimeline";
import CommitmentsPanel from "../components/pm/CommitmentsPanel";
import FeedbackPanel from "../components/pm/FeedbackPanel";
import LinksPanel from "../components/pm/LinksPanel";
import MilestonesPanel from "../components/pm/MilestonesPanel";
import TasksBoardPanel from "../components/pm/TasksBoardPanel";
import ChecklistPanel from "../components/projects/ChecklistPanel";
import ClientQuestionsPanel from "../components/projects/ClientQuestionsPanel";
import ConversationForm from "../components/projects/ConversationForm";
import ProjectBriefPanel from "../components/projects/ProjectBriefPanel";
import RequirementReviewPanel from "../components/projects/RequirementReviewPanel";
import AlertBanner from "../components/ui/AlertBanner";
import EmptyState from "../components/ui/EmptyState";
import StatusBadge from "../components/ui/StatusBadge";
import {
  PRIORITIES,
  PRIORITY_META,
  PROJECT_STATUSES,
  PROJECT_STATUS_META,
  getSourceTypeLabel,
} from "../constants/projectTypes";
import { formatDate, formatDateTime } from "../utils/format";

export default function ProjectDetailPage() {
  const { projectId } = useParams();
  const location = useLocation();
  const navigate = useNavigate();

  const [project, setProject] = useState(null);
  const [clients, setClients] = useState([]);
  const [tasks, setTasks] = useState([]);
  const [milestones, setMilestones] = useState([]);
  const [feedbackItems, setFeedbackItems] = useState([]);
  const [commitments, setCommitments] = useState([]);
  const [links, setLinks] = useState([]);
  const [activity, setActivity] = useState([]);

  const [activeTab, setActiveTab] = useState("overview");
  const [reqSubTab, setReqSubTab] = useState("sources");
  const [showAddForm, setShowAddForm] = useState(false);
  const [scheduleOpen, setScheduleOpen] = useState(false);
  const [googleStatus, setGoogleStatus] = useState(null);
  const [editingMeta, setEditingMeta] = useState(false);
  const [metaForm, setMetaForm] = useState({});
  const [savingMeta, setSavingMeta] = useState(false);

  const [loading, setLoading] = useState(true);
  const [savingSource, setSavingSource] = useState(false);
  const [analyzingSourceId, setAnalyzingSourceId] = useState(null);
  const [deleting, setDeleting] = useState(false);
  const [error, setError] = useState("");
  const [banner, setBanner] = useState(location.state?.banner || "");

  const loadWorkspace = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [
        projData,
        clientsData,
        tasksData,
        msData,
        fbData,
        cmData,
        linksData,
        actData,
      ] = await Promise.all([
        api.getProject(projectId),
        api.listClients(),
        api.listProjectTasks(projectId),
        api.listMilestones(projectId),
        api.listFeedback(projectId),
        api.listCommitments(projectId),
        api.listProjectLinks(projectId),
        api.listProjectActivity(projectId),
      ]);
      setProject(projData);
      setClients(clientsData || []);
      setTasks(tasksData || []);
      setMilestones(msData || []);
      setFeedbackItems(fbData || []);
      setCommitments(cmData || []);
      setLinks(linksData || []);
      setActivity(actData || []);
      api.getGoogleMeetStatus().then(setGoogleStatus).catch(() => {});
      setMetaForm({
        name: projData.name || "",
        client_id: projData.client_id ? String(projData.client_id) : "",
        status: projData.status || "planning",
        priority: projData.priority || "medium",
        start_date: projData.start_date || "",
        target_end_date: projData.target_end_date || "",
        budget: projData.budget ?? "",
        currency: projData.currency || "USD",
        description: projData.description || "",
      });
    } catch (err) {
      setError(err.message || "Project not found.");
    } finally {
      setLoading(false);
    }
  }, [projectId]);

  useEffect(() => {
    loadWorkspace();
  }, [loadWorkspace]);

  async function handleSaveMeta(e) {
    e.preventDefault();
    setSavingMeta(true);
    setError("");
    try {
      await api.updateProject(project.id, {
        name: metaForm.name.trim(),
        client_id: metaForm.client_id ? Number(metaForm.client_id) : null,
        status: metaForm.status,
        priority: metaForm.priority,
        start_date: metaForm.start_date || null,
        target_end_date: metaForm.target_end_date || null,
        budget: metaForm.budget !== "" ? Number(metaForm.budget) : null,
        currency: metaForm.currency || "USD",
        description: metaForm.description.trim() || null,
      });
      setEditingMeta(false);
      setBanner("Project details updated.");
      await loadWorkspace();
    } catch (err) {
      setError(err.message || "Failed to update project.");
    } finally {
      setSavingMeta(false);
    }
  }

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
        setReqSubTab("review");
      } else if (saved.analysis?.status === "skipped") {
        setBanner(`Source saved. ${saved.analysis.message}`);
      } else if (saved.analysis?.status === "failed") {
        setError(`Source saved, but AI extraction failed: ${saved.analysis.message}`);
      } else {
        setBanner("New source conversation saved to this project.");
      }
      await loadWorkspace();
    } catch (err) {
      setError(err.message || "Failed to save source.");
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
        setReqSubTab("review");
      } else if (result.status === "skipped") {
        setBanner(result.message);
      } else {
        setError(result.message || "AI extraction failed.");
      }
      await loadWorkspace();
    } catch (err) {
      setError(err.message || "Failed to run AI extraction.");
    } finally {
      setAnalyzingSourceId(null);
    }
  }

  async function handleDeleteProject() {
    if (!project) return;
    if (
      !window.confirm(
        `Delete "${project.name}" and all associated tasks, sources, and requirements?`
      )
    ) {
      return;
    }
    setDeleting(true);
    setError("");
    try {
      await api.deleteProject(project.id);
      navigate("/projects");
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
        icon={FileText}
        title="Project unavailable"
        description={error || "This project could not be loaded."}
        action={
          <Link to="/projects" className="btn-primary">
            <ArrowLeft className="h-4 w-4" />
            Back to Projects
          </Link>
        }
      />
    );
  }

  const prMeta = PRIORITY_META[project.priority] || PRIORITY_META.medium;
  const allEvidence = project.requirements.flatMap((req) =>
    (req.evidence_references || []).map((ev) => ({
      ...ev,
      requirementCode: req.code || `REQ-${req.id}`,
      requirementTitle: req.title,
    }))
  );

  const mainTabs = [
    { id: "overview", label: "Overview", icon: LayoutDashboard },
    { id: "requirements", label: "Requirements & Brief", count: project.requirements.length, icon: FileText },
    { id: "tasks", label: "Tasks", count: tasks.length, icon: CheckSquare },
    { id: "milestones", label: "Milestones", count: milestones.length, icon: Flag },
    { id: "feedback", label: "Client Feedback", count: feedbackItems.length, icon: MessageSquareWarning },
    { id: "commitments", label: "Decisions & Commitments", count: commitments.length, icon: Handshake },
    { id: "links", label: "Docs & Links", count: links.length, icon: Link2 },
    { id: "activity", label: "Activity", count: activity.length, icon: Activity },
  ];

  const reqSubTabs = [
    { id: "sources", label: "Sources", count: project.sources.length, icon: MessageSquareText },
    { id: "review", label: "Requirement Review", count: project.requirements.length, icon: CheckSquare },
    { id: "checklist", label: "Checklist", icon: ListChecks },
    { id: "questions", label: "Client Questions", count: project.questions?.length || 0, icon: HelpCircle },
    { id: "brief", label: "Project Brief & PDF", icon: FileText },
    { id: "evidence", label: "Evidence", count: allEvidence.length, icon: Link2 },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link
          to="/projects"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-navy-900"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Projects
        </Link>

        <div className="flex gap-2">
          <button
            type="button"
            onClick={() => {
              setActiveTab("overview");
              setEditingMeta((prev) => !prev);
            }}
            className="btn-secondary px-3.5 py-2 text-xs"
          >
            {editingMeta ? "Close Edit" : "Edit Project"}
          </button>
          <button
            type="button"
            onClick={handleDeleteProject}
            disabled={deleting}
            className="inline-flex items-center gap-1.5 rounded-xl border border-rose-200 bg-white px-3.5 py-2 text-xs font-semibold text-rose-600 hover:bg-rose-50 disabled:opacity-50"
          >
            <Trash2 className="h-3.5 w-3.5" />
            {deleting ? "Deleting..." : "Delete"}
          </button>
        </div>
      </div>

      {banner && (
        <AlertBanner variant="success" message={banner} onDismiss={() => setBanner("")} />
      )}
      {error && (
        <AlertBanner variant="error" message={error} onDismiss={() => setError("")} />
      )}

      {/* Workspace Header Card */}
      <div className="surface-card p-6">
        <div className="flex flex-col gap-4 md:flex-row md:items-start md:justify-between">
          <div>
            <div className="flex flex-wrap items-center gap-2.5">
              <h2 className="text-2xl font-bold tracking-tight text-navy-900">
                {project.name}
              </h2>
              <StatusBadge status={project.status} />
              <span className={`rounded-full border px-2.5 py-0.5 text-xs font-semibold ${prMeta.classes}`}>
                {prMeta.label} Priority
              </span>
            </div>

            <div className="mt-2 flex flex-wrap items-center gap-4 text-xs text-slate-600">
              <span className="font-semibold text-brand-700">{project.project_type}</span>
              {project.client_id ? (
                <Link
                  to={`/clients/${project.client_id}`}
                  className="inline-flex items-center gap-1 font-semibold text-navy-800 hover:text-brand-700"
                >
                  <Building2 className="h-3.5 w-3.5 text-slate-400" />
                  {project.client_name}
                </Link>
              ) : (
                <span className="text-slate-400">No client linked</span>
              )}
              {project.target_end_date && (
                <span className="inline-flex items-center gap-1">
                  <Calendar className="h-3.5 w-3.5 text-slate-400" />
                  Target: {formatDate(project.target_end_date)}
                </span>
              )}
              {project.budget !== null && project.budget !== undefined && (
                <span className="font-semibold text-navy-800">
                  Budget: {project.currency} {Number(project.budget).toLocaleString()}
                </span>
              )}
            </div>
          </div>

          <div className="flex shrink-0 flex-wrap gap-2">
            <button
              type="button"
              onClick={() => setScheduleOpen(true)}
              className="btn-secondary"
            >
              <CalendarClock className="h-4 w-4 text-brand-600" />
              Schedule Meeting
            </button>
            <button
              type="button"
              onClick={() => {
                setActiveTab("requirements");
                setReqSubTab("sources");
                setShowAddForm((prev) => !prev);
              }}
              className="btn-primary"
            >
              <Plus className="h-4 w-4" />
              Add Conversation
            </button>
          </div>
        </div>
      </div>

      <ScheduleMeetingModal
        open={scheduleOpen}
        onClose={() => setScheduleOpen(false)}
        defaultClientId={project.client_id || ""}
        defaultProjectId={project.id}
        googleStatus={googleStatus}
        onScheduled={(m) => {
          setBanner(
            m.meet_link
              ? `Scheduled "${m.title}" with Google Meet link ready.`
              : `Scheduled "${m.title}".`
          );
          loadWorkspace();
        }}
      />

      {/* Main Project Workspace Tabs */}
      <div className="surface-card overflow-hidden">
        <div className="flex overflow-x-auto border-b border-slate-100 px-3">
          {mainTabs.map(({ id, label, count, icon: Icon }) => {
            const active = activeTab === id;
            return (
              <button
                key={id}
                type="button"
                onClick={() => setActiveTab(id)}
                className={`inline-flex shrink-0 items-center gap-2 border-b-2 px-3.5 py-3.5 text-xs font-bold transition-colors sm:text-sm ${
                  active
                    ? "border-brand-600 text-brand-700"
                    : "border-transparent text-slate-500 hover:text-navy-900"
                }`}
              >
                <Icon className="h-4 w-4" />
                {label}
                {typeof count === "number" && (
                  <span
                    className={`rounded-full px-1.5 py-0.5 text-[10px] font-bold ${
                      active ? "bg-brand-100 text-brand-700" : "bg-slate-100 text-slate-600"
                    }`}
                  >
                    {count}
                  </span>
                )}
              </button>
            );
          })}
        </div>

        <div className="space-y-6 p-6">
          {/* 1. OVERVIEW */}
          {activeTab === "overview" && (
            <div className="space-y-6">
              {editingMeta && (
                <form
                  onSubmit={handleSaveMeta}
                  className="grid gap-3 rounded-2xl border border-brand-200 bg-brand-50/40 p-5 sm:grid-cols-2 lg:grid-cols-4"
                >
                  <div className="sm:col-span-2">
                    <label className="form-label">Project Name *</label>
                    <input
                      className="form-input"
                      value={metaForm.name}
                      onChange={(e) => setMetaForm({ ...metaForm, name: e.target.value })}
                      required
                    />
                  </div>
                  <div>
                    <label className="form-label">Client</label>
                    <select
                      className="form-input"
                      value={metaForm.client_id}
                      onChange={(e) => setMetaForm({ ...metaForm, client_id: e.target.value })}
                    >
                      <option value="">Unassigned</option>
                      {clients.map((c) => (
                        <option key={c.id} value={String(c.id)}>
                          {c.name}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="form-label">Status</label>
                    <select
                      className="form-input"
                      value={metaForm.status}
                      onChange={(e) => setMetaForm({ ...metaForm, status: e.target.value })}
                    >
                      {PROJECT_STATUSES.map((s) => (
                        <option key={s} value={s}>
                          {PROJECT_STATUS_META[s].label}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="form-label">Priority</label>
                    <select
                      className="form-input"
                      value={metaForm.priority}
                      onChange={(e) => setMetaForm({ ...metaForm, priority: e.target.value })}
                    >
                      {PRIORITIES.map((p) => (
                        <option key={p} value={p}>
                          {PRIORITY_META[p].label}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="form-label">Start Date</label>
                    <input
                      type="date"
                      className="form-input"
                      value={metaForm.start_date}
                      onChange={(e) => setMetaForm({ ...metaForm, start_date: e.target.value })}
                    />
                  </div>
                  <div>
                    <label className="form-label">Target End Date</label>
                    <input
                      type="date"
                      className="form-input"
                      value={metaForm.target_end_date}
                      onChange={(e) =>
                        setMetaForm({ ...metaForm, target_end_date: e.target.value })
                      }
                    />
                  </div>
                  <div>
                    <label className="form-label">Budget ({metaForm.currency})</label>
                    <input
                      type="number"
                      min="0"
                      step="0.01"
                      className="form-input"
                      value={metaForm.budget}
                      onChange={(e) => setMetaForm({ ...metaForm, budget: e.target.value })}
                    />
                  </div>
                  <div className="sm:col-span-2 lg:col-span-4">
                    <label className="form-label">Description</label>
                    <textarea
                      rows={2}
                      className="form-input"
                      value={metaForm.description}
                      onChange={(e) =>
                        setMetaForm({ ...metaForm, description: e.target.value })
                      }
                    />
                  </div>
                  <div className="flex justify-end gap-2 sm:col-span-2 lg:col-span-4">
                    <button
                      type="button"
                      onClick={() => setEditingMeta(false)}
                      className="btn-secondary px-3 py-1.5 text-xs"
                    >
                      Cancel
                    </button>
                    <button type="submit" disabled={savingMeta} className="btn-primary px-4 py-1.5 text-xs">
                      <Save className="h-3.5 w-3.5" />
                      {savingMeta ? "Saving..." : "Save Changes"}
                    </button>
                  </div>
                </form>
              )}

              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                <div className="rounded-2xl border border-slate-200 bg-slate-50/70 p-4">
                  <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">
                    Tasks Progress
                  </p>
                  <p className="mt-1 text-2xl font-bold text-navy-900">
                    {project.completed_task_count}/{project.task_count}
                  </p>
                  <p className="mt-1 text-xs text-slate-500">
                    {project.overdue_task_count > 0
                      ? `${project.overdue_task_count} overdue`
                      : "On track"}
                  </p>
                </div>
                <div className="rounded-2xl border border-slate-200 bg-slate-50/70 p-4">
                  <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">
                    Milestones
                  </p>
                  <p className="mt-1 text-2xl font-bold text-navy-900">
                    {project.completed_milestone_count}/{project.milestone_count}
                  </p>
                  <p className="mt-1 text-xs text-slate-500">Completed checkpoints</p>
                </div>
                <div className="rounded-2xl border border-slate-200 bg-slate-50/70 p-4">
                  <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">
                    Pending Feedback
                  </p>
                  <p className="mt-1 text-2xl font-bold text-navy-900">
                    {project.pending_feedback_count}
                  </p>
                  <p className="mt-1 text-xs text-slate-500">Awaiting review/action</p>
                </div>
                <div className="rounded-2xl border border-slate-200 bg-slate-50/70 p-4">
                  <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">
                    Requirements
                  </p>
                  <p className="mt-1 text-2xl font-bold text-navy-900">
                    {project.requirements.length}
                  </p>
                  <p className="mt-1 text-xs text-slate-500">
                    {project.sources.length} source conversation(s)
                  </p>
                </div>
              </div>

              {project.description && (
                <div className="rounded-2xl border border-slate-200 bg-white p-5">
                  <h3 className="text-xs font-bold uppercase tracking-wider text-slate-400">
                    Project Description
                  </h3>
                  <p className="mt-2 text-sm leading-relaxed text-navy-800">
                    {project.description}
                  </p>
                </div>
              )}

              <div>
                <h3 className="mb-3 text-sm font-bold text-navy-900">Recent Activity</h3>
                <ActivityTimeline events={activity.slice(0, 6)} />
              </div>
            </div>
          )}

          {/* 2. REQUIREMENTS & BRIEF (Preserves ALL existing brief modules) */}
          {activeTab === "requirements" && (
            <div className="space-y-5">
              <div className="flex flex-wrap gap-2 border-b border-slate-100 pb-3">
                {reqSubTabs.map(({ id, label, count, icon: Icon }) => (
                  <button
                    key={id}
                    type="button"
                    onClick={() => setReqSubTab(id)}
                    className={`inline-flex items-center gap-1.5 rounded-xl border px-3 py-1.5 text-xs font-semibold transition-colors ${
                      reqSubTab === id
                        ? "border-brand-600 bg-brand-600 text-white"
                        : "border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
                    }`}
                  >
                    <Icon className="h-3.5 w-3.5" />
                    {label}
                    {typeof count === "number" && (
                      <span className="opacity-80">({count})</span>
                    )}
                  </button>
                ))}
              </div>

              {reqSubTab === "sources" && (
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

              {reqSubTab === "review" && (
                <RequirementReviewPanel
                  projectId={project.id}
                  requirements={project.requirements}
                  onUpdated={loadWorkspace}
                  onError={setError}
                />
              )}

              {reqSubTab === "checklist" && (
                <ChecklistPanel
                  projectId={project.id}
                  onError={setError}
                  onSaved={setBanner}
                />
              )}

              {reqSubTab === "questions" && (
                <ClientQuestionsPanel
                  projectId={project.id}
                  onError={setError}
                  onNotice={setBanner}
                />
              )}

              {reqSubTab === "brief" && (
                <ProjectBriefPanel
                  projectId={project.id}
                  onError={setError}
                  onNotice={setBanner}
                />
              )}

              {reqSubTab === "evidence" &&
                (allEvidence.length === 0 ? (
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
                            className={`font-semibold ${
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
                ))}
            </div>
          )}

          {/* 3. TASKS */}
          {activeTab === "tasks" && (
            <TasksBoardPanel
              tasks={tasks}
              milestones={milestones}
              fixedProjectId={project.id}
              onCreateTask={async (payload) => {
                await api.createProjectTask(project.id, payload);
                setBanner("Task created.");
                await loadWorkspace();
              }}
              onUpdateTask={async (taskId, payload) => {
                await api.updateProjectTask(project.id, taskId, payload);
                await loadWorkspace();
              }}
              onDeleteTask={async (task) => {
                if (!window.confirm(`Delete task "${task.title}"?`)) return;
                await api.deleteProjectTask(project.id, task.id);
                setBanner("Task deleted.");
                await loadWorkspace();
              }}
            />
          )}

          {/* 4. MILESTONES */}
          {activeTab === "milestones" && (
            <MilestonesPanel
              milestones={milestones}
              onCreate={async (payload) => {
                await api.createMilestone(project.id, payload);
                setBanner("Milestone added.");
                await loadWorkspace();
              }}
              onUpdate={async (milestoneId, payload) => {
                await api.updateMilestone(project.id, milestoneId, payload);
                await loadWorkspace();
              }}
              onDelete={async (m) => {
                if (!window.confirm(`Delete milestone "${m.title}"?`)) return;
                await api.deleteMilestone(project.id, m.id);
                setBanner("Milestone deleted.");
                await loadWorkspace();
              }}
            />
          )}

          {/* 5. CLIENT FEEDBACK */}
          {activeTab === "feedback" && (
            <FeedbackPanel
              items={feedbackItems}
              onCreate={async (payload) => {
                await api.createFeedback(project.id, payload);
                setBanner("Client feedback recorded.");
                await loadWorkspace();
              }}
              onUpdate={async (feedbackId, payload) => {
                await api.updateFeedback(project.id, feedbackId, payload);
                await loadWorkspace();
              }}
              onDelete={async (item) => {
                if (!window.confirm("Delete this feedback entry?")) return;
                await api.deleteFeedback(project.id, item.id);
                setBanner("Feedback deleted.");
                await loadWorkspace();
              }}
            />
          )}

          {/* 6. DECISIONS & COMMITMENTS */}
          {activeTab === "commitments" && (
            <CommitmentsPanel
              items={commitments}
              onCreate={async (payload) => {
                await api.createCommitment(project.id, payload);
                setBanner("Entry saved.");
                await loadWorkspace();
              }}
              onUpdate={async (commitmentId, payload) => {
                await api.updateCommitment(project.id, commitmentId, payload);
                await loadWorkspace();
              }}
              onDelete={async (item) => {
                if (!window.confirm(`Delete "${item.title}"?`)) return;
                await api.deleteCommitment(project.id, item.id);
                setBanner("Entry deleted.");
                await loadWorkspace();
              }}
            />
          )}

          {/* 7. DOCUMENTS & LINKS */}
          {activeTab === "links" && (
            <LinksPanel
              links={links}
              onCreate={async (payload) => {
                await api.createProjectLink(project.id, payload);
                setBanner("Link saved.");
                await loadWorkspace();
              }}
              onDelete={async (link) => {
                if (!window.confirm(`Delete link "${link.title}"?`)) return;
                await api.deleteLink(link.id);
                setBanner("Link deleted.");
                await loadWorkspace();
              }}
            />
          )}

          {/* 8. ACTIVITY HISTORY */}
          {activeTab === "activity" && <ActivityTimeline events={activity} />}
        </div>
      </div>
    </div>
  );
}
