import { useState } from "react";
import {
  CheckCircle2,
  Database,
  Download,
  RefreshCw,
  Server,
  Shield,
} from "lucide-react";
import { API_BASE_URL, api } from "../api/client";
import AlertBanner from "../components/ui/AlertBanner";
import { formatDateTime } from "../utils/format";

export default function SettingsPage({ health, onRefreshHealth }) {
  const [checking, setChecking] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [statusMessage, setStatusMessage] = useState("");
  const [error, setError] = useState("");

  async function handleTestConnection() {
    setChecking(true);
    setError("");
    setStatusMessage("");
    try {
      const data = await onRefreshHealth();
      if (data?.status === "ok") {
        setStatusMessage("Successfully reached FastAPI backend and SQLite database.");
      } else {
        setError("Backend responded, but database status is degraded.");
      }
    } catch (err) {
      setError(err.message || "Unable to connect to the backend API.");
    } finally {
      setChecking(false);
    }
  }

  async function handleExportProjects() {
    setExporting(true);
    setError("");
    setStatusMessage("");
    try {
      const summaries = await api.listProjects();
      const details = await Promise.all(
        summaries.map((item) => api.getProject(item.id))
      );
      const blob = new Blob([JSON.stringify(details, null, 2)], {
        type: "application/json",
      });
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `briefready-projects-${new Date().toISOString().slice(0, 10)}.json`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
      setStatusMessage(
        `Exported ${details.length} project${details.length === 1 ? "" : "s"} to JSON.`
      );
    } catch (err) {
      setError(err.message || "Failed to export projects.");
    } finally {
      setExporting(false);
    }
  }

  const isHealthy = health?.status === "ok" && health?.database === "connected";

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      {statusMessage && (
        <AlertBanner
          variant="success"
          message={statusMessage}
          onDismiss={() => setStatusMessage("")}
        />
      )}
      {error && (
        <AlertBanner
          variant="error"
          message={error}
          onDismiss={() => setError("")}
        />
      )}

      {/* Backend connection card */}
      <section className="surface-card p-6 sm:p-8">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
          <div className="flex items-start gap-3">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-navy-900 text-white">
              <Server className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-lg font-bold text-navy-900">
                Backend API Connection
              </h2>
              <p className="text-xs text-slate-500">
                Live health status from the FastAPI service and SQLite database
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={handleTestConnection}
            disabled={checking}
            className="btn-secondary shrink-0"
          >
            <RefreshCw className={`h-4 w-4 ${checking ? "animate-spin" : ""}`} />
            {checking ? "Checking..." : "Test Connection"}
          </button>
        </div>

        <div className="mt-6 grid gap-4 sm:grid-cols-2">
          <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">
              API Base URL
            </p>
            <p className="mt-1 break-all font-mono text-sm font-medium text-navy-900">
              {API_BASE_URL}
            </p>
          </div>
          <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">
              Health Status
            </p>
            <p
              className={`mt-1 inline-flex items-center gap-1.5 text-sm font-bold ${
                isHealthy ? "text-emerald-700" : "text-rose-600"
              }`}
            >
              <CheckCircle2 className="h-4 w-4" />
              {isHealthy ? "Healthy (DB connected)" : "Offline or unreachable"}
            </p>
          </div>
          <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">
              Service / Version
            </p>
            <p className="mt-1 text-sm font-semibold text-navy-900">
              {health ? `${health.service} v${health.version}` : "Unavailable"}
            </p>
          </div>
          <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">
              Last Checked
            </p>
            <p className="mt-1 text-sm font-medium text-navy-800">
              {health?.timestamp ? formatDateTime(health.timestamp) : "—"}
            </p>
          </div>
        </div>
      </section>

      {/* Database tables & export */}
      <section className="surface-card p-6 sm:p-8">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
          <div className="flex items-start gap-3">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-brand-600 text-white">
              <Database className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-lg font-bold text-navy-900">
                Database & Data Export
              </h2>
              <p className="text-xs text-slate-500">
                SQLite schema managed via SQLAlchemy ORM
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={handleExportProjects}
            disabled={exporting}
            className="btn-navy shrink-0"
          >
            <Download className="h-4 w-4" />
            {exporting ? "Exporting..." : "Export Projects JSON"}
          </button>
        </div>

        <div className="mt-5 flex flex-wrap gap-2">
          {[
            "projects",
            "sources",
            "requirements",
            "evidence_references",
            "approvals",
          ].map((table) => (
            <span
              key={table}
              className="rounded-lg border border-brand-200 bg-brand-50 px-3 py-1.5 font-mono text-xs font-semibold text-brand-800"
            >
              {table}
            </span>
          ))}
        </div>
      </section>

      {/* Scope note */}
      <section className="surface-card p-6">
        <div className="flex items-start gap-3">
          <Shield className="mt-0.5 h-5 w-5 shrink-0 text-brand-600" />
          <div>
            <h3 className="text-sm font-bold text-navy-900">
              Current Milestone Scope
            </h3>
            <p className="mt-1 text-xs leading-relaxed text-slate-600">
              This build covers the full-stack foundation: project CRUD, manual
              conversation persistence, SQLite models for future evidence-backed
              requirements and approvals, and a responsive dashboard. AI provider
              keys and Google Meet OAuth integration are reserved in{" "}
              <code>.env.example</code> for the next stage.
            </p>
          </div>
        </div>
      </section>
    </div>
  );
}
