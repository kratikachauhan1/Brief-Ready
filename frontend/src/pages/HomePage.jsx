import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertCircle,
  ArrowRight,
  ArrowUpRight,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Download,
  FileAudio,
  FolderKanban,
  HelpCircle,
  Loader2,
  Paperclip,
  RotateCcw,
  Sparkles,
  X,
} from "lucide-react";
import { api } from "../api/client";
import SuggestionCard from "../components/communication/SuggestionCard";
import AlertBanner from "../components/ui/AlertBanner";
import { REQUIREMENT_STATUS_META } from "../constants/projectTypes";
import { notifyProjectsUpdated } from "../utils/events";

const AUDIO_ACCEPT = ".mp3,.wav,.m4a,.webm,.ogg,.flac,.aac,.mp4,audio/*";

const AUDIO_STAGE_LABELS = {
  uploaded: "Recording uploaded and ready to transcribe",
  awaiting_transcription: "Ready to transcribe",
  queued_for_transcription: "Queued for Groq Whisper transcription",
  splitting_audio: "Splitting large recording into safe chunks",
  transcribing_groq: "Transcribing conversation with Groq Whisper",
  transcribing_chunk: "Transcribing audio chunk with Groq Whisper",
  merging_transcript: "Merging transcript segments chronologically",
  transcribing_audio: "Transcribing audio with timestamps",
  transcribing_client_channel: "Transcribing client audio channel",
  transcribing_mic_channel: "Transcribing microphone channel",
  saving_transcript: "Saving timestamped transcript",
  extracting_intelligence: "Analysing conversation and extracting requirements",
  detecting_scope_changes: "Identifying scope changes and conflicts",
  completed: "Results ready",
  completed_no_speech: "Finished (no speech detected)",
  missing_api_key: "Groq API key not configured on backend",
  file_missing: "Audio file missing on backend",
  failed: "Processing failed",
};

const AUDIO_PIPELINE_STEPS = [
  { id: "upload", label: "Uploading recording" },
  { id: "queue", label: "Processing audio" },
  { id: "transcribe", label: "Transcribing conversation" },
  { id: "analyze", label: "Extracting requirements & tasks" },
  { id: "done", label: "Generating results" },
];

function getAudioStepIndex(status, stage) {
  if (status === "uploading") return 0;
  if (status === "completed") return 5;
  if (stage === "queued_for_transcription" || stage === "splitting_audio" || stage === "uploaded" || stage === "awaiting_transcription") {
    return 1;
  }
  if (
    stage === "transcribing_groq" ||
    stage === "transcribing_chunk" ||
    stage === "merging_transcript" ||
    stage === "transcribing_audio" ||
    stage === "transcribing_client_channel" ||
    stage === "transcribing_mic_channel" ||
    stage === "saving_transcript"
  ) {
    return 2;
  }
  if (stage === "extracting_intelligence" || stage === "detecting_scope_changes") {
    return 3;
  }
  if (status === "queued") return 1;
  if (status === "processing") return 2;
  return 0;
}

function formatBytes(bytes) {
  if (!bytes) return "0 KB";
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function deriveTitleFromText(text) {
  const cleaned = text.replace(/\s+/g, " ").trim();
  if (!cleaned) return "New Client Conversation";
  const firstSentence = cleaned.split(/[.!?\n]/)[0].trim();
  const snippet = firstSentence.slice(0, 56).trim();
  return snippet.length >= 4 ? snippet : "New Client Conversation";
}

function deriveTitleFromFile(fileName) {
  if (!fileName) return "Uploaded Audio Call";
  const base = fileName.replace(/\.[^.]+$/, "").replace(/[_-]+/g, " ").trim();
  return base.slice(0, 64) || "Uploaded Audio Call";
}

export default function HomePage() {
  const fileInputRef = useRef(null);
  const textareaRef = useRef(null);

  const [projects, setProjects] = useState([]);
  const [targetMode, setTargetMode] = useState("new"); // "new" or string project ID
  const [newProjectName, setNewProjectName] = useState("");
  const [text, setText] = useState("");
  const [audioFile, setAudioFile] = useState(null);
  const [dragging, setDragging] = useState(false);

  // Submission / results state
  const [phase, setPhase] = useState("idle"); // idle | text_processing | text_done | audio_uploading | audio_tracking | error
  const [textStep, setTextStep] = useState(0);
  const [uploadPct, setUploadPct] = useState(0);
  const [activeProject, setActiveProject] = useState(null);
  const [textResult, setTextResult] = useState(null);
  const [audioDetail, setAudioDetail] = useState(null);
  const [submittedText, setSubmittedText] = useState("");
  const [showOriginalText, setShowOriginalText] = useState(false);
  const [retrying, setRetrying] = useState(false);
  const [extracting, setExtracting] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const loadProjects = useCallback(async () => {
    try {
      const list = await api.listProjects();
      const arr = Array.isArray(list) ? list : [];
      setProjects(arr);
      if (arr.length > 0) {
        setTargetMode((prev) => (prev === "new" ? String(arr[0].id) : prev));
      }
    } catch {
      // Backend might be offline briefly; user gets clear error on submit
    }
  }, []);

  useEffect(() => {
    loadProjects();
  }, [loadProjects]);

  // Auto-resize textarea smoothly
  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(Math.max(el.scrollHeight, 108), 320)}px`;
  }, [text, phase]);

  // Poll real backend audio transcription status while queued or processing
  useEffect(() => {
    if (
      phase !== "audio_tracking" ||
      !audioDetail?.id ||
      (audioDetail.status !== "queued" && audioDetail.status !== "processing")
    ) {
      return;
    }

    let cancelled = false;
    const timer = setInterval(async () => {
      try {
        const updated = await api.getAudioRecording(audioDetail.id);
        if (cancelled) return;
        setAudioDetail(updated);
        if (updated.status === "completed" || updated.status === "failed") {
          clearInterval(timer);
        }
      } catch (err) {
        if (!cancelled) {
          setError(err.message || "Lost connection while checking transcription status.");
        }
      }
    }, 2000);

    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, [phase, audioDetail?.id, audioDetail?.status]);

  const canSubmit = useMemo(() => {
    return (text.trim().length > 0 || Boolean(audioFile)) && phase !== "text_processing" && phase !== "audio_uploading";
  }, [text, audioFile, phase]);

  function handleSelectFile(file) {
    if (!file) return;
    setError("");
    setAudioFile(file);
  }

  function handleDrop(e) {
    e.preventDefault();
    e.stopPropagation();
    setDragging(false);
    const dropped = e.dataTransfer?.files?.[0];
    if (dropped) handleSelectFile(dropped);
  }

  async function ensureProjectForSubmission(fallbackTitle) {
    if (targetMode !== "new") {
      const existing = projects.find((p) => String(p.id) === targetMode);
      return {
        id: Number(targetMode),
        name: existing?.name || `Project #${targetMode}`,
        created: false,
      };
    }

    const name = (newProjectName.trim() || fallbackTitle).slice(0, 120);
    const created = await api.createProject({
      name,
      project_type: "Other",
      status: "planning",
      priority: "medium",
    });
    notifyProjectsUpdated();
    setProjects((prev) => [created, ...prev]);
    setTargetMode(String(created.id));
    return { id: created.id, name: created.name, created: true };
  }

  async function handleSubmit(e) {
    if (e) e.preventDefault();
    if (!canSubmit) return;
    setError("");
    setNotice("");

    const trimmedText = text.trim();

    // Audio workflow
    if (audioFile) {
      setPhase("audio_uploading");
      setUploadPct(0);
      setAudioDetail(null);
      setSubmittedText(trimmedText);
      try {
        const title = trimmedText ? deriveTitleFromText(trimmedText) : deriveTitleFromFile(audioFile.name);
        const targetProject = await ensureProjectForSubmission(title);
        setActiveProject({ id: targetProject.id, name: targetProject.name });

        const fd = new FormData();
        fd.append("file", audioFile);
        fd.append("project_id", String(targetProject.id));
        fd.append("title", title);
        if (trimmedText) fd.append("description", trimmedText);
        fd.append("auto_process", "true");
        fd.append("run_gemini", "true");

        const detail = await api.uploadAudioRecordingWithProgress(fd, setUploadPct);
        setAudioDetail(detail);
        setPhase("audio_tracking");
        if (detail.duplicate) {
          setNotice("This exact audio file was already uploaded. Showing the existing recording and results.");
        }
      } catch (err) {
        setError(err.message || "Audio upload failed. Your file is still selected — you can retry.");
        setPhase("idle");
      }
      return;
    }

    // Text conversation workflow
    setPhase("text_processing");
    setTextStep(0);
    setSubmittedText(trimmedText);
    setTextResult(null);

    try {
      const convTitle = deriveTitleFromText(trimmedText);

      if (targetMode === "new") {
        setTextStep(1);
        const projectName = (newProjectName.trim() || convTitle).slice(0, 120);
        const created = await api.createProject({
          name: projectName,
          project_type: "Other",
          status: "planning",
          priority: "medium",
          initial_conversation: trimmedText,
          conversation_title: convTitle,
          source_type: "manual_conversation",
          analyze_initial: true,
        });
        notifyProjectsUpdated();
        setProjects((prev) => [created, ...prev]);
        setTargetMode(String(created.id));
        setActiveProject({ id: created.id, name: created.name });
        setTextStep(2);
        setTextResult({
          sourceTitle: convTitle,
          analysis: created.latest_analysis || null,
          requirements: created.requirements || [],
          questions: created.questions || [],
        });
      } else {
        const projectId = Number(targetMode);
        const existing = projects.find((p) => String(p.id) === targetMode);
        setActiveProject({ id: projectId, name: existing?.name || `Project #${projectId}` });
        setTextStep(1);

        const saved = await api.saveSource(projectId, {
          title: convTitle,
          source_type: "manual_conversation",
          raw_content: trimmedText,
          analyze: true,
        });

        setTextStep(2);
        const fullProject = await api.getProject(projectId);
        setActiveProject({ id: fullProject.id, name: fullProject.name });
        setTextResult({
          sourceTitle: saved.title,
          analysis: saved.analysis || fullProject.latest_analysis || null,
          requirements: fullProject.requirements || [],
          questions: fullProject.questions || [],
        });
      }

      setPhase("text_done");
    } catch (err) {
      setError(err.message || "Could not process conversation. Ensure the BriefReady backend is running.");
      setPhase("idle");
    }
  }

  function handleKeyDown(e) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSubmit();
    }
  }

  async function handleRetryAudio() {
    if (!audioDetail?.id) return;
    setRetrying(true);
    setError("");
    try {
      const updated = await api.retryAudioRecording(audioDetail.id, true);
      setAudioDetail(updated);
      setPhase("audio_tracking");
      setNotice("Re-queued recording for transcription.");
    } catch (err) {
      setError(err.message || "Retry failed.");
    } finally {
      setRetrying(false);
    }
  }

  async function handleExtractAudio() {
    if (!audioDetail?.id) return;
    setExtracting(true);
    setError("");
    setNotice("");
    try {
      const res = await api.extractAudioRecording(audioDetail.id);
      if (res.status === "failed") setError(res.message);
      else setNotice(res.message);
      const refreshed = await api.getAudioRecording(audioDetail.id);
      setAudioDetail(refreshed);
    } catch (err) {
      setError(err.message || "AI analysis failed.");
    } finally {
      setExtracting(false);
    }
  }

  async function refreshAudioDetail() {
    if (!audioDetail?.id) return;
    const refreshed = await api.getAudioRecording(audioDetail.id);
    setAudioDetail(refreshed);
  }

  function handleReset() {
    setPhase("idle");
    setText("");
    setAudioFile(null);
    setNewProjectName("");
    setTextResult(null);
    setAudioDetail(null);
    setSubmittedText("");
    setShowOriginalText(false);
    setUploadPct(0);
    setError("");
    setNotice("");
    if (fileInputRef.current) fileInputRef.current.value = "";
    loadProjects();
  }

  // ---- Idle centered workspace ----
  if (phase === "idle") {
    return (
      <div className="mx-auto flex w-full max-w-3xl flex-col items-center justify-center py-6 sm:py-10">
        <div className="mb-5 text-center">
          <h2 className="text-[22px] font-medium tracking-tight text-navy-900 sm:text-[26px]">
            Start a new project or conversation
          </h2>
          <p className="mt-1.5 text-[13px] text-zinc-500">
            Paste client notes, chat transcripts, or attach an audio recording to extract requirements and tasks.
          </p>
        </div>

        {error && (
          <div className="mb-4 w-full">
            <AlertBanner
              variant="error"
              title="Unable to process"
              message={error}
              onDismiss={() => setError("")}
            />
          </div>
        )}

        <form
          onSubmit={handleSubmit}
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={handleDrop}
          className={`w-full rounded-[24px] border bg-surface-raised p-3 shadow-card transition-all duration-200 sm:p-4 ${
            dragging
              ? "border-brand-400 ring-4 ring-brand-200/50"
              : "border-zinc-200/90 focus-within:border-zinc-300 focus-within:shadow-card-hover"
          }`}
        >
          <input
            ref={fileInputRef}
            type="file"
            accept={AUDIO_ACCEPT}
            className="hidden"
            onChange={(e) => handleSelectFile(e.target.files?.[0] || null)}
          />

          <textarea
            ref={textareaRef}
            rows={4}
            value={text}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Paste a conversation, upload a recording, or describe what you discussed with your client..."
            className="w-full resize-none bg-transparent px-2 pt-1 text-[14.5px] leading-relaxed text-navy-900 placeholder:text-zinc-400 focus:outline-none"
            aria-label="Conversation or project input"
          />

          {/* Attached audio chip */}
          {audioFile && (
            <div className="mx-1 mb-2 mt-1 flex items-center justify-between gap-2 rounded-xl border border-zinc-200 bg-surface px-3 py-2 text-xs">
              <div className="flex min-w-0 items-center gap-2">
                <FileAudio className="h-4 w-4 shrink-0 text-brand-600" />
                <span className="truncate font-medium text-navy-900">{audioFile.name}</span>
                <span className="shrink-0 text-zinc-400">{formatBytes(audioFile.size)}</span>
              </div>
              <button
                type="button"
                onClick={() => {
                  setAudioFile(null);
                  if (fileInputRef.current) fileInputRef.current.value = "";
                }}
                aria-label="Remove attached audio file"
                className="rounded-md p-0.5 text-zinc-400 hover:bg-zinc-200/70 hover:text-navy-900"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </div>
          )}

          {/* Optional inline project name when creating a new project */}
          {targetMode === "new" && (
            <div className="mx-1 mb-2 mt-1">
              <input
                type="text"
                value={newProjectName}
                onChange={(e) => setNewProjectName(e.target.value)}
                placeholder="Project name (optional — auto-named if left blank)"
                className="w-full rounded-xl border border-zinc-200/80 bg-surface/80 px-3 py-1.5 text-xs text-navy-900 placeholder:text-zinc-400 focus:border-brand-400 focus:outline-none"
                maxLength={120}
              />
            </div>
          )}

          {/* Clean bottom action bar (mirrors sketch layout) */}
          <div className="mt-2 flex flex-wrap items-center justify-between gap-2 border-t border-zinc-200/60 pt-2.5">
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={() => fileInputRef.current?.click()}
                className="inline-flex h-9 items-center gap-1.5 rounded-full border border-zinc-200 bg-surface px-3.5 text-xs font-medium text-zinc-700 transition-colors hover:border-zinc-300 hover:bg-zinc-100 hover:text-navy-900"
                title="Upload audio recording (MP3, WAV, M4A, WEBM, OGG, FLAC, AAC)"
              >
                <Paperclip className="h-3.5 w-3.5 text-zinc-500" />
                <span>{audioFile ? "Change audio" : "Upload audio"}</span>
              </button>

              <div className="relative inline-flex items-center">
                <FolderKanban className="pointer-events-none absolute left-3 h-3.5 w-3.5 text-zinc-500" />
                <select
                  value={targetMode}
                  onChange={(e) => setTargetMode(e.target.value)}
                  aria-label="Target project"
                  className="h-9 max-w-[210px] appearance-none truncate rounded-full border border-zinc-200 bg-surface pl-8 pr-7 text-xs font-medium text-zinc-700 transition-colors hover:border-zinc-300 hover:bg-zinc-100 focus:border-brand-400 focus:outline-none"
                >
                  <option value="new">+ New project</option>
                  {projects.map((p) => (
                    <option key={p.id} value={String(p.id)}>
                      {p.name}
                    </option>
                  ))}
                </select>
                <ChevronDown className="pointer-events-none absolute right-2.5 h-3.5 w-3.5 text-zinc-400" />
              </div>
            </div>

            <div className="flex items-center gap-2.5">
              <span className="hidden text-[11px] text-zinc-400 sm:inline">
                Enter to submit
              </span>
              <button
                type="submit"
                disabled={!canSubmit}
                aria-label="Submit conversation or audio"
                className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-navy-900 text-[#f8f4ec] shadow-sm transition-all duration-200 hover:scale-105 hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-35 disabled:hover:scale-100 dark:text-[#181613]"
              >
                <ArrowRight className="h-4 w-4" />
              </button>
            </div>
          </div>
        </form>

        <div className="mt-4 flex flex-wrap items-center justify-center gap-x-4 gap-y-1 text-[11.5px] text-zinc-400">
          <span>Supports MP3, WAV, M4A, WEBM, OGG, FLAC, AAC</span>
          <span aria-hidden="true">·</span>
          <Link to="/conversations/new" className="hover:text-navy-900 hover:underline">
            Import WhatsApp chat (.txt)
          </Link>
        </div>
      </div>
    );
  }

  // ---- Processing & Results Workspace ----
  const audioStepIdx =
    phase === "audio_uploading"
      ? 0
      : getAudioStepIndex(audioDetail?.status, audioDetail?.stage);

  const textSteps = [
    "Saving conversation to project",
    "Analysing conversation & extracting requirements",
    "Preparing results",
  ];

  return (
    <div className="mx-auto w-full max-w-4xl space-y-5 pb-6">
      {/* Top action bar */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="min-w-0">
          {activeProject ? (
            <p className="truncate text-xs text-zinc-500">
              Linked to{" "}
              <Link
                to={`/projects/${activeProject.id}`}
                className="font-semibold text-navy-900 hover:text-brand-700 hover:underline"
              >
                {activeProject.name}
              </Link>
            </p>
          ) : (
            <p className="text-xs text-zinc-500">Processing submission</p>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={handleReset}
            className="btn-secondary px-3 py-1.5 text-xs"
          >
            New conversation
          </button>
          {activeProject && (
            <Link
              to={`/projects/${activeProject.id}`}
              className="btn-primary px-3 py-1.5 text-xs"
            >
              Open Project
              <ArrowUpRight className="h-3.5 w-3.5" />
            </Link>
          )}
        </div>
      </div>

      {notice && (
        <AlertBanner variant="success" message={notice} onDismiss={() => setNotice("")} />
      )}
      {error && (
        <AlertBanner variant="error" message={error} onDismiss={() => setError("")} />
      )}

      {/* Text Processing State */}
      {phase === "text_processing" && (
        <section className="surface-card space-y-4 p-6">
          <div className="flex items-center gap-2.5">
            <Loader2 className="h-4 w-4 animate-spin text-brand-600" />
            <h2 className="text-sm font-semibold text-navy-900">
              Processing conversation…
            </h2>
          </div>

          <ol className="space-y-2.5">
            {textSteps.map((label, idx) => {
              const done = idx < textStep;
              const current = idx === textStep;
              return (
                <li key={label} className="flex items-center gap-2.5 text-xs">
                  {done ? (
                    <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600" />
                  ) : current ? (
                    <Loader2 className="h-4 w-4 shrink-0 animate-spin text-brand-600" />
                  ) : (
                    <span className="h-4 w-4 shrink-0 rounded-full border border-zinc-300" />
                  )}
                  <span className={done || current ? "font-medium text-navy-900" : "text-zinc-400"}>
                    {label}
                  </span>
                </li>
              );
            })}
          </ol>
        </section>
      )}

      {/* Text Results State */}
      {phase === "text_done" && textResult && (
        <div className="space-y-5">
          <section className="surface-card p-5">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <div className="flex items-center gap-2">
                  <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                  <h2 className="text-sm font-semibold text-navy-900">
                    {textResult.sourceTitle}
                  </h2>
                </div>
                <p className="mt-1 text-xs leading-relaxed text-zinc-500">
                  {textResult.analysis?.message ||
                    "Conversation saved. Review extracted requirements and open questions below."}
                </p>
              </div>
              <div className="flex gap-2 text-xs">
                <span className="rounded-md border border-zinc-200 bg-surface-soft px-2.5 py-1 font-medium text-navy-900 tabular-nums">
                  {textResult.requirements.length} requirements
                </span>
                <span className="rounded-md border border-zinc-200 bg-surface-soft px-2.5 py-1 font-medium text-navy-900 tabular-nums">
                  {textResult.questions.length} questions
                </span>
              </div>
            </div>

            {submittedText && (
              <div className="mt-3 border-t border-zinc-200/70 pt-3">
                <button
                  type="button"
                  onClick={() => setShowOriginalText((prev) => !prev)}
                  className="inline-flex items-center gap-1 text-xs font-medium text-zinc-500 hover:text-navy-900"
                >
                  {showOriginalText ? (
                    <ChevronUp className="h-3.5 w-3.5" />
                  ) : (
                    <ChevronDown className="h-3.5 w-3.5" />
                  )}
                  {showOriginalText ? "Hide original conversation" : "View original conversation"}
                </button>
                {showOriginalText && (
                  <pre className="mt-2 max-h-56 overflow-y-auto whitespace-pre-wrap rounded-xl border border-zinc-200 bg-surface-soft/70 p-3 font-sans text-xs leading-relaxed text-zinc-700">
                    {submittedText}
                  </pre>
                )}
              </div>
            )}
          </section>

          {/* Extracted requirements */}
          <section className="surface-card overflow-hidden">
            <div className="flex items-center justify-between border-b border-zinc-200/70 px-5 py-3.5">
              <h3 className="text-sm font-semibold text-navy-900">
                Extracted Requirements ({textResult.requirements.length})
              </h3>
              {activeProject && (
                <Link
                  to={`/projects/${activeProject.id}`}
                  className="text-xs font-medium text-brand-700 hover:underline"
                >
                  Review &amp; edit in project
                </Link>
              )}
            </div>
            {textResult.requirements.length === 0 ? (
              <p className="px-5 py-6 text-xs text-zinc-500">
                No requirements were extracted automatically. Your conversation is saved inside the project where you can re-run analysis anytime.
              </p>
            ) : (
              <ul className="divide-y divide-zinc-200/70">
                {textResult.requirements.slice(0, 12).map((req) => {
                  const meta = REQUIREMENT_STATUS_META[req.status] || {
                    label: req.status,
                    classes: "bg-zinc-100 text-zinc-700 border-zinc-200",
                  };
                  return (
                    <li key={req.id} className="px-5 py-3.5">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className={`rounded-md border px-1.5 py-0.5 text-[10px] font-semibold ${meta.classes}`}>
                          {meta.label}
                        </span>
                        <span className="text-[13px] font-medium text-navy-900">
                          {req.title}
                        </span>
                      </div>
                      {req.description && (
                        <p className="mt-1 text-xs leading-relaxed text-zinc-600">
                          {req.description}
                        </p>
                      )}
                    </li>
                  );
                })}
              </ul>
            )}
          </section>

          {/* Extracted client questions */}
          {textResult.questions.length > 0 && (
            <section className="surface-card overflow-hidden">
              <div className="border-b border-zinc-200/70 px-5 py-3.5">
                <h3 className="flex items-center gap-1.5 text-sm font-semibold text-navy-900">
                  <HelpCircle className="h-4 w-4 text-brand-600" />
                  Open Client Questions ({textResult.questions.length})
                </h3>
              </div>
              <ul className="divide-y divide-zinc-200/70">
                {textResult.questions.slice(0, 8).map((q) => (
                  <li key={q.id} className="px-5 py-3 text-xs text-zinc-700">
                    {q.question}
                  </li>
                ))}
              </ul>
            </section>
          )}
        </div>
      )}

      {/* Audio Uploading & Processing Pipeline */}
      {(phase === "audio_uploading" || phase === "audio_tracking") && (
        <div className="space-y-5">
          <section className="surface-card space-y-4 p-5">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div className="min-w-0">
                <div className="flex items-center gap-2">
                  {audioDetail?.status === "completed" ? (
                    <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600" />
                  ) : audioDetail?.status === "failed" ? (
                    <AlertCircle className="h-4 w-4 shrink-0 text-rose-600" />
                  ) : (
                    <Loader2 className="h-4 w-4 shrink-0 animate-spin text-brand-600" />
                  )}
                  <h2 className="truncate text-sm font-semibold text-navy-900">
                    {audioDetail?.title || audioFile?.name || "Audio recording"}
                  </h2>
                </div>
                <p className="mt-1 text-xs text-zinc-500">
                  {phase === "audio_uploading"
                    ? `Uploading recording to BriefReady backend… ${uploadPct}%`
                    : AUDIO_STAGE_LABELS[audioDetail?.stage] ||
                      `Status: ${audioDetail?.status || "queued"}`}
                </p>
              </div>

              {audioDetail && (
                <div className="flex flex-wrap gap-1.5">
                  <a
                    href={api.getAudioDownloadUrl(audioDetail.id)}
                    className="btn-secondary px-2.5 py-1.5 text-xs"
                  >
                    <Download className="h-3.5 w-3.5" />
                    Download
                  </a>
                  {(audioDetail.status === "failed" || audioDetail.status === "uploaded") && (
                    <button
                      type="button"
                      onClick={handleRetryAudio}
                      disabled={retrying}
                      className="btn-secondary px-2.5 py-1.5 text-xs"
                    >
                      <RotateCcw className={`h-3.5 w-3.5 ${retrying ? "animate-spin" : ""}`} />
                      Retry Transcription
                    </button>
                  )}
                  {audioDetail.source_id && audioDetail.status === "completed" && (
                    <button
                      type="button"
                      onClick={handleExtractAudio}
                      disabled={extracting}
                      className="btn-secondary px-2.5 py-1.5 text-xs"
                    >
                      <Sparkles className={`h-3.5 w-3.5 text-brand-600 ${extracting ? "animate-pulse" : ""}`} />
                      {extracting ? "Analysing…" : "Re-run AI"}
                    </button>
                  )}
                </div>
              )}
            </div>

            {/* Real progress bar */}
            {(phase === "audio_uploading" ||
              audioDetail?.status === "queued" ||
              audioDetail?.status === "processing") && (
              <div className="space-y-1.5">
                <div className="h-2 w-full overflow-hidden rounded-full bg-zinc-200/80">
                  <div
                    className="h-full rounded-full bg-brand-600 transition-all duration-300"
                    style={{
                      width: `${
                        phase === "audio_uploading"
                          ? uploadPct
                          : Math.max(audioDetail?.progress || 5, 5)
                      }%`,
                    }}
                  />
                </div>
                <p className="text-right text-[11px] tabular-nums text-zinc-400">
                  {phase === "audio_uploading"
                    ? `${uploadPct}% uploaded`
                    : `${audioDetail?.progress || 0}% complete`}
                </p>
              </div>
            )}

            {/* Honest stage checklist */}
            <ol className="grid gap-2 border-t border-zinc-200/70 pt-3.5 sm:grid-cols-5">
              {AUDIO_PIPELINE_STEPS.map((step, idx) => {
                const done =
                  audioDetail?.status === "completed" || idx < audioStepIdx;
                const active =
                  audioDetail?.status !== "completed" &&
                  audioDetail?.status !== "failed" &&
                  idx === audioStepIdx;
                return (
                  <li
                    key={step.id}
                    className={`flex items-center gap-1.5 rounded-lg px-2 py-1.5 text-[11px] ${
                      done
                        ? "bg-emerald-50 font-medium text-emerald-700"
                        : active
                        ? "bg-brand-50 font-medium text-brand-700"
                        : "text-zinc-400"
                    }`}
                  >
                    {done ? (
                      <CheckCircle2 className="h-3.5 w-3.5 shrink-0" />
                    ) : active ? (
                      <Loader2 className="h-3.5 w-3.5 shrink-0 animate-spin" />
                    ) : (
                      <span className="h-3 w-3 shrink-0 rounded-full border border-current opacity-50" />
                    )}
                    <span className="truncate">{step.label}</span>
                  </li>
                );
              })}
            </ol>

            {audioDetail?.status === "failed" && audioDetail.error_message && (
              <AlertBanner
                variant="error"
                title="Transcription failed — recording is saved safely"
                message={audioDetail.error_message}
              />
            )}

            {/* Audio playback */}
            {audioDetail?.id && (
              <div className="rounded-xl border border-zinc-200 bg-surface-soft/70 p-3">
                <p className="mb-1.5 text-[11px] font-medium text-zinc-500">
                  Uploaded recording
                </p>
                <audio
                  controls
                  className="w-full"
                  src={api.getAudioStreamUrl(audioDetail.id)}
                >
                  Your browser does not support audio playback.
                </audio>
              </div>
            )}
          </section>

          {/* Timestamped transcript */}
          {audioDetail?.segments && audioDetail.segments.length > 0 && (
            <section className="surface-card space-y-2.5 p-5">
              <h3 className="text-sm font-semibold text-navy-900">
                Transcript ({audioDetail.segments.length} segments)
              </h3>
              <div className="max-h-64 space-y-2 overflow-y-auto rounded-xl border border-zinc-200 bg-surface-soft/60 p-3.5 text-xs">
                {audioDetail.segments.map((seg) => (
                  <div key={seg.seq} className="flex gap-2.5">
                    <span className="shrink-0 font-mono text-[11px] text-zinc-400">
                      [{seg.timestamp_label}]
                    </span>
                    <p className="leading-relaxed text-zinc-700">
                      <span className="font-semibold text-navy-900">{seg.speaker}: </span>
                      {seg.text}
                    </p>
                  </div>
                ))}
              </div>
            </section>
          )}

          {/* Extracted Intelligence Approval Queue */}
          {audioDetail?.status === "completed" && (
            <section className="surface-card space-y-3 p-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-sm font-semibold text-navy-900">
                  Extracted Intelligence ({audioDetail.suggestions?.length || 0})
                </h3>
                <span className="text-[11px] text-zinc-500">
                  Review and approve items before adding to the project
                </span>
              </div>

              {!audioDetail.suggestions || audioDetail.suggestions.length === 0 ? (
                <p className="rounded-xl bg-surface-soft/70 p-4 text-xs text-zinc-500">
                  No extracted suggestions yet. Click &ldquo;Re-run AI&rdquo; above if Gemini is configured on your backend.
                </p>
              ) : (
                <div className="space-y-2.5">
                  {audioDetail.suggestions.map((sug) => (
                    <SuggestionCard
                      key={sug.id}
                      suggestion={sug}
                      projectId={audioDetail.project_id}
                      onChanged={refreshAudioDetail}
                      onError={setError}
                      onNotice={setNotice}
                    />
                  ))}
                </div>
              )}
            </section>
          )}
        </div>
      )}
    </div>
  );
}
