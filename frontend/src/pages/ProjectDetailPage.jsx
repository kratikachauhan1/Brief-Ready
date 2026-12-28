import { useCallback, useEffect, useState } from "react";
import { Link, useLocation, useNavigate, useParams, useSearchParams } from "react-router-dom";
import {
  Activity,
  ArrowLeft,
  ArrowRight,
  Building2,
  Calendar,
  CalendarClock,
  CheckSquare,
  FileAudio,
  FileText,
  Flag,
  GitCompare,
  Handshake,
  HelpCircle,
  LayoutDashboard,
  Link2,
  ListChecks,
  MessageCircle,
  MessageSquareText,
  MessageSquareWarning,
  Plus,
  Quote,
  Save,
  Sparkles,
  Trash2,
  Users,
} from "lucide-react";
import { api } from "../api/client";
import AudioRecordingsPanel from "../components/communication/AudioRecordingsPanel";
import ScopeConflictsPanel from "../components/communication/ScopeConflictsPanel";
import UnifiedTimelinePanel from "../components/communication/UnifiedTimelinePanel";
import WhatsAppImportPanel from "../components/communication/WhatsAppImportPanel";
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
import { notifyProjectsUpdated } from "../utils/events";
import { formatDate, formatDateTime } from "../utils/format";

export default function ProjectDetailPage() {
  const { projectId } = useParams();
  const location = useLocation();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();

  const [project, setProject] = useState(null);
  const [clients, setClients] = useState([]);
  const [tasks, setTasks] = useState([]);
  const [milestones, setMilestones] = useState([]);
  const [feedbackItems, setFeedbackItems] = useState([]);
  const [commitments, setCommitments] = useState([]);
  const [links, setLinks] = useState([]);
  const [activity, setActivity] = useState([]);
  const [intelOverview, setIntelOverview] = useState(null);

  // Single flat section state — honors ?section= query param from Dashboard/Projects links
  const [activeSection, setActiveSection] = useState(
    () => searchParams.get("section") || "overview"
  );

  useEffect(() => {
    const requested = searchParams.get("section");
    if (requested) {
      setActiveSection(requested);
    }
  }, [searchParams]);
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
      api.getIntelligenceOverview(projectId).then(setIntelOverview).catch(() => {});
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
      notifyProjectsUpdated();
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
        setActiveSection("review");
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
        setActiveSection("review");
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
      notifyProjectsUpdated();
      navigate("/projects");
    } catch (err) {
      setError(err.message || "Failed to delete project.");
      setDeleting(false);
    }
  }

  if (loading) {
    return (
      <div className="space-y-4">
        <div className="h-24 animate-pulse rounded-lg bg-zinc-200/60" />
        <div className="h-72 animate-pulse rounded-lg bg-zinc-200/60" />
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
          <Link to="/projects" className="btn-primary text-xs">
            <ArrowLeft className="h-3.5 w-3.5" />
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
  const openQuestionsCount = (project.questions || []).filter((q) => q.status === "open").length;
  const conflictCount = project.requirements.filter((r) => r.has_conflict && !r.conflict_resolved).length;
  const missingCount = project.requirements.filter((r) => r.is_missing_info).length;

  // Flat single-level navigation grouped logically — zero nested sub-tabs, zero horizontal clipping
  const sectionGroups = [
    {
      label: "Core Workflow",
      items: [
        { id: "overview", label: "Overview", icon: LayoutDashboard },
        {
          id: "review",
          label: "Requirement Review",
          count: project.requirements.length,
          alert: conflictCount > 0,
          icon: CheckSquare,
        },
        {
          id: "questions",
          label: "Client Questions",
          count: project.questions?.length || 0,
          icon: HelpCircle,
        },
        { id: "checklist", label: "Checklist", icon: ListChecks },
        { id: "brief", label: "Project Brief & PDF", icon: FileText },
      ],
    },
    {
      label: "Communication",
      items: [
        {
          id: "timeline",
          label: "Unified Timeline",
          count: intelOverview?.total_communications ?? project.sources.length,
          icon: MessageSquareText,
        },
        {
          id: "audio",
          label: "Audio Recordings",
          count: intelOverview?.audio_count ?? 0,
          icon: FileAudio,
        },
        {
          id: "whatsapp",
          label: "WhatsApp Import",
          count: intelOverview?.whatsapp_count ?? 0,
          icon: MessageCircle,
        },
        {
          id: "scope_conflicts",
          label: "Scope & Conflicts",
          count:
            (intelOverview?.pending_scope_changes ?? 0) +
            (intelOverview?.pending_conflicts ?? 0),
          alert:
            (intelOverview?.pending_scope_changes ?? 0) +
              (intelOverview?.pending_conflicts ?? 0) >
            0,
          icon: GitCompare,
        },
      ],
    },
    {
      label: "Conversations",
      items: [
        { id: "sources", label: "Sources", count: project.sources.length, icon: MessageSquareText },
        { id: "evidence", label: "Evidence", count: allEvidence.length, icon: Quote },
      ],
    },
    {
      label: "Delivery",
      items: [
        { id: "tasks", label: "Tasks", count: tasks.length, icon: CheckSquare },
        { id: "milestones", label: "Milestones", count: milestones.length, icon: Flag },
        { id: "feedback", label: "Client Feedback", count: feedbackItems.length, icon: MessageSquareWarning },
        { id: "commitments", label: "Decisions", count: commitments.length, icon: Handshake },
        { id: "links", label: "Docs & Links", count: links.length, icon: Link2 },
        { id: "activity", label: "Activity", count: activity.length, icon: Activity },
      ],
    },
  ];

  const flatItems = sectionGroups.flatMap((g) => g.items);

  return (
    <div className="space-y-5">
      {/* Top breadcrumb + actions */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link
          to="/projects"
          className="inline-flex items-center gap-1.5 text-xs font-medium text-zinc-500 hover:text-navy-900"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Back to Projects
        </Link>

        <div className="flex gap-2">
          <button
            type="button"
            onClick={() => {
              setActiveSection("overview");
              setEditingMeta((prev) => !prev);
            }}
            className="btn-secondary px-3 py-1.5 text-xs"
          >
            {editingMeta ? "Close Edit" : "Edit Project"}
          </button>
          <button
            type="button"
            onClick={handleDeleteProject}
            disabled={deleting}
            className="inline-flex items-center gap-1.5 rounded-md border border-rose-200 bg-white px-3 py-1.5 text-xs font-medium text-rose-600 transition-colors hover:bg-rose-50 disabled:opacity-50"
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

      {/* Project Header Card */}
      <div className="surface-card p-5">
        <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-xl font-semibold tracking-tight text-navy-900">
                {project.name}
              </h2>
              <StatusBadge status={project.status} />
              <span className={`rounded-md border px-2 py-0.5 text-[11px] font-medium ${prMeta.classes}`}>
                {prMeta.label} Priority
              </span>
            </div>

            <div className="mt-1.5 flex flex-wrap items-center gap-x-3.5 gap-y-1 text-xs text-zinc-500">
              <span className="font-medium text-brand-700">{project.project_type}</span>
              {project.client_id ? (
                <Link
                  to={`/clients/${project.client_id}`}
                  className="inline-flex items-center gap-1 font-medium text-zinc-700 hover:text-brand-700"
                >
                  <Building2 className="h-3.5 w-3.5 text-zinc-400" />
                  {project.client_name}
                </Link>
              ) : (
                <span className="text-zinc-400">No client linked</span>
              )}
              {project.target_end_date && (
                <span className="inline-flex items-center gap-1 tabular-nums">
                  <Calendar className="h-3.5 w-3.5 text-zinc-400" />
                  Target: {formatDate(project.target_end_date)}
                </span>
              )}
              {project.budget !== null && project.budget !== undefined && (
                <span className="font-medium tabular-nums text-zinc-700">
                  {project.currency} {Number(project.budget).toLocaleString()}
                </span>
              )}
            </div>
          </div>

          <div className="flex shrink-0 flex-wrap gap-2">
            <button
              type="button"
              onClick={() => setScheduleOpen(true)}
              className="btn-secondary px-3 py-1.5 text-xs"
            >
              <CalendarClock className="h-3.5 w-3.5 text-zinc-500" />
              Schedule Meeting
            </button>
            <button
              type="button"
              onClick={() => {
                setActiveSection("sources");
                setShowAddForm(true);
              }}
              className="btn-primary px-3 py-1.5 text-xs"
            >
              <Plus className="h-3.5 w-3.5" />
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

      {/* Mobile wrapping pills (no horizontal scrollbar!) */}
      <div className="flex flex-wrap gap-1.5 lg:hidden">
        {flatItems.map(({ id, label, count, icon: Icon }) => {
          const active = activeSection === id;
          return (
            <button
              key={id}
              type="button"
              onClick={() => setActiveSection(id)}
              className={`inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1.5 text-xs font-medium transition-colors ${
                active
                  ? "border-navy-900 bg-navy-900 text-white"
                  : "border-zinc-200 bg-white text-zinc-600 hover:bg-zinc-50"
              }`}
            >
              <Icon className="h-3.5 w-3.5" />
              {label}
              {typeof count === "number" && (
                <span className={active ? "text-zinc-300" : "text-zinc-400"}>{count}</span>
              )}
            </button>
          );
        })}
      </div>

      {/* Desktop 2-column layout: clean vertical section rail + main workspace content */}
      <div className="flex flex-col gap-5 lg:flex-row lg:items-start">
        <aside className="hidden w-52 shrink-0 lg:block">
          <div className="surface-card sticky top-6 p-2">
            {sectionGroups.map((group, gIdx) => (
              <div key={group.label} className={gIdx > 0 ? "mt-3 border-t border-zinc-100 pt-3" : ""}>
                <p className="mb-1 px-2.5 text-[10px] font-semibold uppercase tracking-wider text-zinc-400">
                  {group.label}
                </p>
                <div className="space-y-0.5">
                  {group.items.map(({ id, label, count, alert, icon: Icon }) => {
                    const active = activeSection === id;
                    return (
                      <button
                        key={id}
                        type="button"
                        onClick={() => setActiveSection(id)}
                        className={`flex w-full items-center justify-between gap-2 rounded-md px-2.5 py-1.5 text-left text-[12.5px] font-medium transition-colors ${
                          active
                            ? "bg-zinc-100 text-navy-900"
                            : "text-zinc-600 hover:bg-zinc-50 hover:text-navy-900"
                        }`}
                      >
                        <span className="flex min-w-0 items-center gap-2">
                          <Icon
                            className={`h-3.5 w-3.5 shrink-0 ${
                              active ? "text-brand-600" : "text-zinc-400"
                            }`}
                          />
                          <span className="truncate">{label}</span>
                        </span>
                        {typeof count === "number" && (
                          <span
                            className={`shrink-0 rounded px-1.5 py-0.5 text-[10px] font-medium tabular-nums ${
                              alert
                                ? "bg-rose-50 text-rose-700"
                                : active
                                ? "bg-white text-zinc-700"
                                : "text-zinc-400"
                            }`}
                          >
                            {count}
                          </span>
                        )}
                      </button>
                    );
                  })}
                </div>
              </div>
            ))}
          </div>
        </aside>

        {/* Active Section Body */}
        <div className="surface-card min-w-0 flex-1 p-5 sm:p-6">
          <div key={activeSection} className="animate-fade-up">
          {/* OVERVIEW */}
          {activeSection === "overview" && (
            <div className="space-y-6">
              {editingMeta && (
                <form
                  onSubmit={handleSaveMeta}
                  className="grid gap-3 rounded-lg border border-zinc-200 bg-zinc-50/70 p-4 sm:grid-cols-2 lg:grid-cols-4"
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
                      onChange={(e) => setMetaForm({ ...metaForm, target_end_date: e.target.value })}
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
                      onChange={(e) => setMetaForm({ ...metaForm, description: e.target.value })}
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
                    <button type="submit" disabled={savingMeta} className="btn-primary px-3.5 py-1.5 text-xs">
                      <Save className="h-3.5 w-3.5" />
                      {savingMeta ? "Saving..." : "Save Changes"}
                    </button>
                  </div>
                </form>
              )}

              {/* Direct 1-click Freelancer Tool Cards */}
              <div>
                <h3 className="mb-2.5 text-xs font-semibold uppercase tracking-wider text-zinc-400">
                  Core Freelancer Tools
                </h3>
                <div className="grid gap-3 sm:grid-cols-3">
                  <button
                    type="button"
                    onClick={() => setActiveSection("review")}
                    className="group rounded-lg border border-zinc-200 bg-white p-4 text-left transition-colors hover:border-zinc-300 hover:bg-zinc-50/70"
                  >
                    <div className="flex items-center justify-between">
                      <CheckSquare className="h-4 w-4 text-brand-600" />
                      <ArrowRight className="h-3.5 w-3.5 text-zinc-300 transition-transform group-hover:translate-x-0.5 group-hover:text-zinc-600" />
                    </div>
                    <p className="mt-2.5 text-sm font-semibold text-navy-900">
                      Requirement Review
                    </p>
                    <p className="mt-0.5 text-xs text-zinc-500">
                      {project.requirements.length} total
                      {conflictCount > 0 ? ` · ${conflictCount} conflict` : ""}
                      {missingCount > 0 ? ` · ${missingCount} missing` : ""}
                    </p>
                  </button>

                  <button
                    type="button"
                    onClick={() => setActiveSection("questions")}
                    className="group rounded-lg border border-zinc-200 bg-white p-4 text-left transition-colors hover:border-zinc-300 hover:bg-zinc-50/70"
                  >
                    <div className="flex items-center justify-between">
                      <HelpCircle className="h-4 w-4 text-brand-600" />
                      <ArrowRight className="h-3.5 w-3.5 text-zinc-300 transition-transform group-hover:translate-x-0.5 group-hover:text-zinc-600" />
                    </div>
                    <p className="mt-2.5 text-sm font-semibold text-navy-900">
                      Questions for Client
                    </p>
                    <p className="mt-0.5 text-xs text-zinc-500">
                      {openQuestionsCount} open · {project.questions?.length || 0} total
                    </p>
                  </button>

                  <button
                    type="button"
                    onClick={() => setActiveSection("checklist")}
                    className="group rounded-lg border border-zinc-200 bg-white p-4 text-left transition-colors hover:border-zinc-300 hover:bg-zinc-50/70"
                  >
                    <div className="flex items-center justify-between">
                      <ListChecks className="h-4 w-4 text-brand-600" />
                      <ArrowRight className="h-3.5 w-3.5 text-zinc-300 transition-transform group-hover:translate-x-0.5 group-hover:text-zinc-600" />
                    </div>
                    <p className="mt-2.5 text-sm font-semibold text-navy-900">
                      Scope Checklist
                    </p>
                    <p className="mt-0.5 text-xs text-zinc-500">
                      Track discovery &amp; handoff readiness
                    </p>
                  </button>
                </div>
              </div>

              {/* Project Summary Metrics */}
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                <div className="rounded-lg border border-zinc-200 bg-zinc-50/50 p-3.5">
                  <p className="text-[11px] font-medium text-zinc-500">Tasks Progress</p>
                  <p className="mt-1 text-xl font-semibold tabular-nums text-navy-900">
                    {project.completed_task_count}/{project.task_count}
                  </p>
                  <p className="mt-0.5 text-[11px] text-zinc-400">
                    {project.overdue_task_count > 0 ? `${project.overdue_task_count} overdue` : "On track"}
                  </p>
                </div>
                <div className="rounded-lg border border-zinc-200 bg-zinc-50/50 p-3.5">
                  <p className="text-[11px] font-medium text-zinc-500">Milestones</p>
                  <p className="mt-1 text-xl font-semibold tabular-nums text-navy-900">
                    {project.completed_milestone_count}/{project.milestone_count}
                  </p>
                  <p className="mt-0.5 text-[11px] text-zinc-400">Completed checkpoints</p>
                </div>
                <div className="rounded-lg border border-zinc-200 bg-zinc-50/50 p-3.5">
                  <p className="text-[11px] font-medium text-zinc-500">Pending Feedback</p>
                  <p className="mt-1 text-xl font-semibold tabular-nums text-navy-900">
                    {project.pending_feedback_count}
                  </p>
                  <p className="mt-0.5 text-[11px] text-zinc-400">Awaiting review</p>
                </div>
                <div className="rounded-lg border border-zinc-200 bg-zinc-50/50 p-3.5">
                  <p className="text-[11px] font-medium text-zinc-500">Sources</p>
                  <p className="mt-1 text-xl font-semibold tabular-nums text-navy-900">
                    {project.sources.length}
                  </p>
                  <p className="mt-0.5 text-[11px] text-zinc-400">Saved conversations</p>
                </div>
              </div>

              {project.description && (
                <div className="rounded-lg border border-zinc-200 bg-white p-4">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
                    Project Description
                  </h3>
                  <p className="mt-1.5 text-sm leading-relaxed text-zinc-700">
                    {project.description}
                  </p>
                </div>
              )}

              <div>
                <h3 className="mb-2.5 text-sm font-semibold text-navy-900">Recent Activity</h3>
                <ActivityTimeline events={activity.slice(0, 6)} />
              </div>
            </div>
          )}

          {/* REQUIREMENT REVIEW (Direct top-level!) */}
          {activeSection === "review" && (
            <RequirementReviewPanel
              projectId={project.id}
              requirements={project.requirements}
              onUpdated={loadWorkspace}
              onError={setError}
            />
          )}

          {/* CLIENT QUESTIONS (Direct top-level!) */}
          {activeSection === "questions" && (
            <ClientQuestionsPanel
              projectId={project.id}
              onError={setError}
              onNotice={setBanner}
            />
          )}

          {/* CHECKLIST (Direct top-level!) */}
          {activeSection === "checklist" && (
            <ChecklistPanel
              projectId={project.id}
              onError={setError}
              onSaved={setBanner}
            />
          )}

          {/* PROJECT BRIEF & PDF (Direct top-level!) */}
          {activeSection === "brief" && (
            <ProjectBriefPanel
              projectId={project.id}
              onError={setError}
              onNotice={setBanner}
            />
          )}

          {/* ROUND 3: UNIFIED COMMUNICATION TIMELINE */}
          {activeSection === "timeline" && (
            <UnifiedTimelinePanel
              projectId={project.id}
              onJumpSection={(sec) => setActiveSection(sec)}
            />
          )}

          {/* ROUND 3: AUDIO RECORDING UPLOAD & INTELLIGENCE */}
          {activeSection === "audio" && (
            <AudioRecordingsPanel
              projectId={project.id}
              onDataChanged={loadWorkspace}
            />
          )}

          {/* ROUND 3: WHATSAPP CHAT IMPORT & INTELLIGENCE */}
          {activeSection === "whatsapp" && (
            <WhatsAppImportPanel
              projectId={project.id}
              onDataChanged={loadWorkspace}
            />
          )}

          {/* ROUND 3: SCOPE CHANGE & CONFLICT DETECTION + AUDIT TRAIL */}
          {activeSection === "scope_conflicts" && (
            <ScopeConflictsPanel
              projectId={project.id}
              onDataChanged={loadWorkspace}
            />
          )}

          {/* SOURCES */}
          {activeSection === "sources" && (
            <div className="space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h3 className="text-sm font-semibold text-navy-900">
                    Saved Conversations &amp; Transcripts ({project.sources.length})
                  </h3>
                  <p className="text-xs text-zinc-500">
                    Run AI extraction on any transcript to populate Requirement Review.
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => setShowAddForm((prev) => !prev)}
                  className="btn-secondary px-3 py-1.5 text-xs"
                >
                  <Plus className="h-3.5 w-3.5" />
                  {showAddForm ? "Cancel" : "Add Conversation"}
                </button>
              </div>

              {showAddForm && (
                <div className="rounded-lg border border-zinc-200 bg-zinc-50/70 p-4">
                  <h4 className="mb-3 text-sm font-semibold text-navy-900">
                    Add New Client Conversation
                  </h4>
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
                  description="Paste client emails, discovery notes, or record a meeting to extract requirements."
                  action={
                    <button
                      type="button"
                      onClick={() => setShowAddForm(true)}
                      className="btn-primary text-xs"
                    >
                      <Plus className="h-3.5 w-3.5" />
                      Add First Conversation
                    </button>
                  }
                />
              ) : (
                <div className="space-y-3">
                  {project.sources.map((source) => (
                    <article
                      key={source.id}
                      className="rounded-lg border border-zinc-200 bg-white p-4"
                    >
                      <div className="flex flex-wrap items-start justify-between gap-3">
                        <div>
                          <h4 className="text-sm font-semibold text-navy-900">
                            {source.title}
                          </h4>
                          <div className="mt-1 flex flex-wrap items-center gap-2.5 text-xs text-zinc-500">
                            <span className="rounded border border-zinc-200 bg-zinc-50 px-2 py-0.5 font-medium text-zinc-700">
                              {getSourceTypeLabel(source.source_type)}
                            </span>
                            {source.participants && (
                              <span className="inline-flex items-center gap-1">
                                <Users className="h-3 w-3" />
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

                      <div className="mt-3 max-h-72 overflow-y-auto whitespace-pre-wrap rounded-md border border-zinc-100 bg-zinc-50 p-3 text-xs leading-relaxed text-zinc-700">
                        {source.raw_content}
                      </div>
                    </article>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* EVIDENCE */}
          {activeSection === "evidence" &&
            (allEvidence.length === 0 ? (
              <EmptyState
                icon={Quote}
                title="No evidence references linked yet"
                description="Evidence references appear here after AI extraction verifies quotations against your saved sources."
              />
            ) : (
              <div className="space-y-3">
                {allEvidence.map((ev) => (
                  <div
                    key={ev.id}
                    className="rounded-lg border border-zinc-200 bg-white p-4"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                      <div className="flex items-center gap-2">
                        <span className="rounded bg-navy-900 px-1.5 py-0.5 font-mono text-[11px] font-medium text-white">
                          {ev.requirementCode}
                        </span>
                        <span className="font-medium text-navy-900">
                          {ev.requirementTitle}
                        </span>
                      </div>
                      <span
                        className={`font-medium ${
                          ev.is_verified ? "text-emerald-700" : "text-amber-700"
                        }`}
                      >
                        {ev.is_verified ? "Verified in source" : "Unverified"}
                      </span>
                    </div>
                    <blockquote className="mt-2 border-l-2 border-zinc-300 pl-3 text-xs italic text-zinc-700">
                      &ldquo;{ev.excerpt}&rdquo;
                    </blockquote>
                    {(ev.speaker || ev.timestamp_label) && (
                      <p className="mt-1.5 text-[11px] text-zinc-400">
                        {ev.speaker || "Unknown speaker"}
                        {ev.timestamp_label ? ` · ${ev.timestamp_label}` : ""}
                      </p>
                    )}
                  </div>
                ))}
              </div>
            ))}

          {/* TASKS */}
          {activeSection === "tasks" && (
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

          {/* MILESTONES */}
          {activeSection === "milestones" && (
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

          {/* CLIENT FEEDBACK */}
          {activeSection === "feedback" && (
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

          {/* DECISIONS & COMMITMENTS */}
          {activeSection === "commitments" && (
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

          {/* DOCS & LINKS */}
          {activeSection === "links" && (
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

          {/* ACTIVITY */}
          {activeSection === "activity" && <ActivityTimeline events={activity} />}
          </div>
        </div>
      </div>
    </div>
  );
}
