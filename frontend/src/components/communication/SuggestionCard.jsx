import { useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Edit3,
  Link2,
  Save,
  X,
  XCircle,
} from "lucide-react";
import { api } from "../../api/client";

export const SUGGESTION_TYPE_META = {
  requirement: { label: "Requirement", classes: "bg-brand-50 text-brand-700 border-brand-200", target: "Requirement" },
  decision: { label: "Decision", classes: "bg-indigo-50 text-indigo-700 border-indigo-200", target: "Decision" },
  instruction: { label: "Instruction", classes: "bg-sky-50 text-sky-700 border-sky-200", target: "Requirement" },
  deliverable: { label: "Deliverable", classes: "bg-cyan-50 text-cyan-700 border-cyan-200", target: "Task" },
  action_item: { label: "Task", classes: "bg-amber-50 text-amber-800 border-amber-200", target: "Task" },
  commitment: { label: "Commitment", classes: "bg-purple-50 text-purple-700 border-purple-200", target: "Commitment" },
  client_promise: { label: "Client Promise", classes: "bg-orange-50 text-orange-800 border-orange-200", target: "Commitment" },
  freelancer_promise: { label: "Freelancer Promise", classes: "bg-teal-50 text-teal-800 border-teal-200", target: "Commitment" },
  deadline: { label: "Deadline", classes: "bg-rose-50 text-rose-700 border-rose-200", target: "Task" },
  scope_change: { label: "Scope Change", classes: "bg-rose-50 text-rose-800 border-rose-300", target: "Requirement" },
  unresolved_question: { label: "Open Question", classes: "bg-zinc-100 text-zinc-700 border-zinc-300", target: "Question" },
};

const CLASSIFICATION_META = {
  confirmed_decision: { label: "Confirmed Decision", classes: "bg-emerald-50 text-emerald-700 border-emerald-200" },
  instruction: { label: "Direct Instruction", classes: "bg-sky-50 text-sky-700 border-sky-200" },
  suggestion: { label: "Suggestion Only", classes: "bg-amber-50 text-amber-800 border-amber-200" },
  discussion: { label: "Discussion", classes: "bg-zinc-100 text-zinc-600 border-zinc-200" },
};

const TASK_LIKE_TYPES = new Set(["action_item", "deliverable", "deadline"]);

export default function SuggestionCard({ suggestion, projectId, onChanged, onError, onNotice }) {
  const [editing, setEditing] = useState(false);
  const [busy, setBusy] = useState(false);
  const [similarTasks, setSimilarTasks] = useState(null);

  const [title, setTitle] = useState(suggestion.title);
  const [description, setDescription] = useState(suggestion.description);
  const [stype, setStype] = useState(suggestion.suggestion_type);
  const [dueText, setDueText] = useState(suggestion.due_date_text || "");
  const [classification, setClassification] = useState(suggestion.classification || "unspecified");

  const meta = SUGGESTION_TYPE_META[suggestion.suggestion_type] || SUGGESTION_TYPE_META.action_item;
  const clsMeta = CLASSIFICATION_META[suggestion.classification];
  const isPending = suggestion.approval_status === "pending";

  async function handleSaveEdit(e) {
    e.preventDefault();
    setBusy(true);
    try {
      await api.editSuggestion(suggestion.id, {
        title: title.trim(),
        description: description.trim(),
        suggestion_type: stype,
        due_date_text: dueText.trim() || null,
        classification,
      });
      setEditing(false);
      if (onNotice) onNotice("Suggestion updated (still pending approval).");
      if (onChanged) await onChanged();
    } catch (err) {
      if (onError) onError(err.message || "Could not update suggestion.");
    } finally {
      setBusy(false);
    }
  }

  async function handleApproveClick() {
    setBusy(true);
    try {
      // Duplicate task check before creating a new task
      if (TASK_LIKE_TYPES.has(suggestion.suggestion_type) && !similarTasks && projectId) {
        const matches = await api.checkSimilarTasks(projectId, suggestion.title, suggestion.description).catch(() => []);
        if (matches && matches.length > 0) {
          setSimilarTasks(matches);
          setBusy(false);
          return;
        }
      }
      const res = await api.approveSuggestion(suggestion.id, { allow_duplicate: true });
      setSimilarTasks(null);
      if (onNotice) onNotice(res.message);
      if (onChanged) await onChanged();
    } catch (err) {
      if (onError) onError(err.message || "Could not approve suggestion.");
    } finally {
      setBusy(false);
    }
  }

  async function handleLinkExisting(taskId, updateDue) {
    setBusy(true);
    try {
      const res = await api.approveSuggestion(suggestion.id, {
        link_to_existing_task_id: taskId,
        update_existing_due_date: updateDue,
      });
      setSimilarTasks(null);
      if (onNotice) onNotice(res.message);
      if (onChanged) await onChanged();
    } catch (err) {
      if (onError) onError(err.message || "Could not link to existing task.");
    } finally {
      setBusy(false);
    }
  }

  async function handleDismiss() {
    setBusy(true);
    try {
      const res = await api.dismissSuggestion(suggestion.id);
      setSimilarTasks(null);
      if (onNotice) onNotice(res.message);
      if (onChanged) await onChanged();
    } catch (err) {
      if (onError) onError(err.message || "Could not dismiss suggestion.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="rounded-lg border border-zinc-200 bg-white p-4">
      {!editing ? (
        <>
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div className="min-w-0 flex-1 space-y-1">
              <div className="flex flex-wrap items-center gap-1.5">
                <span className={`rounded-md border px-2 py-0.5 text-[11px] font-medium ${meta.classes}`}>
                  {meta.label}
                </span>
                {clsMeta && (
                  <span className={`rounded-md border px-2 py-0.5 text-[10px] font-medium ${clsMeta.classes}`}>
                    {clsMeta.label}
                  </span>
                )}
                {suggestion.edited_by_user && (
                  <span className="rounded bg-zinc-100 px-1.5 py-0.5 text-[10px] font-medium text-zinc-600">
                    Edited
                  </span>
                )}
                {suggestion.due_date_text && (
                  <span className="rounded bg-rose-50 px-1.5 py-0.5 text-[11px] font-medium text-rose-700">
                    Due: {suggestion.due_date_text}
                  </span>
                )}
                {typeof suggestion.confidence_score === "number" && (
                  <span className="text-[10px] tabular-nums text-zinc-400">
                    {Math.round(suggestion.confidence_score * 100)}% conf.
                  </span>
                )}
              </div>
              <p className="text-sm font-semibold text-navy-900">{suggestion.title}</p>
              <p className="text-xs leading-relaxed text-zinc-600">{suggestion.description}</p>
            </div>

            <span
              className={`shrink-0 rounded-md px-2 py-0.5 text-[11px] font-medium capitalize ${
                suggestion.approval_status === "approved"
                  ? "bg-emerald-50 text-emerald-700"
                  : suggestion.approval_status === "dismissed"
                  ? "bg-zinc-100 text-zinc-500"
                  : "bg-amber-50 text-amber-800"
              }`}
            >
              {suggestion.approval_status}
            </span>
          </div>

          {suggestion.exact_quotation && (
            <blockquote className="mt-2.5 border-l-2 border-zinc-300 pl-3 text-xs italic text-zinc-700">
              &ldquo;{suggestion.exact_quotation}&rdquo;
              <span className="mt-0.5 block not-italic text-[11px] text-zinc-500">
                {suggestion.speaker || "Unknown speaker"}
                {suggestion.source_date_label
                  ? ` · ${suggestion.source_date_label}`
                  : suggestion.timestamp_label
                  ? ` · ${suggestion.timestamp_label}`
                  : ""}
                {" · "}
                <span className={suggestion.is_verified ? "font-medium text-emerald-700" : "font-medium text-amber-700"}>
                  {suggestion.is_verified ? "Verified quote" : "Unverified quote"}
                </span>
              </span>
            </blockquote>
          )}

          {similarTasks && similarTasks.length > 0 && (
            <div className="mt-3 space-y-2 rounded-md border border-amber-200 bg-amber-50/70 p-3 text-xs">
              <p className="flex items-center gap-1.5 font-semibold text-amber-900">
                <AlertTriangle className="h-3.5 w-3.5" />
                Possible duplicate task detected — link evidence or create new?
              </p>
              {similarTasks.map((m) => (
                <div
                  key={m.task_id}
                  className="flex flex-wrap items-center justify-between gap-2 rounded border border-amber-200 bg-white px-2.5 py-2"
                >
                  <div>
                    <p className="font-medium text-navy-900">{m.title}</p>
                    <p className="text-[11px] text-zinc-500">
                      Status: {m.status.replace(/_/g, " ")}
                      {m.due_date ? ` · Due ${m.due_date}` : ""}
                      {" · "}
                      {Math.round(m.similarity * 100)}% match
                    </p>
                  </div>
                  <div className="flex gap-1.5">
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => handleLinkExisting(m.task_id, Boolean(suggestion.due_date_text))}
                      className="btn-secondary px-2 py-1 text-[11px]"
                    >
                      <Link2 className="h-3 w-3" /> Link Evidence
                    </button>
                  </div>
                </div>
              ))}
              <div className="flex justify-end gap-2 pt-1">
                <button
                  type="button"
                  onClick={() => setSimilarTasks(null)}
                  className="btn-secondary px-2.5 py-1 text-[11px]"
                >
                  Cancel
                </button>
                <button
                  type="button"
                  disabled={busy}
                  onClick={handleApproveClick}
                  className="btn-primary px-2.5 py-1 text-[11px]"
                >
                  Create New Task Anyway
                </button>
              </div>
            </div>
          )}

          {isPending ? (
            <div className="mt-3 flex flex-wrap gap-2">
              <button
                type="button"
                onClick={handleApproveClick}
                disabled={busy}
                className="inline-flex items-center gap-1.5 rounded-md bg-emerald-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-emerald-700 disabled:opacity-50"
              >
                <CheckCircle2 className="h-3.5 w-3.5" />
                Approve → {meta.target}
              </button>
              <button
                type="button"
                onClick={() => setEditing(true)}
                disabled={busy}
                className="btn-secondary px-2.5 py-1.5 text-xs"
              >
                <Edit3 className="h-3.5 w-3.5" /> Edit
              </button>
              <button
                type="button"
                onClick={handleDismiss}
                disabled={busy}
                className="btn-secondary px-2.5 py-1.5 text-xs text-zinc-500"
              >
                <XCircle className="h-3.5 w-3.5" /> Reject
              </button>
            </div>
          ) : suggestion.applied_entity_type ? (
            <p className="mt-2 text-[11px] font-medium text-emerald-700">
              {suggestion.linked_task_id
                ? `Linked evidence to existing task #${suggestion.linked_task_id}`
                : `Approved into ${suggestion.applied_entity_type} #${suggestion.applied_entity_id}`}
            </p>
          ) : null}
        </>
      ) : (
        <form onSubmit={handleSaveEdit} className="space-y-3">
          <div className="grid gap-2.5 sm:grid-cols-2">
            <div>
              <label className="form-label">Type</label>
              <select className="form-input text-xs" value={stype} onChange={(e) => setStype(e.target.value)}>
                {Object.entries(SUGGESTION_TYPE_META).map(([k, v]) => (
                  <option key={k} value={k}>
                    {v.label}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="form-label">Classification</label>
              <select className="form-input text-xs" value={classification} onChange={(e) => setClassification(e.target.value)}>
                <option value="unspecified">Unspecified</option>
                <option value="confirmed_decision">Confirmed Decision</option>
                <option value="instruction">Direct Instruction</option>
                <option value="suggestion">Suggestion Only</option>
                <option value="discussion">Discussion</option>
              </select>
            </div>
            <div className="sm:col-span-2">
              <label className="form-label">Title</label>
              <input className="form-input text-xs" value={title} onChange={(e) => setTitle(e.target.value)} required />
            </div>
            <div className="sm:col-span-2">
              <label className="form-label">Description</label>
              <textarea rows={2} className="form-input text-xs" value={description} onChange={(e) => setDescription(e.target.value)} required />
            </div>
            <div>
              <label className="form-label">Due Date (optional)</label>
              <input className="form-input text-xs" value={dueText} onChange={(e) => setDueText(e.target.value)} placeholder="e.g. 2027-01-20" />
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setEditing(false)} className="btn-secondary px-2.5 py-1.5 text-xs">
              <X className="h-3.5 w-3.5" /> Cancel
            </button>
            <button type="submit" disabled={busy} className="btn-primary px-3 py-1.5 text-xs">
              <Save className="h-3.5 w-3.5" /> Save Changes
            </button>
          </div>
        </form>
      )}
    </div>
  );
}
