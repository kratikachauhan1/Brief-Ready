import { useCallback, useEffect, useState } from "react";
import { CheckCircle2, HelpCircle, Plus, Save, AlertTriangle } from "lucide-react";
import { api } from "../../api/client";

const COVERAGE_BADGES = {
  COVERED: "bg-emerald-50 text-emerald-700 border-emerald-200",
  UNCLEAR: "bg-amber-50 text-amber-700 border-amber-200",
  CONFLICT: "bg-rose-50 text-rose-700 border-rose-200",
  MISSING: "bg-slate-100 text-slate-700 border-slate-300",
  DISABLED: "bg-slate-50 text-slate-400 border-slate-200",
};

export default function ChecklistPanel({ projectId, onError, onSaved }) {
  const [checklist, setChecklist] = useState(null);
  const [newField, setNewField] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  const loadChecklist = useCallback(async () => {
    setLoading(true);
    try {
      const data = await api.getChecklist(projectId);
      setChecklist(data);
    } catch (err) {
      onError(err.message || "Failed to load checklist.");
    } finally {
      setLoading(false);
    }
  }, [projectId, onError]);

  useEffect(() => {
    loadChecklist();
  }, [loadChecklist]);

  async function saveItems(nextItems) {
    setSaving(true);
    try {
      const updated = await api.updateChecklist(
        projectId,
        nextItems.map((i) => ({
          field: i.field,
          enabled: i.enabled,
          required: i.required,
        }))
      );
      setChecklist(updated);
      if (onSaved) onSaved("Project checklist updated.");
    } catch (err) {
      onError(err.message || "Failed to update checklist.");
    } finally {
      setSaving(false);
    }
  }

  function toggleField(fieldName) {
    if (!checklist) return;
    const next = checklist.items.map((item) =>
      item.field === fieldName ? { ...item, enabled: !item.enabled } : item
    );
    saveItems(next);
  }

  function handleAddField(e) {
    e.preventDefault();
    if (!newField.trim() || !checklist) return;
    const next = [
      ...checklist.items,
      { field: newField.trim(), enabled: true, required: true },
    ];
    setNewField("");
    saveItems(next);
  }

  if (loading || !checklist) {
    return <div className="h-48 animate-pulse rounded-2xl bg-slate-100" />;
  }

  const enabledItems = checklist.items.filter((i) => i.enabled);
  const missingCount = enabledItems.filter(
    (i) => i.coverage_status === "MISSING" || i.coverage_status === "UNCLEAR"
  ).length;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200 bg-slate-50/70 p-4">
        <div>
          <h3 className="text-sm font-bold text-navy-900">
            {checklist.project_type} Checklist ({enabledItems.length} active fields)
          </h3>
          <p className="text-xs text-slate-500">
            Missing or unclear fields are flagged automatically without inventing answers.{" "}
            <strong>{missingCount}</strong> field(s) need client clarification.
          </p>
        </div>

        <form onSubmit={handleAddField} className="flex gap-2">
          <input
            type="text"
            value={newField}
            onChange={(e) => setNewField(e.target.value)}
            placeholder="Add checklist field..."
            className="form-input w-48 py-1.5 text-xs"
          />
          <button type="submit" disabled={saving} className="btn-secondary px-3 py-1.5 text-xs">
            <Plus className="h-3.5 w-3.5" />
            Add
          </button>
        </form>
      </div>

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {checklist.items.map((item) => (
          <div
            key={item.field}
            className={`flex items-center justify-between gap-3 rounded-xl border p-3.5 ${
              item.enabled ? "border-slate-200 bg-white" : "border-slate-100 bg-slate-50 opacity-60"
            }`}
          >
            <label className="flex min-w-0 cursor-pointer items-center gap-2.5">
              <input
                type="checkbox"
                checked={item.enabled}
                onChange={() => toggleField(item.field)}
                disabled={saving}
                className="h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
              />
              <span className="truncate text-sm font-semibold text-navy-900">
                {item.field}
              </span>
            </label>

            <span
              className={`inline-flex shrink-0 items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] font-bold ${
                COVERAGE_BADGES[item.coverage_status] || COVERAGE_BADGES.MISSING
              }`}
            >
              {item.coverage_status === "COVERED" && <CheckCircle2 className="h-3 w-3" />}
              {item.coverage_status === "UNCLEAR" && <HelpCircle className="h-3 w-3" />}
              {item.coverage_status === "CONFLICT" && <AlertTriangle className="h-3 w-3" />}
              {item.coverage_status}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}
