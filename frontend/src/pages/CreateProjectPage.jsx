import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ArrowLeft, FolderPlus, Save } from "lucide-react";
import { api } from "../api/client";
import AlertBanner from "../components/ui/AlertBanner";
import { PROJECT_TYPES, SOURCE_TYPES } from "../constants/projectTypes";

export default function CreateProjectPage() {
  const navigate = useNavigate();

  const [name, setName] = useState("");
  const [projectType, setProjectType] = useState(PROJECT_TYPES[0]);
  const [description, setDescription] = useState("");
  const [conversationTitle, setConversationTitle] = useState("");
  const [sourceType, setSourceType] = useState("manual_conversation");
  const [participants, setParticipants] = useState("");
  const [conversation, setConversation] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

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
        description: description.trim() || null,
        initial_conversation: conversation.trim() || null,
        conversation_title: conversationTitle.trim() || null,
        source_type: sourceType,
        participants: participants.trim() || null,
      });

      let banner = "Project created successfully.";
      if (conversation.trim().length > 0) {
        if (created.latest_analysis?.status === "completed") {
          banner = `Project saved. ${created.latest_analysis.message}`;
        } else if (created.latest_analysis?.status === "skipped") {
          banner = `Project & conversation saved. ${created.latest_analysis.message}`;
        } else if (created.latest_analysis?.status === "failed") {
          banner = `Project & conversation saved, but AI extraction failed: ${created.latest_analysis.message}`;
        } else {
          banner = "Project and initial client conversation saved successfully.";
        }
      }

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
          to="/"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-navy-900"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Dashboard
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
                Save project details and optionally attach your first client
                conversation.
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

          {/* Section 1: Project details */}
          <div className="space-y-4">
            <h3 className="text-sm font-bold uppercase tracking-wider text-navy-500">
              1. Project Details
            </h3>
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label htmlFor="project-name" className="form-label">
                  Project Name <span className="text-rose-500">*</span>
                </label>
                <input
                  id="project-name"
                  type="text"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="e.g., Northstar Client Portal"
                  className="form-input"
                  maxLength={200}
                  required
                />
              </div>

              <div>
                <label htmlFor="project-type" className="form-label">
                  Project Type <span className="text-rose-500">*</span>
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
            </div>

            <div>
              <label htmlFor="project-description" className="form-label">
                Brief Summary{" "}
                <span className="font-normal text-slate-400">(optional)</span>
              </label>
              <textarea
                id="project-description"
                rows={2}
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="Short context about the client goal or engagement scope..."
                className="form-input resize-y"
                maxLength={2000}
              />
            </div>
          </div>

          <hr className="border-slate-100" />

          {/* Section 2: Initial conversation */}
          <div className="space-y-4">
            <div>
              <h3 className="text-sm font-bold uppercase tracking-wider text-navy-500">
                2. Initial Client Conversation{" "}
                <span className="text-xs font-normal normal-case text-slate-400">
                  (optional — saved as a source record)
                </span>
              </h3>
            </div>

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
                placeholder="e.g., Priya (Client Stakeholder), Sam (Product Lead)"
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
                rows={8}
                value={conversation}
                onChange={(e) => setConversation(e.target.value)}
                placeholder="Paste meeting notes, email threads, chat logs, or discovery call transcripts here. BriefReady stores the raw source text accurately without generating mock AI output."
                className="form-input resize-y leading-relaxed"
              />
            </div>
          </div>

          <div className="flex flex-col-reverse gap-3 border-t border-slate-100 pt-5 sm:flex-row sm:justify-end">
            <Link to="/" className="btn-secondary">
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
