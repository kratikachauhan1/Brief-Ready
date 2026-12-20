import { useState } from "react";
import { Calendar, CheckCircle2, Handshake, Plus, Trash2 } from "lucide-react";
import EmptyState from "../ui/EmptyState";
import { formatDate } from "../../utils/format";

const PARTY_META = {
  freelancer: { label: "Freelancer / Agency", classes: "bg-brand-50 text-brand-700 border-brand-200" },
  client: { label: "Client", classes: "bg-amber-50 text-amber-800 border-amber-200" },
  shared: { label: "Shared / Agreed", classes: "bg-emerald-50 text-emerald-700 border-emerald-200" },
};

export default function CommitmentsPanel({
  items,
  onCreate,
  onUpdate,
  onDelete,
}) {
  const [showForm, setShowForm] = useState(false);
  const [kind, setKind] = useState("commitment");
  const [party, setParty] = useState("freelancer");
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [dueDate, setDueDate] = useState("");
  const [saving, setSaving] = useState(false);

  async function handleSubmit(e) {
    e.preventDefault();
    if (!title.trim()) return;
    setSaving(true);
    try {
      await onCreate({
        kind,
        party,
        title: title.trim(),
        description: description.trim() || null,
        due_date: dueDate || null,
      });
      setTitle("");
      setDescription("");
      setDueDate("");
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
            Decisions &amp; Commitments ({items.length})
          </h3>
          <p className="text-xs text-slate-500">
            Keep a clear record of what was agreed and who promised what.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setShowForm((prev) => !prev)}
          className="btn-primary px-3.5 py-2 text-xs"
        >
          <Plus className="h-4 w-4" />
          {showForm ? "Cancel" : "Add Entry"}
        </button>
      </div>

      {showForm && (
        <form
          onSubmit={handleSubmit}
          className="grid gap-3 rounded-2xl border border-brand-200 bg-brand-50/40 p-5 sm:grid-cols-2 lg:grid-cols-4"
        >
          <div>
            <label className="form-label">Type</label>
            <select
              value={kind}
              onChange={(e) => setKind(e.target.value)}
              className="form-input"
            >
              <option value="commitment">Commitment</option>
              <option value="decision">Decision</option>
            </select>
          </div>
          <div>
            <label className="form-label">Responsible Party</label>
            <select
              value={party}
              onChange={(e) => setParty(e.target.value)}
              className="form-input"
            >
              <option value="freelancer">Freelancer / Agency</option>
              <option value="client">Client</option>
              <option value="shared">Shared / Agreed</option>
            </select>
          </div>
          <div className="sm:col-span-2">
            <label className="form-label">Summary *</label>
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g., Client will send product photos by Monday"
              className="form-input"
              required
            />
          </div>
          <div className="sm:col-span-2 lg:col-span-3">
            <label className="form-label">Details</label>
            <input
              type="text"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Optional context or meeting reference..."
              className="form-input"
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
          <div className="flex justify-end gap-2 sm:col-span-2 lg:col-span-4">
            <button
              type="button"
              onClick={() => setShowForm(false)}
              className="btn-secondary px-3 py-1.5 text-xs"
            >
              Cancel
            </button>
            <button type="submit" disabled={saving} className="btn-primary px-4 py-1.5 text-xs">
              {saving ? "Saving..." : "Save Entry"}
            </button>
          </div>
        </form>
      )}

      {items.length === 0 ? (
        <EmptyState
          icon={Handshake}
          title="No decisions or commitments logged"
          description="Record promises from both sides and key project decisions so nothing is forgotten."
        />
      ) : (
        <div className="space-y-3">
          {items.map((item) => {
            const pMeta = PARTY_META[item.party] || PARTY_META.shared;
            const isDone = item.status === "completed";
            return (
              <div
                key={item.id}
                className="flex flex-wrap items-start justify-between gap-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-card"
              >
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="rounded bg-navy-900 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide text-white">
                      {item.kind}
                    </span>
                    <span
                      className={`rounded-full border px-2 py-0.5 text-[11px] font-semibold ${pMeta.classes}`}
                    >
                      {pMeta.label}
                    </span>
                    <span
                      className={`text-sm font-bold ${
                        isDone ? "text-slate-400 line-through" : "text-navy-900"
                      }`}
                    >
                      {item.title}
                    </span>
                  </div>
                  {item.description && (
                    <p className="text-xs text-slate-600">{item.description}</p>
                  )}
                  {item.due_date && (
                    <p className="flex items-center gap-1 text-xs text-slate-500">
                      <Calendar className="h-3.5 w-3.5" />
                      Due {formatDate(item.due_date)}
                    </p>
                  )}
                </div>

                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() =>
                      onUpdate(item.id, {
                        status: isDone ? "open" : "completed",
                      })
                    }
                    className={`inline-flex items-center gap-1 rounded-lg border px-2.5 py-1.5 text-xs font-semibold ${
                      isDone
                        ? "border-emerald-200 bg-emerald-50 text-emerald-700"
                        : "border-slate-200 bg-white text-navy-700 hover:bg-slate-50"
                    }`}
                  >
                    <CheckCircle2 className="h-3.5 w-3.5" />
                    {isDone ? "Completed" : "Mark Done"}
                  </button>
                  <button
                    type="button"
                    onClick={() => onDelete(item)}
                    className="rounded-lg p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                    aria-label="Delete commitment"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
