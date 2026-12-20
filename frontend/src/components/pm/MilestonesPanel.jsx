import { useState } from "react";
import { Calendar, CheckCircle2, Flag, Plus, Trash2 } from "lucide-react";
import EmptyState from "../ui/EmptyState";
import {
  MILESTONE_STATUSES,
  MILESTONE_STATUS_META,
} from "../../constants/projectTypes";
import { formatDate } from "../../utils/format";

export default function MilestonesPanel({
  milestones,
  onCreate,
  onUpdate,
  onDelete,
}) {
  const [showForm, setShowForm] = useState(false);
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [dueDate, setDueDate] = useState("");
  const [status, setStatus] = useState("not_started");
  const [saving, setSaving] = useState(false);

  async function handleSubmit(e) {
    e.preventDefault();
    if (!title.trim()) return;
    setSaving(true);
    try {
      await onCreate({
        title: title.trim(),
        description: description.trim() || null,
        due_date: dueDate || null,
        status,
      });
      setTitle("");
      setDescription("");
      setDueDate("");
      setStatus("not_started");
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
            Project Milestones ({milestones.length})
          </h3>
          <p className="text-xs text-slate-500">
            Track major delivery checkpoints and linked task progress.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setShowForm((prev) => !prev)}
          className="btn-primary px-3.5 py-2 text-xs"
        >
          <Plus className="h-4 w-4" />
          {showForm ? "Cancel" : "Add Milestone"}
        </button>
      </div>

      {showForm && (
        <form
          onSubmit={handleSubmit}
          className="grid gap-3 rounded-2xl border border-brand-200 bg-brand-50/40 p-5 sm:grid-cols-2 lg:grid-cols-4"
        >
          <div className="sm:col-span-2">
            <label className="form-label">Milestone Title *</label>
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g., Design Approval"
              className="form-input"
              required
            />
          </div>
          <div>
            <label className="form-label">Due Date</label>
            <input
              type="date"
              value={dueDate}
              onChange={(e) => setDueDate(e.target.value)}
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
              {MILESTONE_STATUSES.map((s) => (
                <option key={s} value={s}>
                  {MILESTONE_STATUS_META[s].label}
                </option>
              ))}
            </select>
          </div>
          <div className="sm:col-span-2 lg:col-span-4">
            <label className="form-label">Description</label>
            <textarea
              rows={2}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              className="form-input resize-y"
              placeholder="What defines this milestone as complete?"
            />
          </div>
          <div className="flex justify-end gap-2 sm:col-span-2 lg:col-span-4">
            <button
              type="button"
              onClick={() => setShowForm(false)}
              className="btn-secondary px-3 py-1.5 text-xs"
            >
              Cancel
            </button>
            <button type="submit" disabled={saving} className="btn-primary px-4 py-1.5 text-xs">
              {saving ? "Saving..." : "Save Milestone"}
            </button>
          </div>
        </form>
      )}

      {milestones.length === 0 ? (
        <EmptyState
          icon={Flag}
          title="No milestones added yet"
          description="Break this project into clear checkpoints with target dates."
        />
      ) : (
        <div className="space-y-3">
          {milestones.map((m) => {
            const meta = MILESTONE_STATUS_META[m.status] || MILESTONE_STATUS_META.not_started;
            const pct =
              m.task_count > 0
                ? Math.round((m.completed_task_count / m.task_count) * 100)
                : m.status === "completed"
                ? 100
                : 0;
            return (
              <div
                key={m.id}
                className="rounded-2xl border border-slate-200 bg-white p-5 shadow-card"
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <h4 className="font-bold text-navy-900">{m.title}</h4>
                      <span
                        className={`rounded-full border px-2.5 py-0.5 text-xs font-semibold ${meta.classes}`}
                      >
                        {meta.label}
                      </span>
                    </div>
                    {m.description && (
                      <p className="mt-1 text-sm text-slate-600">{m.description}</p>
                    )}
                    <div className="mt-2 flex flex-wrap items-center gap-4 text-xs text-slate-500">
                      {m.due_date && (
                        <span className="inline-flex items-center gap-1">
                          <Calendar className="h-3.5 w-3.5" />
                          Due {formatDate(m.due_date)}
                        </span>
                      )}
                      <span>
                        {m.completed_task_count}/{m.task_count} tasks completed
                      </span>
                    </div>
                  </div>

                  <div className="flex items-center gap-2">
                    <select
                      value={m.status}
                      onChange={(e) => onUpdate(m.id, { status: e.target.value })}
                      className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs font-semibold text-navy-800"
                    >
                      {MILESTONE_STATUSES.map((s) => (
                        <option key={s} value={s}>
                          {MILESTONE_STATUS_META[s].label}
                        </option>
                      ))}
                    </select>
                    {m.status !== "completed" && (
                      <button
                        type="button"
                        onClick={() => onUpdate(m.id, { status: "completed" })}
                        className="btn-secondary px-2.5 py-1.5 text-xs"
                        title="Mark completed"
                      >
                        <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={() => onDelete(m)}
                      className="rounded-lg p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                      aria-label={`Delete milestone ${m.title}`}
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                </div>

                <div className="mt-3 h-2 overflow-hidden rounded-full bg-slate-100">
                  <div
                    className="h-full rounded-full bg-brand-600 transition-all"
                    style={{ width: `${pct}%` }}
                  />
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
