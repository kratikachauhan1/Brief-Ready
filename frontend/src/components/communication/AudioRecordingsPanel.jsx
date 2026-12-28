import { useCallback, useEffect, useState } from "react";
import {
  Download,
  FileAudio,
  Loader2,
  RotateCcw,
  Sparkles,
  Trash2,
  Upload,
} from "lucide-react";
import { api } from "../../api/client";
import AlertBanner from "../ui/AlertBanner";
import EmptyState from "../ui/EmptyState";
import SuggestionCard from "./SuggestionCard";
import { formatDateTime } from "../../utils/format";

const STAGE_LABELS = {
  awaiting_transcription: "Ready to transcribe",
  queued_for_transcription: "Queued for transcription...",
  splitting_audio: "Splitting large recording into safe chunks...",
  transcribing_groq: "Transcribing audio with Groq Whisper...",
  transcribing_chunk: "Transcribing audio chunk with Groq Whisper...",
  merging_transcript: "Merging transcript segments chronologically...",
  loading_whisper_model: "Loading Faster-Whisper model...",
  transcribing_audio: "Transcribing audio with timestamps...",
  transcribing_client_channel: "Transcribing client channel...",
  transcribing_mic_channel: "Transcribing microphone channel...",
  saving_transcript: "Saving timestamped transcript...",
  extracting_intelligence: "Extracting intelligence with Gemini...",
  detecting_scope_changes: "Checking scope changes & conflicts...",
  completed: "Completed",
  completed_no_speech: "Finished (no speech detected)",
  missing_api_key: "Groq API key not configured",
  whisper_unavailable: "Faster-Whisper unavailable",
  file_missing: "Audio file missing",
  failed: "Processing failed",
};

function formatDuration(sec) {
  if (!sec || sec <= 0) return null;
  const s = Math.floor(sec);
  const m = Math.floor(s / 60);
  const r = String(s % 60).padStart(2, "0");
  return `${m}:${r}`;
}

function formatBytes(b) {
  if (!b) return "0 KB";
  if (b < 1024 * 1024) return `${(b / 1024).toFixed(1)} KB`;
  return `${(b / (1024 * 1024)).toFixed(2)} MB`;
}

export default function AudioRecordingsPanel({
  projectId,
  projects = [],
  onDataChanged,
}) {
  const [selectedProjectId, setSelectedProjectId] = useState(
    projectId ? String(projectId) : projects[0] ? String(projects[0].id) : ""
  );
  const [recordings, setRecordings] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [detail, setDetail] = useState(null);
  const [loading, setLoading] = useState(true);

  const [file, setFile] = useState(null);
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [autoProcess, setAutoProcess] = useState(true);
  const [uploadPct, setUploadPct] = useState(0);
  const [uploading, setUploading] = useState(false);
  const [extracting, setExtracting] = useState(false);
  const [retrying, setRetrying] = useState(false);

  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [txConfig, setTxConfig] = useState(null);

  useEffect(() => {
    api.getTranscriptionConfig().then(setTxConfig).catch(() => {});
  }, []);

  const isGroq = (txConfig?.stt_provider || "groq") === "groq";
  const engineLabel = isGroq
    ? `Groq Whisper (${txConfig?.stt_model || "whisper-large-v3"})`
    : "Local Faster-Whisper";

  useEffect(() => {
    if (projectId) setSelectedProjectId(String(projectId));
  }, [projectId]);

  const effectivePid = projectId ? Number(projectId) : selectedProjectId ? Number(selectedProjectId) : null;

  const loadList = useCallback(async () => {
    setLoading(true);
    try {
      const list = await api.listAudioRecordings(effectivePid);
      setRecordings(list || []);
    } catch (err) {
      setError(err.message || "Could not load audio recordings.");
    } finally {
      setLoading(false);
    }
  }, [effectivePid]);

  const loadDetail = useCallback(async (id) => {
    if (!id) {
      setDetail(null);
      return;
    }
    try {
      const d = await api.getAudioRecording(id);
      setDetail(d);
    } catch (err) {
      setError(err.message || "Could not load recording detail.");
    }
  }, []);

  useEffect(() => {
    loadList();
  }, [loadList]);

  useEffect(() => {
    loadDetail(selectedId);
  }, [selectedId, loadDetail]);

  // Poll processing status while any recording is queued or processing
  useEffect(() => {
    const active = recordings.some((r) => r.status === "queued" || r.status === "processing");
    if (!active && !(detail && (detail.status === "queued" || detail.status === "processing"))) {
      return;
    }
    const timer = setInterval(async () => {
      await loadList();
      if (selectedId) await loadDetail(selectedId);
      if (onDataChanged) onDataChanged();
    }, 2500);
    return () => clearInterval(timer);
  }, [recordings, detail, selectedId, loadList, loadDetail, onDataChanged]);

  async function handleUpload(e) {
    e.preventDefault();
    setError("");
    setNotice("");
    if (!effectivePid) {
      setError("Please select a project for this recording.");
      return;
    }
    if (!file) {
      setError("Please choose an audio file (MP3, WAV, M4A, WEBM, OGG, FLAC, AAC).");
      return;
    }
    setUploading(true);
    setUploadPct(0);
    try {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("project_id", String(effectivePid));
      if (title.trim()) fd.append("title", title.trim());
      if (description.trim()) fd.append("description", description.trim());
      fd.append("auto_process", autoProcess ? "true" : "false");
      fd.append("run_gemini", "true");

      const created = await api.uploadAudioRecordingWithProgress(fd, setUploadPct);
      setFile(null);
      setTitle("");
      setDescription("");
      const input = document.getElementById("round3-audio-input");
      if (input) input.value = "";
      setSelectedId(created.id);
      setDetail(created);
      await loadList();
      if (onDataChanged) onDataChanged();
      setNotice(
        created.duplicate
          ? `This exact audio file was already uploaded as "${created.title}". Showing the existing record.`
          : autoProcess
          ? `Uploaded "${created.title}" and queued for ${engineLabel} transcription.`
          : `Uploaded "${created.title}". Click Retry/Transcribe whenever you're ready.`
      );
    } catch (err) {
      setError(err.message || "Audio upload failed.");
    } finally {
      setUploading(false);
      setUploadPct(0);
    }
  }

  async function handleRetry(id) {
    setRetrying(true);
    setError("");
    try {
      const updated = await api.retryAudioRecording(id, true);
      setDetail(updated);
      await loadList();
      setNotice(`Re-queued recording for ${engineLabel} transcription.`);
    } catch (err) {
      setError(err.message || "Retry failed.");
    } finally {
      setRetrying(false);
    }
  }

  async function handleExtract(id) {
    setExtracting(true);
    setError("");
    setNotice("");
    try {
      const res = await api.extractAudioRecording(id);
      if (res.status === "failed") setError(res.message);
      else setNotice(res.message);
      await loadDetail(id);
      await loadList();
      if (onDataChanged) onDataChanged();
    } catch (err) {
      setError(err.message || "AI extraction failed.");
    } finally {
      setExtracting(false);
    }
  }

  async function handleDelete(rec) {
    if (!window.confirm(`Delete audio recording "${rec.title}"?`)) return;
    setError("");
    try {
      await api.deleteAudioRecording(rec.id);
      if (selectedId === rec.id) {
        setSelectedId(null);
        setDetail(null);
      }
      await loadList();
      if (onDataChanged) onDataChanged();
      setNotice("Audio recording deleted.");
    } catch (err) {
      setError(err.message || "Could not delete recording.");
    }
  }

  return (
    <div className="space-y-5">
      {notice && <AlertBanner variant="success" message={notice} onDismiss={() => setNotice("")} />}
      {error && <AlertBanner variant="error" message={error} onDismiss={() => setError("")} />}

      {/* Upload Form */}
      <form onSubmit={handleUpload} className="space-y-3 rounded-lg border border-zinc-200 bg-zinc-50/70 p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="text-sm font-semibold text-navy-900">Upload Audio Recording</h3>
            <p className="text-xs text-zinc-500">
              Supports MP3, WAV, M4A, WEBM, OGG, FLAC, AAC, MP4. Large files (&gt; 25 MB) are split automatically.
            </p>
          </div>
          <span className="rounded-md border border-zinc-200 bg-white px-2 py-0.5 text-[11px] font-medium text-zinc-600">
            {engineLabel}
          </span>
        </div>

        <div className="grid gap-3 sm:grid-cols-2">
          {!projectId && (
            <div className="sm:col-span-2">
              <label className="form-label">Project *</label>
              <select
                className="form-input"
                value={selectedProjectId}
                onChange={(e) => setSelectedProjectId(e.target.value)}
                required
              >
                <option value="">Select project...</option>
                {projects.map((p) => (
                  <option key={p.id} value={String(p.id)}>
                    {p.name}
                  </option>
                ))}
              </select>
            </div>
          )}

          <div className="sm:col-span-2">
            <label htmlFor="round3-audio-input" className="form-label">
              Audio File *
            </label>
            <input
              id="round3-audio-input"
              type="file"
              accept=".mp3,.wav,.m4a,.webm,.ogg,.flac,.aac,.mp4,audio/*"
              onChange={(e) => setFile(e.target.files?.[0] || null)}
              className="form-input bg-white py-2 text-xs file:mr-3 file:rounded-md file:border-0 file:bg-zinc-100 file:px-3 file:py-1 file:text-xs file:font-medium file:text-navy-900"
              required
            />
          </div>

          <div>
            <label className="form-label">Title (optional)</label>
            <input
              type="text"
              className="form-input text-xs"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g., Discovery Call with Client"
            />
          </div>

          <div>
            <label className="form-label">Description (optional)</label>
            <input
              type="text"
              className="form-input text-xs"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Topics covered or call notes..."
            />
          </div>
        </div>

        {uploading && (
          <div className="space-y-1">
            <div className="flex justify-between text-[11px] font-medium text-zinc-600">
              <span>Uploading audio...</span>
              <span>{uploadPct}%</span>
            </div>
            <div className="h-2 w-full overflow-hidden rounded-full bg-zinc-200">
              <div
                className="h-full bg-brand-600 transition-all"
                style={{ width: `${uploadPct}%` }}
              />
            </div>
          </div>
        )}

        <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
          <label className="inline-flex cursor-pointer items-center gap-2 text-xs text-zinc-700">
            <input
              type="checkbox"
              checked={autoProcess}
              onChange={(e) => setAutoProcess(e.target.checked)}
              className="rounded border-zinc-300 text-brand-600"
            />
            Transcribe automatically &amp; extract pending items (approval required)
          </label>
          <button type="submit" disabled={uploading} className="btn-primary px-3.5 py-1.5 text-xs">
            {uploading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Upload className="h-3.5 w-3.5" />}
            {uploading ? `Uploading ${uploadPct}%...` : "Upload Recording"}
          </button>
        </div>
      </form>

      {/* Recordings List + Detail Viewer */}
      <div className="grid gap-5 lg:grid-cols-3">
        <div className="space-y-2.5">
          <h4 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
            Uploaded Recordings ({recordings.length})
          </h4>
          {loading ? (
            <div className="h-24 animate-pulse rounded-lg bg-zinc-100" />
          ) : recordings.length === 0 ? (
            <EmptyState
              icon={FileAudio}
              title="No audio recordings yet"
              description="Upload a client call recording above to transcribe and extract requirements, promises, and deadlines."
            />
          ) : (
            <div className="space-y-2">
              {recordings.map((rec) => {
                const active = selectedId === rec.id;
                const badgeCls =
                  rec.status === "completed"
                    ? "bg-emerald-50 text-emerald-700"
                    : rec.status === "failed"
                    ? "bg-rose-50 text-rose-700"
                    : "bg-amber-50 text-amber-800";
                return (
                  <button
                    key={rec.id}
                    type="button"
                    onClick={() => setSelectedId(rec.id)}
                    className={`w-full rounded-lg border p-3 text-left transition-colors ${
                      active
                        ? "border-navy-900 bg-zinc-50 ring-1 ring-navy-900/10"
                        : "border-zinc-200 bg-white hover:border-zinc-300"
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <p className="truncate text-xs font-semibold text-navy-900">{rec.title}</p>
                      <span className={`shrink-0 rounded px-1.5 py-0.5 text-[10px] font-medium capitalize ${badgeCls}`}>
                        {rec.status}
                      </span>
                    </div>
                    <p className="mt-1 text-[11px] text-zinc-500">
                      {rec.file_format.toUpperCase()} · {formatBytes(rec.file_size_bytes)}
                      {rec.duration_seconds ? ` · ${formatDuration(rec.duration_seconds)}` : ""}
                    </p>
                    {(rec.status === "queued" || rec.status === "processing") && (
                      <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-zinc-200">
                        <div className="h-full bg-brand-600 transition-all" style={{ width: `${rec.progress || 5}%` }} />
                      </div>
                    )}
                    <div className="mt-1.5 flex flex-wrap gap-2 text-[10px] text-zinc-500">
                      <span>{rec.utterance_count} seg.</span>
                      {rec.pending_count > 0 && (
                        <span className="font-medium text-amber-700">{rec.pending_count} pending</span>
                      )}
                      {rec.approved_count > 0 && (
                        <span className="font-medium text-emerald-700">{rec.approved_count} approved</span>
                      )}
                    </div>
                  </button>
                );
              })}
            </div>
          )}
        </div>

        <div className="lg:col-span-2">
          {!detail ? (
            <EmptyState
              icon={FileAudio}
              title="Select a recording to inspect"
              description="Play or download the original audio, inspect the timestamped transcript, and review extracted items."
            />
          ) : (
            <div className="space-y-4 rounded-lg border border-zinc-200 bg-white p-4">
              <div className="flex flex-wrap items-start justify-between gap-3 border-b border-zinc-100 pb-3">
                <div>
                  <h4 className="text-base font-semibold text-navy-900">{detail.title}</h4>
                  <p className="mt-0.5 text-xs text-zinc-500">
                    {detail.original_filename} · {formatBytes(detail.file_size_bytes)} · Uploaded {formatDateTime(detail.created_at)}
                  </p>
                  {detail.description && <p className="mt-1 text-xs text-zinc-600">{detail.description}</p>}
                </div>
                <div className="flex flex-wrap gap-1.5">
                  <a
                    href={api.getAudioDownloadUrl(detail.id)}
                    className="btn-secondary px-2.5 py-1.5 text-xs"
                  >
                    <Download className="h-3.5 w-3.5" /> Download
                  </a>
                  {(detail.status === "failed" || detail.status === "uploaded") && (
                    <button
                      type="button"
                      onClick={() => handleRetry(detail.id)}
                      disabled={retrying}
                      className="btn-secondary px-2.5 py-1.5 text-xs"
                    >
                      <RotateCcw className="h-3.5 w-3.5" />
                      {detail.status === "failed" ? "Retry" : "Transcribe"}
                    </button>
                  )}
                  {detail.source_id && detail.status === "completed" && (
                    <button
                      type="button"
                      onClick={() => handleExtract(detail.id)}
                      disabled={extracting}
                      className="btn-secondary px-2.5 py-1.5 text-xs"
                    >
                      <Sparkles className={`h-3.5 w-3.5 text-brand-600 ${extracting ? "animate-pulse" : ""}`} />
                      {extracting ? "Analyzing..." : "Re-run AI"}
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={() => handleDelete(detail)}
                    className="rounded-md border border-rose-200 px-2 py-1.5 text-xs text-rose-600 hover:bg-rose-50"
                    title="Delete recording"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>

              {/* Audio Player */}
              <div className="rounded-md border border-zinc-200 bg-zinc-50 p-3">
                <p className="mb-1.5 text-[11px] font-medium text-zinc-500">Original Audio Evidence</p>
                <audio controls className="w-full" src={api.getAudioStreamUrl(detail.id)}>
                  Your browser does not support audio playback.
                </audio>
              </div>

              {/* Processing Status */}
              {(detail.status === "queued" || detail.status === "processing") && (
                <div className="space-y-1.5 rounded-md border border-brand-200 bg-brand-50/50 p-3">
                  <div className="flex items-center justify-between text-xs font-medium text-brand-900">
                    <span className="inline-flex items-center gap-1.5">
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                      {STAGE_LABELS[detail.stage] || detail.stage}
                    </span>
                    <span className="tabular-nums">{detail.progress}%</span>
                  </div>
                  <div className="h-2 w-full overflow-hidden rounded-full bg-brand-100">
                    <div className="h-full bg-brand-600 transition-all" style={{ width: `${detail.progress}%` }} />
                  </div>
                </div>
              )}

              {detail.status === "failed" && detail.error_message && (
                <AlertBanner
                  variant="error"
                  title="Transcription failed"
                  message={detail.error_message}
                />
              )}

              {/* Timestamped Transcript */}
              {detail.segments && detail.segments.length > 0 && (
                <div className="space-y-2">
                  <h5 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
                    Transcript ({detail.segments.length} segments)
                  </h5>
                  <div className="max-h-60 space-y-1.5 overflow-y-auto rounded-md border border-zinc-200 bg-zinc-50/60 p-3 text-xs">
                    {detail.segments.map((seg) => (
                      <div key={seg.seq} className="flex gap-2">
                        <span className="shrink-0 font-mono text-[11px] text-zinc-400">
                          [{seg.timestamp_label}]
                        </span>
                        <div>
                          <span className="font-semibold text-navy-900">{seg.speaker}: </span>
                          <span className="text-zinc-700">{seg.text}</span>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Extracted Intelligence */}
              <div className="space-y-2.5">
                <h5 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
                  Extracted Intelligence — Approval Required ({detail.suggestions?.length || 0})
                </h5>
                {(!detail.suggestions || detail.suggestions.length === 0) ? (
                  <p className="rounded-md bg-zinc-50 p-3 text-xs text-zinc-500">
                    {detail.status === "completed"
                      ? "No suggestions saved yet. Click 'Re-run AI' (requires GEMINI_API_KEY) to extract requirements, promises, decisions, and scope changes."
                      : "Suggestions will appear here after transcription completes."}
                  </p>
                ) : (
                  <div className="space-y-2.5">
                    {detail.suggestions.map((sug) => (
                      <SuggestionCard
                        key={sug.id}
                        suggestion={sug}
                        projectId={detail.project_id}
                        onChanged={async () => {
                          await loadDetail(detail.id);
                          await loadList();
                          if (onDataChanged) onDataChanged();
                        }}
                        onError={setError}
                        onNotice={setNotice}
                      />
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
