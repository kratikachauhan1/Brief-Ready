import { useCallback, useEffect, useState } from "react";
import { CheckCircle2, Download, FileCheck2, Save } from "lucide-react";
import { api } from "../../api/client";

export default function ProjectBriefPanel({ projectId, onError, onNotice }) {
  const [brief, setBrief] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [approving, setApproving] = useState(false);

  const [overview, setOverview] = useState("");
  const [objectives, setObjectives] = useState("");
  const [timeline, setTimeline] = useState("");
  const [notes, setNotes] = useState("");
  const [reviewerName, setReviewerName] = useState("Lead Analyst");

  const loadBrief = useCallback(async () => {
    setLoading(true);
    try {
      const data = await api.getBrief(projectId);
      setBrief(data);
      setOverview(data.project_overview || "");
      setObjectives(data.client_objectives || "");
      setTimeline(data.delivery_timeline || "");
      setNotes(data.additional_notes || "");
    } catch (err) {
      onError(err.message || "Failed to load project brief.");
    } finally {
      setLoading(false);
    }
  }, [projectId, onError]);

  useEffect(() => {
    loadBrief();
  }, [loadBrief]);

  async function handleSaveBrief(e) {
    e.preventDefault();
    setSaving(true);
    try {
      const updated = await api.updateBrief(projectId, {
        project_overview: overview,
        client_objectives: objectives,
        delivery_timeline: timeline,
        additional_notes: notes,
      });
      setBrief(updated);
      if (onNotice) onNotice("Project brief changes saved.");
    } catch (err) {
      onError(err.message || "Failed to save brief.");
    } finally {
      setSaving(false);
    }
  }

  async function handleFinalApprove() {
    if (!reviewerName.trim()) return;
    setApproving(true);
    try {
      const updated = await api.approveBrief(projectId, {
        reviewer_name: reviewerName.trim(),
        decision: "approved",
        comment: "Final brief approved for delivery.",
      });
      setBrief(updated);
      if (onNotice) onNotice(`Project brief approved by ${reviewerName.trim()}.`);
    } catch (err) {
      onError(err.message || "Failed to approve brief.");
    } finally {
      setApproving(false);
    }
  }

  if (loading || !brief) {
    return <div className="h-64 animate-pulse rounded-2xl bg-slate-100" />;
  }

  return (
    <div className="space-y-6">
      {/* Top Action Bar */}
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-200 bg-slate-50/70 p-4">
        <div>
          <div className="flex items-center gap-2">
            <h3 className="text-base font-bold text-navy-900">
              Generated Project Brief
            </h3>
            <span
              className={`rounded-full px-2.5 py-0.5 text-xs font-bold uppercase ${
                brief.approval_status === "approved"
                  ? "bg-emerald-100 text-emerald-800"
                  : "bg-amber-100 text-amber-800"
              }`}
            >
              {brief.approval_status}
            </span>
          </div>
          <p className="mt-0.5 text-xs text-slate-500">
            Only human-approved requirements ({brief.confirmed_requirements.length}) are included as confirmed scope.
            {brief.approved_by && ` Approved by ${brief.approved_by}.`}
          </p>
        </div>

        <a
          href={api.getBriefPdfUrl(projectId)}
          target="_blank"
          rel="noreferrer"
          className="btn-navy px-4 py-2 text-xs"
        >
          <Download className="h-4 w-4" />
          Download PDF
        </a>
      </div>

      {/* Editable Brief Fields */}
      <form onSubmit={handleSaveBrief} className="space-y-4 rounded-2xl border border-slate-200 bg-white p-5">
        <div className="grid gap-4 md:grid-cols-2">
          <div>
            <label className="form-label">Project Overview</label>
            <textarea
              rows={3}
              value={overview}
              onChange={(e) => setOverview(e.target.value)}
              className="form-input text-sm"
            />
          </div>
          <div>
            <label className="form-label">Client Objectives</label>
            <textarea
              rows={3}
              value={objectives}
              onChange={(e) => setObjectives(e.target.value)}
              className="form-input text-sm"
            />
          </div>
        </div>

        <div className="grid gap-4 md:grid-cols-2">
          <div>
            <label className="form-label">Delivery Timeline</label>
            <textarea
              rows={2}
              value={timeline}
              onChange={(e) => setTimeline(e.target.value)}
              className="form-input text-sm"
            />
          </div>
          <div>
            <label className="form-label">Additional Notes</label>
            <textarea
              rows={2}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Optional delivery or stakeholder notes..."
              className="form-input text-sm"
            />
          </div>
        </div>

        <div className="flex justify-end">
          <button type="submit" disabled={saving} className="btn-primary px-4 py-2 text-xs">
            <Save className="h-3.5 w-3.5" />
            {saving ? "Saving..." : "Save Brief Edits"}
          </button>
        </div>
      </form>

      {/* Structured Sections */}
      <div className="grid gap-4 md:grid-cols-2">
        <BriefListCard
          title="Confirmed Requirements (Human-Approved)"
          items={brief.confirmed_requirements}
          emptyText="Approve individual requirements in the Review tab to confirm scope."
          badgeColor="bg-emerald-50 text-emerald-700"
        />
        <BriefListCard
          title="Unclear Requirements"
          items={brief.unclear_requirements}
          emptyText="No unclear requirements."
          badgeColor="bg-amber-50 text-amber-700"
        />
        <BriefListCard
          title="Missing Information"
          items={brief.missing_information}
          emptyText="No missing checklist requirements."
          badgeColor="bg-slate-100 text-slate-700"
        />
        <BriefListCard
          title="Conflicts"
          items={brief.conflicts}
          emptyText="No unresolved conflicts."
          badgeColor="bg-rose-50 text-rose-700"
        />
        <BriefListCard
          title="Explicit Exclusions & Negations"
          items={brief.explicit_exclusions}
          emptyText="No explicit exclusions recorded."
          badgeColor="bg-purple-50 text-purple-700"
        />
        <BriefListCard
          title="Developer Commitments"
          items={brief.developer_commitments}
          emptyText="No developer commitments recorded."
          badgeColor="bg-navy-50 text-navy-800"
        />
      </div>

      {/* Final Approval Box */}
      <div className="flex flex-col gap-3 rounded-2xl border border-emerald-200 bg-emerald-50/50 p-5 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h4 className="flex items-center gap-2 text-sm font-bold text-navy-900">
            <FileCheck2 className="h-4 w-4 text-emerald-700" />
            Final Brief Approval
          </h4>
          <p className="mt-0.5 text-xs text-slate-600">
            Approve and lock the final brief status for stakeholder sign-off.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <input
            type="text"
            value={reviewerName}
            onChange={(e) => setReviewerName(e.target.value)}
            placeholder="Reviewer name"
            className="form-input w-44 py-1.5 text-xs"
          />
          <button
            type="button"
            onClick={handleFinalApprove}
            disabled={approving || !reviewerName.trim()}
            className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
          >
            <CheckCircle2 className="h-4 w-4" />
            {approving ? "Approving..." : "Approve Final Brief"}
          </button>
        </div>
      </div>
    </div>
  );
}

function BriefListCard({ title, items, emptyText, badgeColor }) {
  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-card">
      <div className="flex items-center justify-between gap-2 border-b border-slate-100 pb-2">
        <h4 className="text-sm font-bold text-navy-900">{title}</h4>
        <span className={`rounded-full px-2 py-0.5 text-xs font-bold ${badgeColor}`}>
          {items.length}
        </span>
      </div>
      {items.length === 0 ? (
        <p className="mt-3 text-xs text-slate-500">{emptyText}</p>
      ) : (
        <ul className="mt-3 space-y-2 text-xs text-slate-700">
          {items.map((item) => (
            <li key={item.id} className="rounded-lg bg-slate-50 p-2.5">
              <span className="font-mono font-bold text-navy-900">
                [{item.code || item.id}]
              </span>{" "}
              <strong className="text-navy-900">{item.title}:</strong>{" "}
              {item.description}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
