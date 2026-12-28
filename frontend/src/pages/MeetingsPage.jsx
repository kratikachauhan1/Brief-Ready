import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  CalendarClock,
  Check,
  Copy,
  ExternalLink,
  FileAudio,
  HelpCircle,
  KeyRound,
  Plus,
  RefreshCw,
  Trash2,
  Users,
  Video,
} from "lucide-react";
import { api } from "../api/client";
import ScheduleMeetingModal from "../components/meetings/ScheduleMeetingModal";
import AlertBanner from "../components/ui/AlertBanner";
import EmptyState from "../components/ui/EmptyState";
import { formatDateTime } from "../utils/format";

const MEETING_STATUS_META = {
  scheduled: { label: "Scheduled", classes: "bg-zinc-100 text-zinc-700 border-zinc-200" },
  in_progress: { label: "In Progress", classes: "bg-amber-50 text-amber-800 border-amber-200" },
  completed: { label: "Completed", classes: "bg-emerald-50 text-emerald-700 border-emerald-200" },
  cancelled: { label: "Cancelled", classes: "bg-zinc-50 text-zinc-500 border-zinc-200" },
};

const TX_BADGE = {
  not_started: { label: "Not recorded", cls: "text-zinc-400" },
  queued: { label: "Queued", cls: "text-brand-700" },
  processing: { label: "Transcribing", cls: "text-brand-700" },
  completed: { label: "Transcript ready", cls: "text-emerald-700" },
  failed: { label: "Failed", cls: "text-rose-600" },
};

export default function MeetingsPage() {
  const [meetings, setMeetings] = useState([]);
  const [googleStatus, setGoogleStatus] = useState(null);
  const [txConfig, setTxConfig] = useState(null);
  const [modelStatus, setModelStatus] = useState(null);
  const [devices, setDevices] = useState([]);
  const [pairingCode, setPairingCode] = useState(null);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [copiedId, setCopiedId] = useState(null);
  const [refreshingId, setRefreshingId] = useState(null);
  const [reconnecting, setReconnecting] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const loadData = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [mList, st, cfg, modelSt, devList] = await Promise.all([
        api.listMeetings(),
        api.getGoogleMeetStatus().catch(() => null),
        api.getTranscriptionConfig().catch(() => null),
        api.getWhisperModelStatus().catch(() => null),
        api.listExtensionDevices().catch(() => []),
      ]);
      setMeetings(mList || []);
      setGoogleStatus(st);
      setTxConfig(cfg);
      setModelStatus(modelSt);
      setDevices((devList || []).filter((d) => !d.revoked_at));
    } catch (err) {
      setError(err.message || "Could not load meetings.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  async function handleReconnect() {
    setReconnecting(true);
    try {
      const { auth_url } = await api.getGoogleMeetAuthUrl();
      if (auth_url) window.location.href = auth_url;
    } catch (err) {
      setReconnecting(false);
      setError(err.message || "Failed to start Google reconnect.");
    }
  }

  async function handleCopyLink(meeting) {
    if (!meeting.meet_link) return;
    try {
      await navigator.clipboard.writeText(meeting.meet_link);
      setCopiedId(meeting.id);
      setTimeout(() => setCopiedId((prev) => (prev === meeting.id ? null : prev)), 2000);
    } catch {
      setNotice(`Meet link: ${meeting.meet_link}`);
    }
  }

  async function handleRefreshLink(meeting) {
    setRefreshingId(meeting.id);
    setError("");
    try {
      await api.refreshMeetingLink(meeting.id);
      setNotice(`Checked Google Calendar for "${meeting.title}".`);
      await loadData();
    } catch (err) {
      setError(err.message || "Could not refresh Meet link.");
    } finally {
      setRefreshingId(null);
    }
  }

  async function handleGeneratePairingCode() {
    setError("");
    try {
      const res = await api.createExtensionPairingCode();
      setPairingCode(res);
    } catch (err) {
      setError(err.message || "Could not generate pairing code.");
    }
  }

  async function handleRevokeDevice(id) {
    try {
      await api.revokeExtensionDevice(id);
      setNotice("Revoked extension device.");
      await loadData();
    } catch (err) {
      setError(err.message || "Failed to revoke device.");
    }
  }

  async function handleDelete(meeting) {
    if (!window.confirm(`Delete meeting "${meeting.title}" from BriefReady?`)) return;
    try {
      await api.deleteMeeting(meeting.id);
      setNotice(`Deleted meeting "${meeting.title}".`);
      await loadData();
    } catch (err) {
      setError(err.message || "Failed to delete meeting.");
    }
  }

  return (
    <div className="space-y-5">
      {notice && <AlertBanner variant="success" message={notice} onDismiss={() => setNotice("")} />}
      {error && <AlertBanner variant="error" message={error} onDismiss={() => setError("")} />}

      {googleStatus?.needs_reconnect && (
        <AlertBanner
          variant="info"
          title="Reconnect Google to enable Calendar Meet scheduling"
          message="Your existing Google token is read-only. Reconnect once in Google Meet settings to grant calendar.events scope."
        />
      )}

      {/* Subtle Meeting Intelligence Pipeline Overview */}
      <div className="surface-card flex flex-wrap items-center justify-between gap-4 px-5 py-3.5 text-xs">
        <div className="flex flex-wrap items-center gap-1.5 text-zinc-500">
          {["Meeting", "Recording", "Transcript", "AI Analysis", "Review", "Approval", "Project Updates"].map(
            (step, idx, arr) => (
              <span key={step} className="inline-flex items-center gap-1.5">
                <span className="font-medium text-zinc-700">{step}</span>
                {idx < arr.length - 1 && <span className="text-zinc-300">→</span>}
              </span>
            )
          )}
        </div>
        <Link
          to="/help/extension"
          className="inline-flex items-center gap-1 font-medium text-zinc-600 hover:text-navy-900"
        >
          <HelpCircle className="h-3.5 w-3.5" /> Extension setup
        </Link>
      </div>

      {/* Extension Pairing & Local Model Readiness */}
      <div className="surface-card flex flex-col gap-4 p-5 lg:flex-row lg:items-center lg:justify-between">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="text-sm font-semibold text-navy-900">
              Chrome Extension &amp; Audio Transcription
            </h2>
            {txConfig?.stt_provider === "groq" ? (
              <span
                className={`rounded-md border px-2 py-0.5 text-[11px] font-medium ${
                  txConfig.groq_configured
                    ? "border-emerald-200 bg-emerald-50 text-emerald-700"
                    : "border-amber-200 bg-amber-50 text-amber-800"
                }`}
              >
                {txConfig.groq_configured
                  ? `Groq ${txConfig.stt_model} ready`
                  : "GROQ_API_KEY missing"}
              </span>
            ) : (
              <span
                className={`rounded-md border px-2 py-0.5 text-[11px] font-medium ${
                  modelStatus?.status === "ready"
                    ? "border-emerald-200 bg-emerald-50 text-emerald-700"
                    : modelStatus?.faster_whisper_installed
                    ? "border-zinc-200 bg-zinc-50 text-zinc-700"
                    : "border-amber-200 bg-amber-50 text-amber-800"
                }`}
              >
                {modelStatus?.status === "ready"
                  ? `Whisper ${modelStatus.model_name} ready`
                  : modelStatus?.faster_whisper_installed
                  ? `Whisper ${modelStatus.model_name} (${modelStatus.status.replace(/_/g, " ")})`
                  : "Faster-Whisper not installed"}
              </span>
            )}
          </div>
          <p className="text-xs text-zinc-500">
            Paired extensions: <strong className="text-zinc-700">{devices.length}</strong>
            {" · "}
            {txConfig?.stt_provider === "groq"
              ? "Audio is transcribed post-meeting securely via backend Groq Whisper API."
              : "Audio is transcribed locally after the meeting ends."}
            {txConfig?.stt_provider === "groq"
              ? !txConfig.groq_configured && (
                  <>
                    {" "}Check setup in{" "}
                    <Link to="/settings" className="font-medium text-brand-700 hover:underline">
                      Settings
                    </Link>
                    .
                  </>
                )
              : modelStatus && modelStatus.status !== "ready" && (
                  <>
                    {" "}Manage model download in{" "}
                    <Link to="/settings" className="font-medium text-brand-700 hover:underline">
                      Settings
                    </Link>
                    .
                  </>
                )}
          </p>
          {devices.length > 0 && (
            <div className="flex flex-wrap gap-1.5 pt-1">
              {devices.map((d) => (
                <span
                  key={d.id}
                  className="inline-flex items-center gap-1.5 rounded-md border border-zinc-200 bg-zinc-50 px-2 py-0.5 text-[11px] text-zinc-700"
                >
                  {d.label} #{d.id}
                  <button
                    type="button"
                    onClick={() => handleRevokeDevice(d.id)}
                    className="font-medium text-rose-600 hover:underline"
                  >
                    Revoke
                  </button>
                </span>
              ))}
            </div>
          )}
        </div>

        <div className="flex shrink-0 flex-wrap items-center gap-2">
          {pairingCode && (
            <div className="rounded-md border border-zinc-200 bg-zinc-50 px-3 py-1.5 text-center">
              <p className="text-[10px] font-medium uppercase tracking-wide text-zinc-400">
                Pairing Code
              </p>
              <p className="font-mono text-sm font-semibold tracking-widest text-navy-900">
                {pairingCode.code}
              </p>
            </div>
          )}
          <button
            type="button"
            onClick={handleGeneratePairingCode}
            className="btn-secondary px-3 py-1.5 text-xs"
          >
            <KeyRound className="h-3.5 w-3.5 text-zinc-500" />
            Pair Extension
          </button>
        </div>
      </div>

      {/* Header bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
        <h2 className="text-sm font-semibold text-navy-900">
          Meetings ({loading ? "…" : meetings.length})
        </h2>
        <div className="flex flex-wrap items-center gap-2">
          {googleStatus?.needs_reconnect && (
            <button
              type="button"
              onClick={handleReconnect}
              disabled={reconnecting}
              className="btn-secondary px-3 py-1.5 text-xs"
            >
              Reconnect Google
            </button>
          )}
          <Link to="/integrations/google-meet" className="btn-secondary px-3 py-1.5 text-xs">
            <Video className="h-3.5 w-3.5 text-zinc-500" />
            Import Transcript
          </Link>
          <button
            type="button"
            onClick={() => setModalOpen(true)}
            className="btn-primary px-3 py-1.5 text-xs"
          >
            <Plus className="h-3.5 w-3.5" />
            Schedule Meeting
          </button>
        </div>
      </div>

      {loading ? (
        <div className="space-y-2.5">
          {[1, 2, 3].map((i) => (
            <div key={i} className="h-20 animate-pulse rounded-lg bg-zinc-200/60" />
          ))}
        </div>
      ) : meetings.length === 0 ? (
        <div className="surface-card p-6">
          <EmptyState
            icon={CalendarClock}
            title="No meetings yet"
            description="Schedule a Google Meet call linked to a client and project to record audio or attach transcripts."
            action={
              <button type="button" onClick={() => setModalOpen(true)} className="btn-primary text-xs">
                <Plus className="h-3.5 w-3.5" /> Schedule First Meeting
              </button>
            }
          />
        </div>
      ) : (
        <div className="surface-card divide-y divide-zinc-100 overflow-hidden">
          {meetings.map((m) => {
            const stMeta = MEETING_STATUS_META[m.status] || MEETING_STATUS_META.scheduled;
            const txMeta = TX_BADGE[m.transcription_status] || TX_BADGE.not_started;
            return (
              <div
                key={m.id}
                className="flex flex-col justify-between gap-3 px-5 py-4 transition-colors hover:bg-zinc-50/60 sm:flex-row sm:items-center"
              >
                <div className="min-w-0 space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <Link
                      to={`/meetings/${m.id}`}
                      className="text-sm font-semibold text-navy-900 hover:text-brand-700"
                    >
                      {m.title}
                    </Link>
                    <span className={`rounded-md border px-1.5 py-0.5 text-[11px] font-medium ${stMeta.classes}`}>
                      {stMeta.label}
                    </span>
                    <span className={`text-[11px] font-medium ${txMeta.cls}`}>
                      {txMeta.label}
                    </span>
                  </div>
                  <div className="flex flex-wrap items-center gap-2.5 text-xs text-zinc-500">
                    <Link to={`/projects/${m.project_id}`} className="font-medium text-zinc-700 hover:text-brand-700">
                      {m.project_name}
                    </Link>
                    {m.client_id && (
                      <>
                        <span className="text-zinc-300">·</span>
                        <Link to={`/clients/${m.client_id}`} className="hover:text-navy-900">
                          {m.client_name}
                        </Link>
                      </>
                    )}
                    <span className="text-zinc-300">·</span>
                    <span className="tabular-nums">{formatDateTime(m.start_time)}</span>
                    {m.attendees?.length > 0 && (
                      <>
                        <span className="text-zinc-300">·</span>
                        <span className="inline-flex items-center gap-1">
                          <Users className="h-3 w-3" /> {m.attendees.length}
                        </span>
                      </>
                    )}
                  </div>
                </div>

                <div className="flex shrink-0 flex-wrap items-center gap-1.5">
                  <Link to={`/meetings/${m.id}`} className="btn-secondary px-2.5 py-1.5 text-xs">
                    <FileAudio className="h-3.5 w-3.5 text-zinc-500" />
                    Open
                  </Link>
                  {m.meet_link ? (
                    <>
                      <a
                        href={m.meet_link}
                        target="_blank"
                        rel="noreferrer"
                        className="btn-primary px-2.5 py-1.5 text-xs"
                      >
                        <ExternalLink className="h-3.5 w-3.5" />
                        Join
                      </a>
                      <button
                        type="button"
                        onClick={() => handleCopyLink(m)}
                        className="btn-secondary px-2 py-1.5 text-xs"
                        aria-label="Copy Meet link"
                      >
                        {copiedId === m.id ? (
                          <Check className="h-3.5 w-3.5 text-emerald-600" />
                        ) : (
                          <Copy className="h-3.5 w-3.5 text-zinc-500" />
                        )}
                      </button>
                    </>
                  ) : m.calendar_event_id ? (
                    <button
                      type="button"
                      onClick={() => handleRefreshLink(m)}
                      disabled={refreshingId === m.id}
                      className="btn-secondary px-2.5 py-1.5 text-xs"
                    >
                      <RefreshCw className={`h-3.5 w-3.5 ${refreshingId === m.id ? "animate-spin" : ""}`} />
                      Refresh
                    </button>
                  ) : null}

                  <button
                    type="button"
                    onClick={() => handleDelete(m)}
                    className="rounded-md border border-zinc-200 p-1.5 text-zinc-400 hover:border-rose-200 hover:bg-rose-50 hover:text-rose-600"
                    aria-label={`Delete ${m.title}`}
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}

      <ScheduleMeetingModal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        googleStatus={googleStatus}
        onScheduled={(created) => {
          setNotice(
            created.meet_link
              ? `Scheduled "${created.title}" with Google Meet link ready.`
              : `Scheduled "${created.title}".`
          );
          loadData();
        }}
      />
    </div>
  );
}
