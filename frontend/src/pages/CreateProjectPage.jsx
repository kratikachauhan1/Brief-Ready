import { useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { ArrowLeft, FolderPlus, Save } from "lucide-react";
import { api } from "../api/client";
import { notifyProjectsUpdated } from "../utils/events";
import AlertBanner from "../components/ui/AlertBanner";
import {
  PRIORITIES,
  PRIORITY_META,
  PROJECT_STATUSES,
  PROJECT_STATUS_META,
  PROJECT_TYPES,
  SOURCE_TYPES,
} from "../constants/projectTypes";

export default function CreateProjectPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();

  const [clients, setClients] = useState([]);
  const [name, setName] = useState("");
  const [clientId, setClientId] = useState(searchParams.get("client_id") || "");
  const [projectType, setProjectType] = useState(PROJECT_TYPES[0]);
  const [status, setStatus] = useState("planning");
  const [priority, setPriority] = useState("medium");
  const [startDate, setStartDate] = useState("");
  const [targetEndDate, setTargetEndDate] = useState("");
  const [budget, setBudget] = useState("");
  const [currency, setCurrency] = useState("USD");
  const [description, setDescription] = useState("");
  const [conversationTitle, setConversationTitle] = useState("");
  const [sourceType, setSourceType] = useState("manual_conversation");
  const [participants, setParticipants] = useState("");
  const [conversation, setConversation] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .listClients()
      .then((data) => setClients(data || []))
      .catch(() => {
        // Client selection is optional.
      });
  }, []);

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");

    if (!name.trim()) {
      setError("Project name is required.");
      return;
    }

    setSubmitting(true);
    try {
      const created = await api.createProject({
        name: name.trim(),
        project_type: projectType,
        client_id: clientId ? Number(clientId) : null,
        status,
        priority,
        start_date: startDate || null,
        target_end_date: targetEndDate || null,
        budget: budget ? Number(budget) : null,
        currency: currency || "USD",
        description: description.trim() || null,
        initial_conversation: conversation.trim() || null,
        conversation_title: conversationTitle.trim() || null,
        source_type: sourceType,
        participants: participants.trim() || null,
      });

      let banner = "Project created successfully.";
      if (conversation.trim().length > 0 && created.latest_analysis?.message) {
        banner = `Project saved. ${created.latest_analysis.message}`;
      }

      notifyProjectsUpdated();
      navigate(`/projects/${created.id}`, {
        state: { banner },
      });
    } catch (err) {
      setError(err.message || "Failed to save project. Please try again.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div className="flex items-center justify-between gap-4">
        <Link
          to="/projects"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-navy-900"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Projects
        </Link>
      </div>

      <div className="surface-card overflow-hidden">
        <div className="border-b border-slate-100 bg-slate-50/60 px-6 py-5 sm:px-8">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-brand-600 text-white shadow-sm">
              <FolderPlus className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-lg font-bold text-navy-900">
                Create New Project
              </h2>
              <p className="text-xs text-slate-500">
                Associate a client, define dates and priority, and optionally attach an initial conversation.
              </p>
            </div>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="space-y-6 p-6 sm:p-8">
          {error && (
            <AlertBanner
              variant="error"
              title="Could not create project"
              message={error}
              onDismiss={() => setError("")}
            />
          )}

          <div className="space-y-4">
            <h3 className="text-sm font-bold uppercase tracking-wider text-navy-500">
              1. Project Details
            </h3>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              <div className="sm:col-span-2">
                <label htmlFor="project-name" className="form-label">
                  Project Name <span className="text-rose-500">*</span>
                </label>
                <input
                  id="project-name"
                  type="text"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="e.g., Northstar Website Redesign"
                  className="form-input"
                  maxLength={200}
                  required
                />
              </div>

              <div>
                <label htmlFor="project-client" className="form-label">
                  Client
                </label>
                <select
                  id="project-client"
                  value={clientId}
                  onChange={(e) => setClientId(e.target.value)}
                  className="form-input"
                >
                  <option value="">No client assigned</option>
                  {clients.map((c) => (
                    <option key={c.id} value={String(c.id)}>
                      {c.name}
                      {c.company_name ? ` (${c.company_name})` : ""}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label htmlFor="project-type" className="form-label">
                  Category <span className="text-rose-500">*</span>
                </label>
                <select
                  id="project-type"
                  value={projectType}
                  onChange={(e) => setProjectType(e.target.value)}
                  className="form-input"
                >
                  {PROJECT_TYPES.map((type) => (
                    <option key={type} value={type}>
                      {type}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label htmlFor="project-status" className="form-label">
                  Status
                </label>
                <select
                  id="project-status"
                  value={status}
                  onChange={(e) => setStatus(e.target.value)}
                  className="form-input"
                >
                  {PROJECT_STATUSES.map((s) => (
                    <option key={s} value={s}>
                      {PROJECT_STATUS_META[s].label}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label htmlFor="project-priority" className="form-label">
                  Priority
                </label>
                <select
                  id="project-priority"
                  value={priority}
                  onChange={(e) => setPriority(e.target.value)}
                  className="form-input"
                >
                  {PRIORITIES.map((p) => (
                    <option key={p} value={p}>
                      {PRIORITY_META[p].label}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label htmlFor="project-start" className="form-label">
                  Start Date
                </label>
                <input
                  id="project-start"
                  type="date"
                  value={startDate}
                  onChange={(e) => setStartDate(e.target.value)}
                  className="form-input"
                />
              </div>

              <div>
                <label htmlFor="project-end" className="form-label">
                  Target Completion Date
                </label>
                <input
                  id="project-end"
                  type="date"
                  value={targetEndDate}
                  onChange={(e) => setTargetEndDate(e.target.value)}
                  className="form-input"
                />
              </div>

              <div className="grid grid-cols-3 gap-2">
                <div className="col-span-2">
                  <label htmlFor="project-budget" className="form-label">
                    Budget (optional)
                  </label>
                  <input
                    id="project-budget"
                    type="number"
                    min="0"
                    step="0.01"
                    value={budget}
                    onChange={(e) => setBudget(e.target.value)}
                    placeholder="0.00"
                    className="form-input"
                  />
                </div>
                <div>
                  <label htmlFor="project-currency" className="form-label">
                    Currency
                  </label>
                  <select
                    id="project-currency"
                    value={currency}
                    onChange={(e) => setCurrency(e.target.value)}
                    className="form-input"
                  >
                    <option value="USD">USD</option>
                    <option value="INR">INR</option>
                    <option value="EUR">EUR</option>
                    <option value="GBP">GBP</option>
                  </select>
                </div>
              </div>
            </div>

            <div>
              <label htmlFor="project-description" className="form-label">
                Project Description{" "}
                <span className="font-normal text-slate-400">(optional)</span>
              </label>
              <textarea
                id="project-description"
                rows={2}
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="Goals, deliverables, and key engagement context..."
                className="form-input resize-y"
                maxLength={2000}
              />
            </div>
          </div>

          <hr className="border-slate-100" />

          <div className="space-y-4">
            <h3 className="text-sm font-bold uppercase tracking-wider text-navy-500">
              2. Initial Client Conversation{" "}
              <span className="text-xs font-normal normal-case text-slate-400">
                (optional — saved as a source record)
              </span>
            </h3>

            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label htmlFor="conv-title" className="form-label">
                  Conversation Title
                </label>
                <input
                  id="conv-title"
                  type="text"
                  value={conversationTitle}
                  onChange={(e) => setConversationTitle(e.target.value)}
                  placeholder="e.g., Kickoff Call Transcript"
                  className="form-input"
                  maxLength={200}
                />
              </div>

              <div>
                <label htmlFor="conv-source-type" className="form-label">
                  Source Type
                </label>
                <select
                  id="conv-source-type"
                  value={sourceType}
                  onChange={(e) => setSourceType(e.target.value)}
                  className="form-input"
                >
                  {SOURCE_TYPES.map((item) => (
                    <option key={item.value} value={item.value}>
                      {item.label}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div>
              <label htmlFor="conv-participants" className="form-label">
                Participants{" "}
                <span className="font-normal text-slate-400">(optional)</span>
              </label>
              <input
                id="conv-participants"
                type="text"
                value={participants}
                onChange={(e) => setParticipants(e.target.value)}
                placeholder="e.g., Priya (Client), Sam (Lead Designer)"
                className="form-input"
                maxLength={500}
              />
            </div>

            <div>
              <div className="mb-1.5 flex items-center justify-between">
                <label htmlFor="conv-text" className="form-label mb-0">
                  Paste Client Conversation
                </label>
                <span className="text-xs text-slate-400">
                  {conversation.length.toLocaleString()} characters
                </span>
              </div>
              <textarea
                id="conv-text"
                rows={6}
                value={conversation}
                onChange={(e) => setConversation(e.target.value)}
                placeholder="Paste meeting notes, email threads, or discovery call transcripts here..."
                className="form-input resize-y leading-relaxed"
              />
            </div>
          </div>

          <div className="flex flex-col-reverse gap-3 border-t border-slate-100 pt-5 sm:flex-row sm:justify-end">
            <Link to="/projects" className="btn-secondary">
              Cancel
            </Link>
            <button type="submit" disabled={submitting} className="btn-primary">
              <Save className="h-4 w-4" />
              {submitting ? "Saving Project..." : "Save Project"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
