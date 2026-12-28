import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  ArrowLeft,
  Check,
  CheckCircle2,
  Copy,
  ExternalLink,
  FileAudio,
  Loader2,
  RotateCcw,
  Sparkles,
  Upload,
  XCircle,
} from "lucide-react";
import { api } from "../api/client";
import AlertBanner from "../components/ui/AlertBanner";
import EmptyState from "../components/ui/EmptyState";
import { formatDateTime } from "../utils/format";

function formatElapsed(sec) {
  const s = Math.max(0, Math.floor(sec || 0));
  const h = Math.floor(s / 3600);
  const m = String(Math.floor((s % 3600) / 60)).padStart(2, "0");
  const rem = String(s % 60).padStart(2, "0");
  return h > 0 ? `${h}:${m}:${rem}` : `${m}:${rem}`;
}

function formatMs(ms) {
  return formatElapsed((ms || 0) / 1000);
}

const SUG_META = {
  requirement: { label: "Requirement", target: "Requirement" },
  decision: { label: "Decision", target: "Decision" },
  deliverable: { label: "Deliverable", target: "Task" },
  action_item: { label: "Task", target: "Task" },
  commitment: { label: "Commitment", target: "Commitment" },
  deadline: { label: "Deadline", target: "Task" },
  unresolved_question: { label: "Open Question", target: "Client Question" },
};

const STAGE_LABEL = {
  waiting: "Ready for recording upload",
  queued_for_transcription: "Queued for transcription",
  splitting_audio: "Splitting large recording into safe chunks...",
  transcribing_groq: "Transcribing audio with Groq Whisper...",
  transcribing_chunk: "Transcribing audio chunk with Groq Whisper...",
  merging_transcript: "Merging transcript segments chronologically...",
  loading_whisper_model: "Loading local Faster-Whisper model...",
  transcribing_client_channel: "Transcribing Meet tab audio (Client)...",
  transcribing_mic_channel: "Transcribing microphone (You)...",
  saving_transcript: "Saving transcript to BriefReady...",
  running_gemini_analysis: "Analyzing transcript with Gemini...",
  completed: "Completed",
  completed_no_speech: "Finished (no speech detected)",
  missing_api_key: "Groq API key not configured",
  missing_dependency: "Faster-Whisper not installed",
  failed: "Processing failed",
};

export default function MeetingDetailPage() {
  const { meetingId } = useParams();
  const fileInputRef = useRef(null);

  const [meeting, setMeeting] = useState(null);
  const [txState, setTxState] = useState(null);
  const [chunks, setChunks] = useState([]);
  const [suggestions, setSuggestions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [retrying, setRetrying] = useState(false);
  const [copied, setCopied] = useState(false);
  const [actionId, setActionId] = useState(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const loadData = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [m, tx] = await Promise.all([
        api.getMeeting(meetingId),
        api.getMeetingTranscript(meetingId),
      ]);
      setMeeting(m);
      setTxState(tx);
      setChunks(tx.chunks || []);
      if (tx.source_id) {
        const src = await api.getTranscript(tx.source_id).catch(() => null);
        setSuggestions(src?.suggestions || []);
      }
    } catch (err) {
      setError(err.message || "Could not load meeting.");
    } finally {
      setLoading(false);
    }
  }, [meetingId]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  useEffect(() => {
    if (!txState || (txState.job_status !== "queued" && txState.job_status !== "processing")) {
      return;
    }
    const timer = setInterval(async () => {
      try {
        const job = await api.getMeetingJobStatus(meetingId);
        setTxState((prev) =>
          prev
            ? {
                ...prev,
                job_status: job.status,
                job_stage: job.stage,
                job_progress: job.progress,
                job_error: job.error,
                stt_provider: job.stt_provider || prev.stt_provider,
                detected_language: job.detected_language || prev.detected_language,
                source_id: job.source_id || prev.source_id,
              }
            : prev
        );
        if (job.status === "completed" || job.status === "failed") {
          await loadData();
        }
      } catch {}
    }, 2000);
    return () => clearInterval(timer);
  }, [meetingId, txState?.job_status, loadData]);

  async function handleFileUpload(event) {
    const file = event.target.files?.[0];
    if (!file) return;
    event.target.value = "";
    setUploading(true);
    setError("");
    setNotice("");
    try {
      const form = new FormData();
      form.append("file", file);
      form.append("client_upload_id", `web-${Date.now()}-${file.size}`);
      form.append("run_gemini", "true");
      const res = await api.uploadMeetingRecording(meetingId, form);
      setNotice(res.message || "Recording uploaded and queued.");
      await loadData();
    } catch (err) {
      setError(err.message || "Failed to upload recording.");
    } finally {
      setUploading(false);
    }
  }

  async function handleRetry() {
    setRetrying(true);
    setError("");
    try {
      await api.retryMeetingTranscription(meetingId, true);
      setNotice("Queued transcription retry.");
      await loadData();
    } catch (err) {
      setError(err.message || "Retry failed.");
    } finally {
      setRetrying(false);
    }
  }

  async function handleCopyLink() {
    if (!meeting?.meet_link) return;
    try {
      await navigator.clipboard.writeText(meeting.meet_link);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {}
  }

  async function handleApprove(sug) {
    setActionId(sug.id);
    setError("");
    try {
      const res = await api.approveSuggestion(sug.id);
      setNotice(res.message);
      if (txState?.source_id) {
        const src = await api.getTranscript(txState.source_id);
        setSuggestions(src?.suggestions || []);
      }
    } catch (err) {
      setError(err.message || "Failed to approve suggestion.");
    } finally {
      setActionId(null);
    }
  }

  async function handleDismiss(sug) {
    setActionId(sug.id);
    setError("");
    try {
      const res = await api.dismissSuggestion(sug.id);
      setNotice(res.message);
      if (txState?.source_id) {
        const src = await api.getTranscript(txState.source_id);
        setSuggestions(src?.suggestions || []);
      }
    } catch (err) {
      setError(err.message || "Failed to dismiss suggestion.");
    } finally {
      setActionId(null);
    }
  }

  if (loading) {
    return <div className="h-56 animate-pulse rounded-lg bg-zinc-200/60" />;
  }

  if (!meeting) {
    return (
      <EmptyState
        icon={FileAudio}
        title="Meeting not found"
        description={error || "This meeting could not be loaded."}
        action={
          <Link to="/meetings" className="btn-primary text-xs">
            <ArrowLeft className="h-3.5 w-3.5" /> Back to Meetings
          </Link>
        }
      />
    );
  }

  const jobStatus = txState?.job_status || (chunks.length > 0 ? "completed" : "idle");
  const isProcessing = jobStatus === "queued" || jobStatus === "processing";
  const pendingCount = suggestions.filter((s) => s.approval_status === "pending").length;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link
          to="/meetings"
          className="inline-flex items-center gap-1.5 text-xs font-medium text-zinc-500 hover:text-navy-900"
        >
          <ArrowLeft className="h-3.5 w-3.5" /> Back to Meetings
        </Link>
        {meeting.project_id && (
          <Link to={`/projects/${meeting.project_id}`} className="btn-secondary px-2.5 py-1.5 text-xs">
            Open Project
          </Link>
        )}
      </div>

      {notice && <AlertBanner variant="success" message={notice} onDismiss={() => setNotice("")} />}
      {error && <AlertBanner variant="error" message={error} onDismiss={() => setError("")} />}

      {/* Clean neutral header */}
      <section className="surface-card overflow-hidden">
        <div className="flex flex-col gap-4 p-5 sm:flex-row sm:items-start sm:justify-between">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-lg font-semibold tracking-tight text-navy-900">
                {meeting.title}
              </h2>
              <span className="rounded-md border border-zinc-200 bg-zinc-50 px-2 py-0.5 text-[11px] font-medium capitalize text-zinc-700">
                {jobStatus === "idle" ? "Awaiting audio" : jobStatus}
              </span>
            </div>
            <p className="mt-1 text-xs text-zinc-500">
              {meeting.project_name}
              {meeting.client_name ? ` · ${meeting.client_name}` : ""}
              {meeting.start_time ? ` · ${formatDateTime(meeting.start_time)}` : ""}
            </p>
            {meeting.description && (
              <p className="mt-2 max-w-2xl text-xs leading-relaxed text-zinc-600">
                {meeting.description}
              </p>
            )}
          </div>

          <div className="flex shrink-0 flex-wrap items-center gap-2">
            {meeting.meet_link && (
              <>
                <a href={meeting.meet_link} target="_blank" rel="noreferrer" className="btn-secondary px-3 py-1.5 text-xs">
                  <ExternalLink className="h-3.5 w-3.5" /> Join Meet
                </a>
                <button type="button" onClick={handleCopyLink} className="btn-secondary px-2.5 py-1.5 text-xs">
                  {copied ? <Check className="h-3.5 w-3.5 text-emerald-600" /> : <Copy className="h-3.5 w-3.5 text-zinc-500" />}
                </button>
              </>
            )}
            <input
              ref={fileInputRef}
              type="file"
              accept=".wav,.mp3,.m4a,.webm,.ogg,.flac"
              className="hidden"
              onChange={handleFileUpload}
            />
            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              disabled={uploading || isProcessing}
              className="btn-primary px-3 py-1.5 text-xs"
            >
              {uploading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Upload className="h-3.5 w-3.5" />}
              {uploading ? "Uploading..." : "Upload Audio"}
            </button>
          </div>
        </div>

        <div className="grid grid-cols-2 gap-4 border-t border-zinc-100 bg-zinc-50/50 px-5 py-3 text-xs sm:grid-cols-4">
          <div>
            <p className="text-zinc-400">Duration</p>
            <p className="mt-0.5 font-medium tabular-nums text-navy-900">
              {formatElapsed(txState?.duration_seconds || meeting.duration_seconds || 0)}
            </p>
          </div>
          <div>
            <p className="text-zinc-400">Utterances</p>
            <p className="mt-0.5 font-medium tabular-nums text-navy-900">{chunks.length}</p>
          </div>
          <div>
            <p className="text-zinc-400">Pending Review</p>
            <p className="mt-0.5 font-medium tabular-nums text-navy-900">{pendingCount}</p>
          </div>
          <div>
            <p className="text-zinc-400">Engine</p>
            <p className="mt-0.5 font-medium text-navy-900">
              {txState?.stt_provider === "faster-whisper"
                ? "Local Faster-Whisper"
                : "Groq Whisper (whisper-large-v3)"}
              {txState?.detected_language ? ` · ${txState.detected_language}` : ""}
            </p>
          </div>
        </div>
      </section>

      {/* Processing Progress / Failure Recovery */}
      {(isProcessing || jobStatus === "failed") && (
        <div
          className={`surface-card p-4 ${
            jobStatus === "failed" ? "border-rose-200 bg-rose-50/50" : "border-brand-200 bg-brand-50/40"
          }`}
        >
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <p className="text-sm font-medium text-navy-900">
                {jobStatus === "failed"
                  ? "Transcription failed"
                  : STAGE_LABEL[txState?.job_stage] || "Processing transcription..."}
              </p>
              {txState?.job_error && (
                <p className="mt-1 text-xs text-rose-700">{txState.job_error}</p>
              )}
            </div>
            {jobStatus === "failed" && txState?.recording_filename && (
              <button
                type="button"
                onClick={handleRetry}
                disabled={retrying}
                className="btn-primary px-3 py-1.5 text-xs"
              >
                <RotateCcw className={`h-3.5 w-3.5 ${retrying ? "animate-spin" : ""}`} />
                Retry
              </button>
            )}
          </div>
          {isProcessing && (
            <div className="mt-3">
              <div className="mb-1 flex justify-between text-[11px] text-zinc-600">
                <span>Processing progress</span>
                <span className="tabular-nums">{txState?.job_progress || 0}%</span>
              </div>
              <div className="h-1.5 overflow-hidden rounded-full bg-zinc-200">
                <div
                  className="h-full bg-brand-600 transition-all duration-300"
                  style={{ width: `${Math.max(4, txState?.job_progress || 0)}%` }}
                />
              </div>
            </div>
          )}
        </div>
      )}

      {/* Transcript */}
      <section className="surface-card overflow-hidden">
        <div className="border-b border-zinc-100 px-5 py-3.5">
          <h3 className="text-sm font-semibold text-navy-900">Transcript</h3>
          <p className="text-xs text-zinc-400">
            Dual-channel recordings separate remote client audio and your microphone.
          </p>
        </div>

        <div className="p-5">
          {chunks.length === 0 ? (
            <EmptyState
              icon={FileAudio}
              title="No transcript recorded yet"
              description="Record this meeting using the BriefReady Chrome extension or upload an audio file (.wav, .mp3, .m4a, .webm) above."
            />
          ) : (
            <div className="max-h-96 divide-y divide-zinc-100 overflow-y-auto rounded-md border border-zinc-200 bg-white">
              {chunks.map((c) => {
                const isYou = c.channel === 1;
                return (
                  <div key={c.seq} className="px-4 py-3 text-[13px]">
                    <div className="flex items-center justify-between gap-2 text-[11px]">
                      <span className={`font-semibold ${isYou ? "text-brand-700" : "text-navy-900"}`}>
                        {c.speaker}
                      </span>
                      <span className="font-mono tabular-nums text-zinc-400">
                        {formatMs(c.start_ms)}
                      </span>
                    </div>
                    <p className="mt-1 leading-relaxed text-zinc-700">{c.text}</p>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </section>

      {/* AI Extraction Suggestions */}
      {suggestions.length > 0 && (
        <section className="surface-card overflow-hidden">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-zinc-100 px-5 py-3.5">
            <div className="flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-zinc-500" />
              <h3 className="text-sm font-semibold text-navy-900">
                Extracted Suggestions ({suggestions.length})
              </h3>
            </div>
            <span className="text-xs text-zinc-400">
              Approve items to apply them to the project
            </span>
          </div>

          <div className="divide-y divide-zinc-100">
            {suggestions.map((sug) => {
              const meta = SUG_META[sug.suggestion_type] || SUG_META.action_item;
              const isPending = sug.approval_status === "pending";
              return (
                <div key={sug.id} className="px-5 py-4">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="rounded-md border border-zinc-200 bg-zinc-50 px-1.5 py-0.5 text-[10px] font-medium uppercase tracking-wide text-zinc-600">
                          {meta.label}
                        </span>
                        <span className="text-sm font-medium text-navy-900">{sug.title}</span>
                        {sug.due_date_text && (
                          <span className="text-[11px] text-rose-600">Due: {sug.due_date_text}</span>
                        )}
                      </div>
                      <p className="mt-1 text-xs leading-relaxed text-zinc-600">
                        {sug.description}
                      </p>
                      {sug.exact_quotation && (
                        <blockquote className="mt-2 border-l-2 border-zinc-200 pl-3 text-xs italic text-zinc-500">
                          &ldquo;{sug.exact_quotation}&rdquo;
                          <span className="ml-1.5 not-italic text-[11px] text-zinc-400">
                            — {sug.speaker || "Speaker"}
                            {sug.timestamp_label ? ` (${sug.timestamp_label})` : ""}
                          </span>
                        </blockquote>
                      )}
                    </div>
                    <span
                      className={`shrink-0 rounded-md border px-2 py-0.5 text-[11px] font-medium capitalize ${
                        sug.approval_status === "approved"
                          ? "border-emerald-200 bg-emerald-50 text-emerald-700"
                          : sug.approval_status === "dismissed"
                          ? "border-zinc-200 bg-zinc-100 text-zinc-500"
                          : "border-amber-200 bg-amber-50 text-amber-800"
                      }`}
                    >
                      {sug.approval_status}
                    </span>
                  </div>

                  {isPending && (
                    <div className="mt-3 flex flex-wrap gap-2">
                      <button
                        type="button"
                        onClick={() => handleApprove(sug)}
                        disabled={actionId === sug.id}
                        className="btn-primary px-3 py-1.5 text-xs"
                      >
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        Approve → {meta.target}
                      </button>
                      <button
                        type="button"
                        onClick={() => handleDismiss(sug)}
                        disabled={actionId === sug.id}
                        className="btn-secondary px-3 py-1.5 text-xs"
                      >
                        <XCircle className="h-3.5 w-3.5" /> Dismiss
                      </button>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </section>
      )}
    </div>
  );
}
