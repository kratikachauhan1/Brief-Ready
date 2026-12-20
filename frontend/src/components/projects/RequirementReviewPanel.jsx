import { useState } from "react";
import {
  AlertTriangle,
  Ban,
  Check,
  CheckCircle2,
  Clock,
  Edit3,
  GitCompare,
  History,
  Save,
  X,
  XCircle,
} from "lucide-react";
import { api } from "../../api/client";
import {
  ACTOR_TYPE_LABELS,
  POLARITY_LABELS,
  REQUIREMENT_STATUS_META,
} from "../../constants/projectTypes";
import { formatDateTime } from "../../utils/format";

const CATEGORIES = [
  { key: "STATED", title: "Stated Requirements", hint: "Explicitly mentioned in client sources" },
  { key: "UNCLEAR", title: "Unclear Requirements", hint: "Mentioned but insufficiently defined" },
  { key: "MISSING", title: "Missing Information", hint: "Absent from the selected project checklist" },
  { key: "CONFLICT", title: "Conflicts Detected", hint: "Contradictory statements requiring resolution" },
];

function RequirementCard({ projectId, req, onUpdated, onError }) {
  const [editing, setEditing] = useState(false);
  const [resolving, setResolving] = useState(false);
  const [showHistory, setShowHistory] = useState(false);
  const [busy, setBusy] = useState(false);

  const [editTitle, setEditTitle] = useState(req.title);
  const [editDescription, setEditDescription] = useState(req.description);
  const [editStatus, setEditStatus] = useState(req.status);
  const [editPolarity, setEditPolarity] = useState(req.polarity);
  const [editActorType, setEditActorType] = useState(req.actor_type);

  const [resolvedDesc, setResolvedDesc] = useState(req.description);
  const [resolutionNote, setResolutionNote] = useState(req.conflict_resolution_note || "");

  const statusMeta = REQUIREMENT_STATUS_META[req.status] || {
    label: req.status,
    classes: "bg-slate-100 text-slate-700 border-slate-200",
  };

  async function handleSaveEdit(e) {
    e.preventDefault();
    setBusy(true);
    try {
      await api.updateRequirement(projectId, req.id, {
        title: editTitle.trim(),
        description: editDescription.trim(),
        status: editStatus,
        polarity: editPolarity,
        actor_type: editActorType,
        note: "Edited in Requirement Review dashboard",
      });
      setEditing(false);
      await onUpdated();
    } catch (err) {
      onError(err.message || "Failed to update requirement.");
    } finally {
      setBusy(false);
    }
  }

  async function handleMarkExclusion() {
    setBusy(true);
    try {
      await api.updateRequirement(projectId, req.id, {
        polarity: "exclusion",
        note: "Marked as explicit exclusion",
      });
      await onUpdated();
    } catch (err) {
      onError(err.message || "Failed to mark exclusion.");
    } finally {
      setBusy(false);
    }
  }

  async function handleResolveConflict(e) {
    e.preventDefault();
    if (!resolutionNote.trim()) return;
    setBusy(true);
    try {
      await api.resolveConflict(projectId, req.id, {
        resolved_description: resolvedDesc.trim(),
        resolution_note: resolutionNote.trim(),
        new_status: "STATED",
      });
      setResolving(false);
      await onUpdated();
    } catch (err) {
      onError(err.message || "Failed to resolve conflict.");
    } finally {
      setBusy(false);
    }
  }

  async function handleApprove(decision) {
    setBusy(true);
    try {
      await api.approveRequirement(projectId, req.id, {
        decision,
        reviewer_name: "Reviewer",
      });
      await onUpdated();
    } catch (err) {
      onError(err.message || "Failed to update approval.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <article className="rounded-2xl border border-slate-200/90 bg-white p-5 shadow-card">
      {/* Top Badges */}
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
          {req.checklist_field && (
            <span className="rounded-full border border-brand-200 bg-brand-50 px-2.5 py-0.5 text-xs font-medium text-brand-700">
              {req.checklist_field}
            </span>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2 text-xs">
          {req.confidence_score !== null && req.confidence_score !== undefined && (
            <span className="rounded-lg border border-slate-200 bg-slate-50 px-2 py-0.5 font-semibold text-navy-700">
              Confidence: {Math.round(req.confidence_score * 100)}%
            </span>
          )}
          <span
            className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 font-semibold ${
              req.approval_status === "approved"
                ? "bg-emerald-50 text-emerald-700"
                : req.approval_status === "rejected"
                ? "bg-rose-50 text-rose-700"
                : "bg-amber-50 text-amber-700"
            }`}
          >
            {req.approval_status === "approved" ? (
              <CheckCircle2 className="h-3 w-3" />
            ) : req.approval_status === "rejected" ? (
              <XCircle className="h-3 w-3" />
            ) : (
              <Clock className="h-3 w-3" />
            )}
            {req.approval_status === "approved"
              ? "Approved"
              : req.approval_status === "rejected"
              ? "Rejected"
              : "Pending Review"}
          </span>
        </div>
      </div>

      {/* Content or Edit Form */}
      {editing ? (
        <form onSubmit={handleSaveEdit} className="mt-4 space-y-3 rounded-xl border border-brand-200 bg-brand-50/40 p-4">
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label className="form-label text-xs">Title</label>
              <input
                type="text"
                value={editTitle}
                onChange={(e) => setEditTitle(e.target.value)}
                className="form-input py-1.5 text-sm"
                required
              />
            </div>
            <div>
              <label className="form-label text-xs">Status</label>
              <select
                value={editStatus}
                onChange={(e) => setEditStatus(e.target.value)}
                className="form-input py-1.5 text-sm"
              >
                <option value="STATED">STATED</option>
                <option value="UNCLEAR">UNCLEAR</option>
                <option value="MISSING">MISSING</option>
                <option value="CONFLICT">CONFLICT</option>
              </select>
            </div>
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label className="form-label text-xs">Actor Type</label>
              <select
                value={editActorType}
                onChange={(e) => setEditActorType(e.target.value)}
                className="form-input py-1.5 text-sm"
              >
                <option value="client_request">Client Request</option>
                <option value="developer_commitment">Developer Commitment</option>
                <option value="shared_constraint">Shared Constraint</option>
                <option value="unspecified">Checklist Gap</option>
              </select>
            </div>
            <div>
              <label className="form-label text-xs">Polarity</label>
              <select
                value={editPolarity}
                onChange={(e) => setEditPolarity(e.target.value)}
                className="form-input py-1.5 text-sm"
              >
                <option value="requirement">Requirement</option>
                <option value="exclusion">Explicit Exclusion</option>
                <option value="negation">Negation</option>
                <option value="correction">Later Correction</option>
              </select>
            </div>
          </div>

          <div>
            <label className="form-label text-xs">Description</label>
            <textarea
              rows={2}
              value={editDescription}
              onChange={(e) => setEditDescription(e.target.value)}
              className="form-input text-sm"
              required
            />
          </div>

          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setEditing(false)}
              className="btn-secondary px-3 py-1.5 text-xs"
            >
              <X className="h-3.5 w-3.5" />
              Cancel
            </button>
            <button type="submit" disabled={busy} className="btn-primary px-3 py-1.5 text-xs">
              <Save className="h-3.5 w-3.5" />
              Save Changes
            </button>
          </div>
        </form>
      ) : (
        <>
          <h4 className="mt-3 text-base font-bold text-navy-900">{req.title}</h4>
          <p className="mt-1 text-sm leading-relaxed text-slate-700">{req.description}</p>
          {req.explanation && (
            <p className="mt-2 text-xs text-slate-500">
              <strong className="text-navy-700">Rationale:</strong> {req.explanation}
            </p>
          )}
          {req.previous_statement && (
            <div className="mt-2 rounded-lg border border-amber-200 bg-amber-50/70 px-3 py-2 text-xs text-amber-900">
              <strong>Previous statement preserved:</strong> "{req.previous_statement}"
            </div>
          )}
        </>
      )}

      {/* Evidence Quotation */}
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
                    ev.is_verified ? "text-emerald-700" : "text-amber-700"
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

      {/* Conflict Resolution Form */}
      {resolving && (
        <form
          onSubmit={handleResolveConflict}
          className="mt-3 space-y-3 rounded-xl border border-rose-200 bg-rose-50/50 p-4"
        >
          <p className="text-xs font-bold text-rose-900">
            Resolve Conflict (previous statement will be preserved in history)
          </p>
          <div>
            <label className="form-label text-xs">Final Resolved Description</label>
            <textarea
              rows={2}
              value={resolvedDesc}
              onChange={(e) => setResolvedDesc(e.target.value)}
              className="form-input text-sm"
              required
            />
          </div>
          <div>
            <label className="form-label text-xs">Resolution Note</label>
            <input
              type="text"
              value={resolutionNote}
              onChange={(e) => setResolutionNote(e.target.value)}
              placeholder="e.g., Confirmed with client on call that CSV replaces PDF"
              className="form-input py-1.5 text-sm"
              required
            />
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setResolving(false)}
              className="btn-secondary px-3 py-1.5 text-xs"
            >
              Cancel
            </button>
            <button type="submit" disabled={busy} className="btn-primary px-3 py-1.5 text-xs">
              Mark Resolved
            </button>
          </div>
        </form>
      )}

      {/* Action Toolbar */}
      <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3">
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => setEditing((v) => !v)}
            disabled={busy}
            className="btn-secondary px-2.5 py-1 text-xs"
          >
            <Edit3 className="h-3.5 w-3.5" />
            Edit
          </button>
          {req.polarity !== "exclusion" && (
            <button
              type="button"
              onClick={handleMarkExclusion}
              disabled={busy}
              className="btn-secondary px-2.5 py-1 text-xs"
            >
              <Ban className="h-3.5 w-3.5 text-purple-600" />
              Mark Exclusion
            </button>
          )}
          {req.status === "CONFLICT" && (
            <button
              type="button"
              onClick={() => setResolving((v) => !v)}
              disabled={busy}
              className="btn-secondary px-2.5 py-1 text-xs text-rose-700"
            >
              <GitCompare className="h-3.5 w-3.5" />
              Resolve Conflict
            </button>
          )}
          {req.history_entries?.length > 0 && (
            <button
              type="button"
              onClick={() => setShowHistory((v) => !v)}
              className="btn-secondary px-2.5 py-1 text-xs"
            >
              <History className="h-3.5 w-3.5" />
              History ({req.history_entries.length})
            </button>
          )}
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => handleApprove("approved")}
            disabled={busy || req.approval_status === "approved"}
            className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-3 py-1 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
          >
            <Check className="h-3.5 w-3.5" />
            Approve
          </button>
          <button
            type="button"
            onClick={() => handleApprove("rejected")}
            disabled={busy || req.approval_status === "rejected"}
            className="inline-flex items-center gap-1 rounded-lg border border-rose-200 bg-white px-2.5 py-1 text-xs font-semibold text-rose-600 hover:bg-rose-50 disabled:opacity-50"
          >
            Reject
          </button>
        </div>
      </div>

      {/* History Timeline */}
      {showHistory && req.history_entries?.length > 0 && (
        <div className="mt-3 space-y-2 rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs">
          <p className="font-bold text-navy-800">Revision History</p>
          {req.history_entries.map((entry) => (
            <div key={entry.id} className="border-l-2 border-slate-300 pl-2.5">
              <p className="font-semibold text-navy-800">
                {entry.change_type.replace(/_/g, " ")} · {entry.changed_by} ·{" "}
                <span className="font-normal text-slate-500">
                  {formatDateTime(entry.created_at)}
                </span>
              </p>
              {entry.note && <p className="text-slate-600">{entry.note}</p>}
              {entry.previous_description &&
                entry.previous_description !== entry.new_description && (
                  <p className="text-slate-500">
                    Previous: "{entry.previous_description}"
                  </p>
                )}
            </div>
          ))}
        </div>
      )}
    </article>
  );
}

export default function RequirementReviewPanel({
  projectId,
  requirements,
  onUpdated,
  onError,
}) {
  return (
    <div className="space-y-8">
      {CATEGORIES.map(({ key, title, hint }) => {
        const items = requirements.filter((r) => r.status === key);
        return (
          <section key={key} className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 pb-2">
              <div>
                <h3 className="text-base font-bold text-navy-900">
                  {title}{" "}
                  <span className="ml-1 rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-bold text-navy-700">
                    {items.length}
                  </span>
                </h3>
                <p className="text-xs text-slate-500">{hint}</p>
              </div>
            </div>

            {items.length === 0 ? (
              <p className="rounded-xl border border-dashed border-slate-200 bg-slate-50/70 px-4 py-3 text-xs text-slate-500">
                No requirements in {title}.
              </p>
            ) : (
              <div className="space-y-3">
                {items.map((req) => (
                  <RequirementCard
                    key={req.id}
                    projectId={projectId}
                    req={req}
                    onUpdated={onUpdated}
                    onError={onError}
                  />
                ))}
              </div>
            )}
          </section>
        );
      })}
    </div>
  );
}
