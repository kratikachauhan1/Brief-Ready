import { useCallback, useEffect, useState } from "react";
import {
  CheckCircle2,
  Cpu,
  Database,
  Download,
  HardDrive,
  Loader2,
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
  const [modelStatus, setModelStatus] = useState(null);
  const [preparingModel, setPreparingModel] = useState(false);
  const [txConfig, setTxConfig] = useState(null);
  const [statusMessage, setStatusMessage] = useState("");
  const [error, setError] = useState("");

  const loadTranscriptionInfo = useCallback(async () => {
    try {
      const [cfg, mst] = await Promise.all([
        api.getTranscriptionConfig().catch(() => null),
        api.getWhisperModelStatus().catch(() => null),
      ]);
      if (cfg) setTxConfig(cfg);
      if (mst) setModelStatus(mst);
    } catch {}
  }, []);

  useEffect(() => {
    loadTranscriptionInfo();
  }, [loadTranscriptionInfo]);

  useEffect(() => {
    if (!modelStatus) return;
    if (!["checking", "downloading", "verifying"].includes(modelStatus.status)) return;
    const t = setInterval(loadTranscriptionInfo, 2000);
    return () => clearInterval(t);
  }, [modelStatus?.status, loadTranscriptionInfo]);

  async function handleTestConnection() {
    setChecking(true);
    setError("");
    setStatusMessage("");
    try {
      const data = await onRefreshHealth();
      if (data?.status === "ok") {
        setStatusMessage("Connected to local FastAPI backend and SQLite database.");
      } else {
        setError("Backend responded, but database status is degraded.");
      }
      await loadTranscriptionInfo();
    } catch (err) {
      setError(err.message || "Unable to connect to the local backend.");
    } finally {
      setChecking(false);
    }
  }

  async function handlePrepareModel() {
    setPreparingModel(true);
    setError("");
    setStatusMessage("");
    try {
      const res = await api.prepareWhisperModel();
      setModelStatus(res);
      setStatusMessage("Started local Faster-Whisper model download & verification.");
    } catch (err) {
      setError(err.message || "Could not start model download.");
    } finally {
      setPreparingModel(false);
    }
  }

  async function handleExportProjects() {
    setExporting(true);
    setError("");
    setStatusMessage("");
    try {
      const summaries = await api.listProjects();
      const details = await Promise.all(summaries.map((item) => api.getProject(item.id)));
      const blob = new Blob([JSON.stringify(details, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `briefready-projects-${new Date().toISOString().slice(0, 10)}.json`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
      setStatusMessage(`Exported ${details.length} project${details.length === 1 ? "" : "s"} to JSON.`);
    } catch (err) {
      setError(err.message || "Failed to export projects.");
    } finally {
      setExporting(false);
    }
  }

  const isHealthy = health?.status === "ok" && health?.database === "connected";
  const modelBusy = ["checking", "downloading", "verifying"].includes(modelStatus?.status);

  return (
    <div className="max-w-3xl space-y-5">
      {statusMessage && (
        <AlertBanner variant="success" message={statusMessage} onDismiss={() => setStatusMessage("")} />
      )}
      {error && (
        <AlertBanner variant="error" message={error} onDismiss={() => setError("")} />
      )}

      {/* Backend Health */}
      <section className="surface-card overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-zinc-100 px-5 py-4">
          <div className="flex items-center gap-2.5">
            <Server className="h-4 w-4 text-zinc-500" />
            <div>
              <h2 className="text-sm font-semibold text-navy-900">Local Backend &amp; Database</h2>
              <p className="text-xs text-zinc-400">FastAPI service and SQLite connectivity</p>
            </div>
          </div>
          <button type="button" onClick={handleTestConnection} disabled={checking} className="btn-secondary px-3 py-1.5 text-xs">
            <RefreshCw className={`h-3.5 w-3.5 ${checking ? "animate-spin" : ""}`} />
            Check Status
          </button>
        </div>

        <div className="grid gap-4 p-5 text-xs sm:grid-cols-2">
          <div>
            <p className="text-zinc-400">API Base URL</p>
            <p className="mt-1 font-mono font-medium text-navy-900">{API_BASE_URL}</p>
          </div>
          <div>
            <p className="text-zinc-400">Status</p>
            <p className={`mt-1 inline-flex items-center gap-1.5 font-medium ${isHealthy ? "text-emerald-700" : "text-rose-600"}`}>
              <CheckCircle2 className="h-3.5 w-3.5" />
              {isHealthy ? "Connected" : "Offline"}
            </p>
          </div>
          <div>
            <p className="text-zinc-400">Version</p>
            <p className="mt-1 font-medium text-navy-900">
              {health ? `${health.service} v${health.version}` : "Unavailable"}
            </p>
          </div>
          <div>
            <p className="text-zinc-400">Last Checked</p>
            <p className="mt-1 text-zinc-700">
              {health?.timestamp ? formatDateTime(health.timestamp) : "—"}
            </p>
          </div>
        </div>
      </section>

      {/* Groq Audio Transcription Status */}
      <section className="surface-card overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-zinc-100 px-5 py-4">
          <div className="flex items-center gap-2.5">
            <Cpu className="h-4 w-4 text-zinc-500" />
            <div>
              <h2 className="text-sm font-semibold text-navy-900">Audio Transcription (Groq Whisper)</h2>
              <p className="text-xs text-zinc-400">
                Server-side post-call &amp; Meet recording transcription. API keys remain strictly on the backend.
              </p>
            </div>
          </div>
          <span
            className={`rounded-md border px-2 py-0.5 text-[11px] font-medium ${
              txConfig?.stt_provider === "groq"
                ? txConfig.groq_configured
                  ? "border-emerald-200 bg-emerald-50 text-emerald-700"
                  : "border-amber-200 bg-amber-50 text-amber-800"
                : "border-zinc-200 bg-zinc-50 text-zinc-600"
            }`}
          >
            {txConfig?.stt_provider === "groq"
              ? txConfig.groq_configured
                ? "Groq Configured"
                : "Key Missing"
              : `Using ${txConfig?.stt_provider || "local"}`}
          </span>
        </div>

        <div className="grid gap-4 p-5 text-xs sm:grid-cols-3">
          <div>
            <p className="text-zinc-400">Active Provider</p>
            <p className="mt-0.5 font-mono font-medium text-navy-900">
              {txConfig?.stt_provider || "groq"}
            </p>
          </div>
          <div>
            <p className="text-zinc-400">Model</p>
            <p className="mt-0.5 font-mono font-medium text-navy-900">
              {txConfig?.stt_provider === "groq"
                ? txConfig?.groq_model || txConfig?.stt_model || "whisper-large-v3"
                : txConfig?.stt_model || "small"}
            </p>
          </div>
          <div>
            <p className="text-zinc-400">Language / Auto-Chunk</p>
            <p className="mt-0.5 font-medium text-navy-900">
              {txConfig?.language || "auto"} · {txConfig?.groq_max_file_mb || 20} MB max/chunk
            </p>
          </div>
        </div>
      </section>

      {/* Local Faster-Whisper Model Bootstrap */}
      <section className="surface-card overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-zinc-100 px-5 py-4">
          <div className="flex items-center gap-2.5">
            <Cpu className="h-4 w-4 text-zinc-500" />
            <div>
              <h2 className="text-sm font-semibold text-navy-900">Local Faster-Whisper Model</h2>
              <p className="text-xs text-zinc-400">
                Post-meeting transcription runs locally. Model weights are cached locally and never committed to Git.
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={handlePrepareModel}
            disabled={
              preparingModel ||
              modelBusy ||
              modelStatus?.status === "disabled_on_cloud" ||
              !modelStatus?.faster_whisper_installed
            }
            className="btn-primary px-3 py-1.5 text-xs"
          >
            {modelBusy || preparingModel ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <HardDrive className="h-3.5 w-3.5" />
            )}
            {modelStatus?.status === "disabled_on_cloud"
              ? "Local Only"
              : modelStatus?.model_cached
                ? "Verify Model"
                : "Download Model"}
          </button>
        </div>

        <div className="space-y-3 p-5 text-xs">
          <div className="grid gap-4 sm:grid-cols-3">
            <div>
              <p className="text-zinc-400">Model</p>
              <p className="mt-0.5 font-mono font-medium text-navy-900">
                {modelStatus?.model_name || txConfig?.stt_model || "small"}
              </p>
            </div>
            <div>
              <p className="text-zinc-400">Device / Precision</p>
              <p className="mt-0.5 font-mono font-medium text-navy-900">
                {modelStatus ? `${modelStatus.device} / ${modelStatus.compute_type}` : "—"}
              </p>
            </div>
            <div>
              <p className="text-zinc-400">Free Disk</p>
              <p className="mt-0.5 font-medium tabular-nums text-navy-900">
                {modelStatus ? `${(modelStatus.free_disk_mb / 1024).toFixed(1)} GB` : "—"}
              </p>
            </div>
          </div>

          <div className="rounded-md border border-zinc-200 bg-zinc-50 px-3.5 py-2.5 text-zinc-700">
            <span className="font-medium capitalize text-navy-900">
              {modelStatus?.status ? modelStatus.status.replace(/_/g, " ") : "Checking..."}:
            </span>{" "}
            {modelStatus?.message || "Fetching local transcription status..."}
            {modelStatus?.model_dir && (
              <p className="mt-1 font-mono text-[11px] text-zinc-400">
                Cache: {modelStatus.model_dir}
              </p>
            )}
          </div>
        </div>
      </section>

      {/* External API Notice (Gemini) */}
      <section className="surface-card p-5">
        <div className="flex items-start gap-2.5">
          <Shield className="mt-0.5 h-4 w-4 shrink-0 text-zinc-500" />
          <div className="text-xs leading-relaxed text-zinc-600">
            <p className="font-semibold text-navy-900">
              Gemini Analysis: {txConfig?.gemini_configured ? "Configured" : "Not configured"}
            </p>
            <p className="mt-1">
              Audio transcription via <strong>Groq Whisper</strong> (<code>GROQ_API_KEY</code>) and transcript/requirement analysis via <strong>Google Gemini API</strong> (<code>GEMINI_API_KEY</code>) run strictly server-side from <code>backend/.env</code> (or host environment variables). API keys are never sent to the browser or Chrome extension. If unavailable, original recordings and transcripts remain saved safely for retry.
            </p>
          </div>
        </div>
      </section>

      {/* Export */}
      <section className="surface-card flex flex-wrap items-center justify-between gap-4 p-5">
        <div className="flex items-center gap-2.5">
          <Database className="h-4 w-4 text-zinc-500" />
          <div>
            <h2 className="text-sm font-semibold text-navy-900">Workspace Export</h2>
            <p className="text-xs text-zinc-400">Download all projects, sources, and requirements as JSON</p>
          </div>
        </div>
        <button type="button" onClick={handleExportProjects} disabled={exporting} className="btn-secondary px-3 py-1.5 text-xs">
          <Download className="h-3.5 w-3.5" />
          {exporting ? "Exporting..." : "Export JSON"}
        </button>
      </section>
    </div>
  );
}
