import { useState } from "react";
import { Calendar, MessageSquareWarning, Plus, Trash2 } from "lucide-react";
import EmptyState from "../ui/EmptyState";
import {
  FEEDBACK_STATUSES,
  FEEDBACK_STATUS_META,
} from "../../constants/projectTypes";
import { formatDate } from "../../utils/format";

export default function FeedbackPanel({
  items,
  onCreate,
  onUpdate,
  onDelete,
}) {
  const [showForm, setShowForm] = useState(false);
  const [deliverable, setDeliverable] = useState("");
  const [description, setDescription] = useState("");
  const [dateReceived, setDateReceived] = useState(
    new Date().toISOString().slice(0, 10)
  );
  const [status, setStatus] = useState("new_feedback");
  const [responseNotes, setResponseNotes] = useState("");
  const [actionRequired, setActionRequired] = useState(true);
  const [saving, setSaving] = useState(false);

  async function handleSubmit(e) {
    e.preventDefault();
    if (!description.trim()) return;
    setSaving(true);
    try {
      await onCreate({
        deliverable: deliverable.trim() || null,
        description: description.trim(),
        date_received: dateReceived || null,
        status,
        response_notes: responseNotes.trim() || null,
        action_required: actionRequired,
      });
      setDeliverable("");
      setDescription("");
      setResponseNotes("");
      setStatus("new_feedback");
      setActionRequired(true);
      setShowForm(false);
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <h3 className="text-sm font-bold text-navy-900">
            Client Feedback &amp; Approvals ({items.length})
          </h3>
          <p className="text-xs text-slate-500">
            Log revisions, client responses, and deliverable approvals.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setShowForm((prev) => !prev)}
          className="btn-primary px-3.5 py-2 text-xs"
        >
          <Plus className="h-4 w-4" />
          {showForm ? "Cancel" : "Log Feedback"}
        </button>
      </div>

      {showForm && (
        <form
          onSubmit={handleSubmit}
          className="grid gap-3 rounded-2xl border border-brand-200 bg-brand-50/40 p-5 sm:grid-cols-2 lg:grid-cols-3"
        >
          <div>
            <label className="form-label">Related Deliverable</label>
            <input
              type="text"
              value={deliverable}
              onChange={(e) => setDeliverable(e.target.value)}
              placeholder="e.g., Homepage Mockup v2"
              className="form-input"
            />
          </div>
          <div>
            <label className="form-label">Date Received</label>
            <input
              type="date"
              value={dateReceived}
              onChange={(e) => setDateReceived(e.target.value)}
              className="form-input"
            />
          </div>
          <div>
            <label className="form-label">Status</label>
            <select
              value={status}
              onChange={(e) => setStatus(e.target.value)}
              className="form-input"
            >
              {FEEDBACK_STATUSES.map((s) => (
                <option key={s} value={s}>
                  {FEEDBACK_STATUS_META[s].label}
                </option>
              ))}
            </select>
          </div>
          <div className="sm:col-span-2 lg:col-span-3">
            <label className="form-label">Feedback Description *</label>
            <textarea
              rows={2}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Exact feedback received from the client..."
              className="form-input resize-y"
              required
            />
          </div>
          <div className="sm:col-span-2 lg:col-span-3">
            <label className="form-label">Internal Response Notes</label>
            <textarea
              rows={2}
              value={responseNotes}
              onChange={(e) => setResponseNotes(e.target.value)}
              placeholder="How you plan to address this feedback..."
              className="form-input resize-y"
            />
          </div>
          <div className="flex items-center justify-between sm:col-span-2 lg:col-span-3">
            <label className="inline-flex cursor-pointer items-center gap-2 text-xs font-semibold text-navy-800">
              <input
                type="checkbox"
                checked={actionRequired}
                onChange={(e) => setActionRequired(e.target.checked)}
                className="rounded border-slate-300 text-brand-600 focus:ring-brand-500"
              />
              Action required
            </label>
            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => setShowForm(false)}
                className="btn-secondary px-3 py-1.5 text-xs"
              >
                Cancel
              </button>
              <button type="submit" disabled={saving} className="btn-primary px-4 py-1.5 text-xs">
                {saving ? "Saving..." : "Save Feedback"}
              </button>
            </div>
          </div>
        </form>
      )}

      {items.length === 0 ? (
        <EmptyState
          icon={MessageSquareWarning}
          title="No client feedback recorded"
          description="Record client feedback and track deliverable approvals without losing revision requests."
        />
      ) : (
        <div className="space-y-3">
          {items.map((item) => {
            const meta =
              FEEDBACK_STATUS_META[item.status] || FEEDBACK_STATUS_META.new_feedback;
            return (
              <div
                key={item.id}
                className="rounded-2xl border border-slate-200 bg-white p-5 shadow-card"
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      {item.deliverable && (
                        <span className="font-bold text-navy-900">
                          {item.deliverable}
                        </span>
                      )}
                      <span
                        className={`rounded-full border px-2.5 py-0.5 text-xs font-semibold ${meta.classes}`}
                      >
                        {meta.label}
                      </span>
                      {item.action_required && (
                        <span className="rounded-full bg-amber-100 px-2 py-0.5 text-[11px] font-bold text-amber-800">
                          Action Required
                        </span>
                      )}
                    </div>
                    <p className="text-sm leading-relaxed text-navy-800">
                      {item.description}
                    </p>
                    {item.response_notes && (
                      <p className="rounded-xl bg-slate-50 px-3 py-2 text-xs text-slate-600">
                        <strong className="text-navy-800">Response notes:</strong>{" "}
                        {item.response_notes}
                      </p>
                    )}
                    <p className="flex items-center gap-1 pt-1 text-xs text-slate-400">
                      <Calendar className="h-3.5 w-3.5" />
                      Received {formatDate(item.date_received)}
                    </p>
                  </div>

                  <div className="flex items-center gap-2">
                    <select
                      value={item.status}
                      onChange={(e) => onUpdate(item.id, { status: e.target.value })}
                      className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs font-semibold text-navy-800"
                    >
                      {FEEDBACK_STATUSES.map((s) => (
                        <option key={s} value={s}>
                          {FEEDBACK_STATUS_META[s].label}
                        </option>
                      ))}
                    </select>
                    <button
                      type="button"
                      onClick={() => onDelete(item)}
                      className="rounded-lg p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                      aria-label="Delete feedback"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
