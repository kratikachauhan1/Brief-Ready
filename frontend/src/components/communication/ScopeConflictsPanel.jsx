import { useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Edit3,
  GitCompare,
  History,
  Loader2,
  ShieldCheck,
  Sparkles,
  XCircle,
} from "lucide-react";
import { api } from "../../api/client";
import AlertBanner from "../ui/AlertBanner";
import EmptyState from "../ui/EmptyState";
import { formatDateTime } from "../../utils/format";

const CATEGORY_LABELS = {
  new_requirement: "New Requirement",
  modified_requirement: "Modified Requirement",
  removed_requirement: "Removed Requirement",
  conflicting_instruction: "Conflicting Instruction",
  deadline_change: "Deadline Change",
  deliverable_change: "Deliverable Change",
  commitment_change: "Commitment Change",
};

function AlertDecisionCard({ alert, projectId, onDecided, onError, onNotice }) {
  const [editing, setEditing] = useState(false);
  const [value, setValue] = useState(alert.resolved_value || alert.new_statement);
  const [dateText, setDateText] = useState(alert.resolved_date_text || "");
  const [note, setNote] = useState(alert.resolution_note || "");
  const [busy, setBusy] = useState(false);

  const isPending = alert.status === "pending";
  const isConflict = alert.alert_kind === "conflict";

  async function submitDecision(action, choice = "use_new") {
    setBusy(true);
    try {
      await api.decideChangeAlert(projectId, alert.id, {
        action,
        choice,
        resolved_value: action === "edit_approve" ? value.trim() : null,
        resolved_date_text: dateText.trim() || null,
        resolution_note: note.trim() || null,
      });
      setEditing(false);
      if (onNotice) {
        onNotice(
          action === "reject"
            ? "Alert rejected — approved project records remain unchanged."
            : choice === "keep_existing"
            ? "Conflict resolved by keeping the existing approved value."
            : "Change approved and applied with audit history recorded."
        );
      }
      await onDecided();
    } catch (err) {
      if (onError) onError(err.message || "Failed to save decision.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div
      className={`rounded-lg border bg-white p-4 ${
        isPending
          ? isConflict
            ? "border-rose-200"
            : "border-amber-200"
          : "border-zinc-200"
      }`}
    >
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-1.5">
            <span
              className={`rounded-md border px-2 py-0.5 text-[10px] font-semibold uppercase ${
                isConflict
                  ? "border-rose-200 bg-rose-50 text-rose-700"
                  : "border-amber-200 bg-amber-50 text-amber-800"
              }`}
            >
              {isConflict ? "Conflict" : "Scope Change"}
            </span>
            <span className="rounded bg-zinc-100 px-1.5 py-0.5 text-[10px] font-medium text-zinc-700">
              {CATEGORY_LABELS[alert.change_category] || alert.change_category}
            </span>
            <span className="rounded bg-zinc-100 px-1.5 py-0.5 text-[10px] font-medium uppercase text-zinc-500">
              {alert.detection_method}
            </span>
            <span
              className={`rounded px-1.5 py-0.5 text-[10px] font-medium capitalize ${
                alert.severity === "high"
                  ? "bg-rose-50 text-rose-700"
                  : "bg-zinc-100 text-zinc-600"
              }`}
            >
              {alert.severity} severity
            </span>
          </div>
          <h4 className="text-sm font-semibold text-navy-900">{alert.title}</h4>
          <p className="text-xs text-zinc-600">{alert.summary}</p>
        </div>

        <span
          className={`shrink-0 rounded-md px-2 py-0.5 text-[11px] font-medium capitalize ${
            alert.status === "pending"
              ? "bg-amber-50 text-amber-800"
              : alert.status === "rejected"
              ? "bg-zinc-100 text-zinc-600"
              : "bg-emerald-50 text-emerald-700"
          }`}
        >
          {alert.status.replace("_", " ")}
        </span>
      </div>

      {/* Side-by-side comparison */}
      <div className="mt-3 grid gap-3 sm:grid-cols-2">
        <div className="rounded-md border border-zinc-200 bg-zinc-50 p-3 text-xs">
          <p className="text-[10px] font-semibold uppercase tracking-wider text-zinc-400">
            Previously Approved {alert.existing_entity_type ? `(${alert.existing_entity_type})` : ""}
          </p>
          <p className="mt-1 text-zinc-800">{alert.existing_statement || "Baseline approved scope"}</p>
          {(alert.existing_source_title || alert.existing_date_label) && (
            <p className="mt-1.5 text-[11px] text-zinc-500">
              {alert.existing_source_title || ""}
              {alert.existing_date_label ? ` · ${alert.existing_date_label}` : ""}
            </p>
          )}
          {alert.existing_quote && (
            <blockquote className="mt-1.5 border-l-2 border-zinc-300 pl-2 italic text-zinc-600">
              &ldquo;{alert.existing_quote}&rdquo;
            </blockquote>
          )}
        </div>

        <div className="rounded-md border border-amber-200 bg-amber-50/40 p-3 text-xs">
          <p className="text-[10px] font-semibold uppercase tracking-wider text-amber-800">
            New Communication ({alert.new_source_title || alert.new_source_type || "Source"})
          </p>
          <p className="mt-1 text-navy-900">{alert.new_statement}</p>
          {(alert.new_speaker || alert.new_date_label) && (
            <p className="mt-1.5 text-[11px] text-zinc-600">
              {alert.new_speaker || "Unknown speaker"}
              {alert.new_date_label ? ` · ${alert.new_date_label}` : ""}
            </p>
          )}
          {alert.new_quote && alert.new_quote !== alert.new_statement && (
            <blockquote className="mt-1.5 border-l-2 border-amber-400 pl-2 italic text-zinc-700">
              &ldquo;{alert.new_quote}&rdquo;
            </blockquote>
          )}
        </div>
      </div>

      <div className="mt-2.5 flex flex-wrap gap-x-4 gap-y-1 text-[11px] text-zinc-600">
        <span><strong>Reason:</strong> {alert.reason}</span>
        {alert.impact_assessment && (
          <span><strong>Impact:</strong> {alert.impact_assessment}</span>
        )}
      </div>

      {isPending ? (
        <div className="mt-3 space-y-2.5 border-t border-zinc-100 pt-3">
          {editing && (
            <div className="grid gap-2.5 sm:grid-cols-2">
              <div className="sm:col-span-2">
                <label className="form-label">Approved Statement</label>
                <textarea
                  rows={2}
                  className="form-input text-xs"
                  value={value}
                  onChange={(e) => setValue(e.target.value)}
                />
              </div>
              {alert.change_category === "deadline_change" && (
                <div>
                  <label className="form-label">Confirmed Date (YYYY-MM-DD)</label>
                  <input
                    className="form-input text-xs"
                    value={dateText}
                    onChange={(e) => setDateText(e.target.value)}
                    placeholder="e.g., 2027-01-20"
                  />
                </div>
              )}
              <div className={alert.change_category === "deadline_change" ? "" : "sm:col-span-2"}>
                <label className="form-label">Decision Note (audit trail)</label>
                <input
                  className="form-input text-xs"
                  value={note}
                  onChange={(e) => setNote(e.target.value)}
                  placeholder="Reason for approval or edit..."
                />
              </div>
            </div>
          )}

          <div className="flex flex-wrap gap-2">
            {editing ? (
              <>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => submitDecision("edit_approve", "use_new")}
                  className="btn-primary px-3 py-1.5 text-xs"
                >
                  <CheckCircle2 className="h-3.5 w-3.5" /> Save &amp; Approve
                </button>
                <button type="button" onClick={() => setEditing(false)} className="btn-secondary px-2.5 py-1.5 text-xs">
                  Cancel
                </button>
              </>
            ) : (
              <>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => submitDecision("approve", "use_new")}
                  className="inline-flex items-center gap-1.5 rounded-md bg-emerald-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-emerald-700 disabled:opacity-50"
                >
                  <CheckCircle2 className="h-3.5 w-3.5" /> Approve New Change
                </button>
                {isConflict && alert.existing_statement && (
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => submitDecision("approve", "keep_existing")}
                    className="btn-secondary px-2.5 py-1.5 text-xs"
                  >
                    <ShieldCheck className="h-3.5 w-3.5" /> Keep Existing
                  </button>
                )}
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => setEditing(true)}
                  className="btn-secondary px-2.5 py-1.5 text-xs"
                >
                  <Edit3 className="h-3.5 w-3.5" /> Edit &amp; Approve
                </button>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => submitDecision("reject", "keep_existing")}
                  className="btn-secondary px-2.5 py-1.5 text-xs text-zinc-500"
                >
                  <XCircle className="h-3.5 w-3.5" /> Reject
                </button>
              </>
            )}
          </div>
        </div>
      ) : (
        <div className="mt-2.5 border-t border-zinc-100 pt-2 text-[11px] text-zinc-500">
          Resolved by <strong>{alert.resolved_by || "Workspace Owner"}</strong>
          {alert.resolved_at ? ` · ${formatDateTime(alert.resolved_at)}` : ""}
          {alert.resolution_note ? ` — "${alert.resolution_note}"` : ""}
        </div>
      )}
    </div>
  );
}

export default function ScopeConflictsPanel({ projectId, onDataChanged }) {
  const [view, setView] = useState("alerts"); // alerts | audit
  const [kindFilter, setKindFilter] = useState("all");
  const [statusFilter, setStatusFilter] = useState("all");
  const [alerts, setAlerts] = useState([]);
  const [auditLogs, setAuditLogs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [scanning, setScanning] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const loadData = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [alertList, logs] = await Promise.all([
        api.listChangeAlerts(projectId, { kind: kindFilter, status: statusFilter }),
        api.listAuditLogs(projectId, 100),
      ]);
      setAlerts(alertList || []);
      setAuditLogs(logs || []);
    } catch (err) {
      setError(err.message || "Could not load scope changes and conflicts.");
    } finally {
      setLoading(false);
    }
  }, [projectId, kindFilter, statusFilter]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  async function handleRunScan() {
    setScanning(true);
    setError("");
    setNotice("");
    try {
      const res = await api.detectProjectChanges(projectId);
      setNotice(`${res.message} (Method: ${res.detection_method})`);
      await loadData();
      if (onDataChanged) onDataChanged();
    } catch (err) {
      setError(err.message || "Scope change detection failed.");
    } finally {
      setScanning(false);
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="text-sm font-semibold text-navy-900">
            Scope Changes, Conflicts &amp; Audit Trail
          </h3>
          <p className="text-xs text-zinc-500">
            AI flags potential scope changes and conflicting instructions — nothing approved changes without your sign-off.
          </p>
        </div>

        <button
          type="button"
          onClick={handleRunScan}
          disabled={scanning}
          className="btn-primary px-3 py-1.5 text-xs"
        >
          {scanning ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Sparkles className="h-3.5 w-3.5" />}
          {scanning ? "Scanning..." : "Scan for Changes & Conflicts"}
        </button>
      </div>

      {notice && <AlertBanner variant="success" message={notice} onDismiss={() => setNotice("")} />}
      {error && <AlertBanner variant="error" message={error} onDismiss={() => setError("")} />}

      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="inline-flex rounded-md border border-zinc-200 bg-white p-0.5">
          <button
            type="button"
            onClick={() => setView("alerts")}
            className={`inline-flex items-center gap-1.5 rounded px-3 py-1 text-xs font-medium ${
              view === "alerts" ? "bg-navy-900 text-white" : "text-zinc-600 hover:text-navy-900"
            }`}
          >
            <GitCompare className="h-3.5 w-3.5" /> Alerts ({alerts.length})
          </button>
          <button
            type="button"
            onClick={() => setView("audit")}
            className={`inline-flex items-center gap-1.5 rounded px-3 py-1 text-xs font-medium ${
              view === "audit" ? "bg-navy-900 text-white" : "text-zinc-600 hover:text-navy-900"
            }`}
          >
            <History className="h-3.5 w-3.5" /> Audit Trail ({auditLogs.length})
          </button>
        </div>

        {view === "alerts" && (
          <div className="flex gap-2">
            <select className="form-input w-auto py-1 text-xs" value={kindFilter} onChange={(e) => setKindFilter(e.target.value)}>
              <option value="all">All types</option>
              <option value="scope_change">Scope changes</option>
              <option value="conflict">Conflicts</option>
            </select>
            <select className="form-input w-auto py-1 text-xs" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
              <option value="all">All statuses</option>
              <option value="pending">Pending</option>
              <option value="approved">Approved</option>
              <option value="edited_approved">Edited &amp; Approved</option>
              <option value="rejected">Rejected</option>
            </select>
          </div>
        )}
      </div>

      {loading ? (
        <div className="h-28 animate-pulse rounded-lg bg-zinc-100" />
      ) : view === "alerts" ? (
        alerts.length === 0 ? (
          <EmptyState
            icon={AlertTriangle}
            title="No scope changes or conflicts flagged"
            description="Click 'Scan for Changes & Conflicts' after adding meeting transcripts, audio recordings, or WhatsApp chats."
          />
        ) : (
          <div className="space-y-3">
            {alerts.map((alert) => (
              <AlertDecisionCard
                key={alert.id}
                alert={alert}
                projectId={projectId}
                onDecided={async () => {
                  await loadData();
                  if (onDataChanged) onDataChanged();
                }}
                onError={setError}
                onNotice={setNotice}
              />
            ))}
          </div>
        )
      ) : auditLogs.length === 0 ? (
        <EmptyState
          icon={History}
          title="No audit history yet"
          description="Every approval, edit, rejection, and conflict resolution will be logged here permanently."
        />
      ) : (
        <div className="space-y-2">
          {auditLogs.map((log) => (
            <div key={log.id} className="rounded-lg border border-zinc-200 bg-white p-3 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-semibold text-navy-900">
                  {log.action.replace(/_/g, " ")} · {log.entity_type}
                  {log.entity_id ? ` #${log.entity_id}` : ""}
                </span>
                <span className="text-[11px] text-zinc-400">
                  {log.actor_name} · {formatDateTime(log.created_at)}
                </span>
              </div>
              {log.previous_value && (
                <p className="mt-1 text-zinc-500">
                  <strong>Before:</strong> {log.previous_value}
                </p>
              )}
              {log.new_value && (
                <p className="mt-0.5 text-zinc-700">
                  <strong>After:</strong> {log.new_value}
                </p>
              )}
              {log.note && <p className="mt-0.5 italic text-zinc-500">{log.note}</p>}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
