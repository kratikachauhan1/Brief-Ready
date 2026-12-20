import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { FolderPlus, MessageSquareText } from "lucide-react";
import { api } from "../api/client";
import ConversationForm from "../components/projects/ConversationForm";
import AlertBanner from "../components/ui/AlertBanner";
import EmptyState from "../components/ui/EmptyState";

export default function ConversationInputPage() {
  const [projects, setProjects] = useState([]);
  const [selectedProjectId, setSelectedProjectId] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [savedInfo, setSavedInfo] = useState(null);

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      setError("");
      try {
        const list = await api.listProjects();
        if (!active) return;
        setProjects(list);
        if (list.length > 0) {
          setSelectedProjectId(String(list[0].id));
        }
      } catch (err) {
        if (active) setError(err.message || "Could not load projects.");
      } finally {
        if (active) setLoading(false);
      }
    }
    load();
    return () => {
      active = false;
    };
  }, []);

  async function handleSaveConversation(payload) {
    if (!selectedProjectId) {
      throw new Error("Please select a project first.");
    }
    setSaving(true);
    setSavedInfo(null);
    try {
      const saved = await api.saveSource(Number(selectedProjectId), payload);
      const targetProject = projects.find(
        (p) => String(p.id) === selectedProjectId
      );
      setSavedInfo({
        projectId: Number(selectedProjectId),
        projectName: targetProject?.name || `Project #${selectedProjectId}`,
        sourceTitle: saved.title,
        analysis: saved.analysis || null,
      });
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div className="surface-card overflow-hidden">
        <div className="border-b border-slate-100 bg-slate-50/60 px-6 py-5 sm:px-8">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-navy-900 text-white shadow-sm">
              <MessageSquareText className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-lg font-bold text-navy-900">
                Manual Conversation Input
              </h2>
              <p className="text-xs text-slate-500">
                Attach client messages, meeting notes, or emails to an existing
                project.
              </p>
            </div>
          </div>
        </div>

        <div className="space-y-6 p-6 sm:p-8">
          {error && (
            <AlertBanner
              variant="error"
              message={error}
              onDismiss={() => setError("")}
            />
          )}

          {savedInfo && (
            <AlertBanner
              variant={
                savedInfo.analysis?.status === "failed" ? "info" : "success"
              }
              title="Conversation saved"
              message={
                <span>
                  Saved <strong>{savedInfo.sourceTitle}</strong> to{" "}
                  <strong>{savedInfo.projectName}</strong>.{" "}
                  {savedInfo.analysis?.message && (
                    <span className="block pt-1">
                      {savedInfo.analysis.message}
                    </span>
                  )}{" "}
                  <Link
                    to={`/projects/${savedInfo.projectId}`}
                    className="font-semibold underline hover:text-emerald-950"
                  >
                    Open project &amp; inspect requirements
                  </Link>
                </span>
              }
              onDismiss={() => setSavedInfo(null)}
            />
          )}

          {loading ? (
            <div className="space-y-3">
              <div className="h-11 animate-pulse rounded-xl bg-slate-100" />
              <div className="h-48 animate-pulse rounded-xl bg-slate-100" />
            </div>
          ) : projects.length === 0 ? (
            <EmptyState
              icon={FolderPlus}
              title="Create a project first"
              description="Conversations must be linked to a project. Create your first project to begin saving source transcripts."
              action={
                <Link to="/projects/new" className="btn-primary">
                  <FolderPlus className="h-4 w-4" />
                  Create New Project
                </Link>
              }
            />
          ) : (
            <>
              <div>
                <label htmlFor="select-project" className="form-label">
                  Target Project <span className="text-rose-500">*</span>
                </label>
                <select
                  id="select-project"
                  value={selectedProjectId}
                  onChange={(e) => {
                    setSelectedProjectId(e.target.value);
                    setSavedInfo(null);
                  }}
                  className="form-input"
                >
                  {projects.map((project) => (
                    <option key={project.id} value={String(project.id)}>
                      {project.name} ({project.project_type})
                    </option>
                  ))}
                </select>
              </div>

              <hr className="border-slate-100" />

              <ConversationForm
                onSubmit={handleSaveConversation}
                submitting={saving}
                submitLabel="Save Conversation to Project"
              />
            </>
          )}
        </div>
      </div>
    </div>
  );
}
