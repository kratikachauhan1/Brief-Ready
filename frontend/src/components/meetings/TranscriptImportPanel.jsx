import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  CheckCircle2,
  FileText,
  Loader2,
  Sparkles,
  Upload,
  Users,
  XCircle,
} from "lucide-react";
import { api } from "../../api/client";
import AlertBanner from "../ui/AlertBanner";
import EmptyState from "../ui/EmptyState";
import { formatDate, formatDateTime } from "../../utils/format";

const SUGGESTION_META = {
  requirement: { label: "Requirement", classes: "bg-brand-50 text-brand-700 border-brand-200", target: "Requirement" },
  decision: { label: "Decision", classes: "bg-indigo-50 text-indigo-700 border-indigo-200", target: "Decision" },
  deliverable: { label: "Deliverable", classes: "bg-sky-50 text-sky-700 border-sky-200", target: "Task" },
  action_item: { label: "Action Item", classes: "bg-amber-50 text-amber-800 border-amber-200", target: "Task" },
  commitment: { label: "Commitment", classes: "bg-purple-50 text-purple-700 border-purple-200", target: "Commitment" },
  deadline: { label: "Deadline", classes: "bg-rose-50 text-rose-700 border-rose-200", target: "Task" },
  unresolved_question: { label: "Unresolved Question", classes: "bg-slate-100 text-slate-700 border-slate-300", target: "Client Question" },
};

export default function TranscriptImportPanel({
  projects = [],
  clients = [],
  prefillMeeting = null,
  onClearPrefill,
}) {
  const [transcripts, setTranscripts] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [detail, setDetail] = useState(null);
  const [loadingList, setLoadingList] = useState(true);
  const [loadingDetail, setLoadingDetail] = useState(false);

  const [importMode, setImportMode] = useState("paste"); // paste | file
  const [file, setFile] = useState(null);
  const [pastedText, setPastedText] = useState("");
  const [projectId, setProjectId] = useState(projects[0] ? String(projects[0].id) : "");
  const [clientId, setClientId] = useState("");
  const [meetingTitle, setMeetingTitle] = useState("");
  const [meetingDate, setMeetingDate] = useState("");
  const [meetingRef, setMeetingRef] = useState("");
  const [title, setTitle] = useState("");
  const [participants, setParticipants] = useState("");
  const [analyze, setAnalyze] = useState(true);

  const [uploading, setUploading] = useState(false);
  const [extracting, setExtracting] = useState(false);
  const [actionId, setActionId] = useState(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    if (!projectId && projects.length > 0) {
      setProjectId(String(projects[0].id));
      if (projects[0].client_id && !clientId) {
        setClientId(String(projects[0].client_id));
      }
    }
  }, [projects, projectId, clientId]);

  useEffect(() => {
    if (prefillMeeting) {
      setMeetingTitle(prefillMeeting.summary || "");
      setMeetingDate(prefillMeeting.date || "");
      setMeetingRef(prefillMeeting.ref || "");
      setTitle(prefillMeeting.summary || "");
      setParticipants(prefillMeeting.participants || "");
      setNotice(`Pre-filled meeting details for "${prefillMeeting.summary}". Choose a transcript file to import.`);
      if (onClearPrefill) onClearPrefill();
    }
  }, [prefillMeeting, onClearPrefill]);

  const loadList = useCallback(async () => {
    setLoadingList(true);
    try {
      const data = await api.listTranscripts();
      setTranscripts(data || []);
    } catch (err) {
      setError(err.message || "Could not load imported transcripts.");
    } finally {
      setLoadingList(false);
    }
  }, []);

  const loadDetail = useCallback(async (id) => {
    if (!id) {
      setDetail(null);
      return;
    }
    setLoadingDetail(true);
    try {
      const data = await api.getTranscript(id);
      setDetail(data);
    } catch (err) {
      setError(err.message || "Could not load transcript details.");
    } finally {
      setLoadingDetail(false);
    }
  }, []);

  useEffect(() => {
    loadList();
  }, [loadList]);

  useEffect(() => {
    loadDetail(selectedId);
  }, [selectedId, loadDetail]);

  async function handleUpload(e) {
    e.preventDefault();
    setError("");
    setNotice("");

    if (!projectId) {
      setError("Please select a target project.");
      return;
    }

    if (importMode === "file" && !file) {
      setError("Please select a .txt, .docx, or .vtt transcript file.");
      return;
    }
    if (importMode === "paste" && !pastedText.trim()) {
      setError("Please paste your transcript text before importing.");
      return;
    }

    setUploading(true);
    try {
      let created;
      if (importMode === "paste") {
        created = await api.importTranscriptText({
          text: pastedText.trim(),
          project_id: Number(projectId),
          client_id: clientId ? Number(clientId) : null,
          meeting_title: meetingTitle.trim() || null,
          meeting_date: meetingDate || null,
          meeting_ref: meetingRef.trim() || null,
          title: title.trim() || meetingTitle.trim() || "Pasted Transcript",
          participants: participants.trim() || null,
          analyze,
        });
        setPastedText("");
      } else {
        const formData = new FormData();
        formData.append("file", file);
        formData.append("project_id", projectId);
        if (clientId) formData.append("client_id", clientId);
        if (meetingTitle.trim()) formData.append("meeting_title", meetingTitle.trim());
        if (meetingDate) formData.append("meeting_date", meetingDate);
        if (meetingRef.trim()) formData.append("meeting_ref", meetingRef.trim());
        if (title.trim()) formData.append("title", title.trim());
        if (participants.trim()) formData.append("participants", participants.trim());
        formData.append("analyze", analyze ? "true" : "false");
        created = await api.importTranscriptFile(formData);
        setFile(null);
        const inputEl = document.getElementById("transcript-file-input");
        if (inputEl) inputEl.value = "";
      }

      setTitle("");
      setMeetingTitle("");
      setMeetingDate("");
      setMeetingRef("");
      setParticipants("");
      setSelectedId(created.id);
      setDetail(created);
      await loadList();
      if (created.analysis?.status === "failed") {
        setError(`Transcript imported, but Gemini extraction failed: ${created.analysis.message}`);
      } else if (created.analysis?.message) {
        setNotice(`Imported "${created.title}". ${created.analysis.message}`);
      } else {
        setNotice(`Imported "${created.title}" successfully.`);
      }
    } catch (err) {
      setError(err.message || "Failed to import transcript.");
    } finally {
      setUploading(false);
    }
  }

  async function handleReExtract() {
    if (!detail) return;
    setExtracting(true);
    setError("");
    setNotice("");
    try {
      const res = await api.extractTranscript(detail.id);
      if (res.status === "failed") {
        setError(res.message || "Gemini extraction failed.");
      } else {
        setNotice(res.message);
      }
      await loadDetail(detail.id);
      await loadList();
    } catch (err) {
      setError(err.message || "Extraction failed.");
    } finally {
      setExtracting(false);
    }
  }

  async function handleApprove(sug) {
    setActionId(sug.id);
    setError("");
    setNotice("");
    try {
      const res = await api.approveSuggestion(sug.id);
      setNotice(res.message);
      await loadDetail(detail.id);
      await loadList();
    } catch (err) {
      setError(err.message || "Failed to approve suggestion.");
    } finally {
      setActionId(null);
    }
  }

  async function handleDismiss(sug) {
    setActionId(sug.id);
    setError("");
    setNotice("");
    try {
      const res = await api.dismissSuggestion(sug.id);
      setNotice(res.message);
      await loadDetail(detail.id);
      await loadList();
    } catch (err) {
      setError(err.message || "Failed to dismiss suggestion.");
    } finally {
      setActionId(null);
    }
  }

  return (
    <div id="manual-transcript-import" className="space-y-6">
      {notice && (
        <AlertBanner variant="success" message={notice} onDismiss={() => setNotice("")} />
      )}
      {error && (
        <AlertBanner variant="error" title="Transcript Import" message={error} onDismiss={() => setError("")} />
      )}

      {/* Upload Form */}
      <form
        onSubmit={handleUpload}
        className="space-y-4 rounded-2xl border border-slate-200 bg-slate-50/70 p-5"
      >
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <h3 className="text-base font-bold text-navy-900">
              Import Transcript (Paste or Upload .txt, .docx, .vtt)
            </h3>
            <p className="mt-0.5 text-xs text-slate-600">
              Works with free personal Gmail accounts. Upload transcripts from Meet add-ons, notes, or manual files — speaker names and timestamps are preserved.
            </p>
          </div>
          <span className="rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-700">
            No Workspace Upgrade Required
          </span>
        </div>

        {projects.length === 0 ? (
          <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-xs text-amber-900">
            Create a project first before importing a transcript.{" "}
            <Link to="/projects/new" className="font-bold underline">
              Create New Project
            </Link>
          </div>
        ) : (
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {/* Mode Switcher */}
            <div className="flex flex-wrap items-center gap-2 sm:col-span-2 lg:col-span-3">
              <div className="inline-flex rounded-xl border border-slate-200 bg-white p-0.5">
                <button
                  type="button"
                  onClick={() => setImportMode("paste")}
                  className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors ${
                    importMode === "paste"
                      ? "bg-navy-900 text-white"
                      : "text-slate-600 hover:text-navy-900"
                  }`}
                >
                  Paste Transcript
                </button>
                <button
                  type="button"
                  onClick={() => setImportMode("file")}
                  className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors ${
                    importMode === "file"
                      ? "bg-navy-900 text-white"
                      : "text-slate-600 hover:text-navy-900"
                  }`}
                >
                  Upload File (.txt, .docx, .vtt)
                </button>
              </div>
            </div>

            {importMode === "paste" ? (
              <div className="sm:col-span-2 lg:col-span-3">
                <div className="mb-1 flex items-center justify-between">
                  <label htmlFor="transcript-paste-input" className="form-label mb-0">
                    Paste Transcript Text *
                  </label>
                  <span className="text-[11px] text-slate-400">
                    {pastedText.length.toLocaleString()} characters
                  </span>
                </div>
                <textarea
                  id="transcript-paste-input"
                  rows={7}
                  value={pastedText}
                  onChange={(e) => setPastedText(e.target.value)}
                  placeholder={"Paste the transcript copied from the Chrome extension or notes here...\n\nExample:\n[00:00:12] Client: We need the homepage redesigned.\n[00:01:05] You: I will send wireframes by 2026-12-28."}
                  className="form-input resize-y bg-white font-mono text-xs leading-relaxed"
                  required
                />
              </div>
            ) : (
              <div>
                <label htmlFor="transcript-file-input" className="form-label">
                  Transcript File (.txt, .docx, .vtt) *
                </label>
                <input
                  id="transcript-file-input"
                  type="file"
                  accept=".txt,.docx,.vtt"
                  onChange={(e) => setFile(e.target.files?.[0] || null)}
                  className="form-input bg-white py-2 text-xs file:mr-3 file:rounded-lg file:border-0 file:bg-brand-50 file:px-3 file:py-1 file:text-xs file:font-semibold file:text-brand-700"
                  required
                />
              </div>
            )}

            <div>
              <label htmlFor="tr-project" className="form-label">
                Target Project *
              </label>
              <select
                id="tr-project"
                value={projectId}
                onChange={(e) => {
                  const val = e.target.value;
                  setProjectId(val);
                  const found = projects.find((p) => String(p.id) === val);
                  if (found?.client_id) setClientId(String(found.client_id));
                }}
                className="form-input"
                required
              >
                {projects.map((p) => (
                  <option key={p.id} value={String(p.id)}>
                    {p.name}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="tr-client" className="form-label">
                Client (optional)
              </label>
              <select
                id="tr-client"
                value={clientId}
                onChange={(e) => setClientId(e.target.value)}
                className="form-input"
              >
                <option value="">Use project&apos;s client</option>
                {clients.map((c) => (
                  <option key={c.id} value={String(c.id)}>
                    {c.name}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="tr-meeting-title" className="form-label">
                Meeting Title
              </label>
              <input
                id="tr-meeting-title"
                type="text"
                value={meetingTitle}
                onChange={(e) => setMeetingTitle(e.target.value)}
                placeholder="e.g., Discovery Call #2"
                className="form-input"
              />
            </div>

            <div>
              <label htmlFor="tr-meeting-date" className="form-label">
                Meeting Date
              </label>
              <input
                id="tr-meeting-date"
                type="date"
                value={meetingDate}
                onChange={(e) => setMeetingDate(e.target.value)}
                className="form-input"
              />
            </div>

            <div>
              <label htmlFor="tr-participants" className="form-label">
                Participants (optional)
              </label>
              <input
                id="tr-participants"
                type="text"
                value={participants}
                onChange={(e) => setParticipants(e.target.value)}
                placeholder="Auto-detected from speakers if empty"
                className="form-input"
              />
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3 pt-1 sm:col-span-2 lg:col-span-3">
              <label className="inline-flex cursor-pointer items-center gap-2 text-xs font-semibold text-navy-800">
                <input
                  type="checkbox"
                  checked={analyze}
                  onChange={(e) => setAnalyze(e.target.checked)}
                  className="rounded border-slate-300 text-brand-600 focus:ring-brand-500"
                />
                Run Gemini AI extraction (creates pending suggestions only — requires approval)
              </label>

              <button type="submit" disabled={uploading} className="btn-primary">
                {uploading ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <Upload className="h-4 w-4" />
                )}
                {uploading ? "Importing..." : "Import Transcript"}
              </button>
            </div>
          </div>
        )}
      </form>

      {/* Imported Transcripts List & Detail Review */}
      <div className="grid gap-6 lg:grid-cols-3">
        <div className="space-y-3">
          <h4 className="text-xs font-bold uppercase tracking-wider text-navy-500">
            Imported Transcripts ({transcripts.length})
          </h4>
          {loadingList ? (
            <div className="h-24 animate-pulse rounded-xl bg-slate-100" />
          ) : transcripts.length === 0 ? (
            <EmptyState
              icon={FileText}
              title="No transcripts imported yet"
              description="Upload a .txt, .docx, or .vtt file above to review suggestions with evidence."
            />
          ) : (
            <div className="space-y-2.5">
              {transcripts.map((tr) => {
                const active = selectedId === tr.id;
                return (
                  <button
                    key={tr.id}
                    type="button"
                    onClick={() => setSelectedId(tr.id)}
                    className={`w-full rounded-2xl border p-3.5 text-left transition-all ${
                      active
                        ? "border-brand-600 bg-brand-50/50 ring-2 ring-brand-500/20"
                        : "border-slate-200 bg-white hover:border-brand-300"
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <p className="text-sm font-bold text-navy-900">{tr.title}</p>
                      {tr.file_format && (
                        <span className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] font-bold uppercase text-navy-700">
                          {tr.file_format}
                        </span>
                      )}
                    </div>
                    <p className="mt-1 text-xs text-slate-600">
                      {tr.project_name}
                      {tr.client_name ? ` · ${tr.client_name}` : ""}
                    </p>
                    <div className="mt-2 flex flex-wrap gap-1.5 text-[10px] font-semibold">
                      <span className="rounded-full bg-amber-50 px-2 py-0.5 text-amber-800">
                        {tr.pending_count} pending
                      </span>
                      <span className="rounded-full bg-emerald-50 px-2 py-0.5 text-emerald-700">
                        {tr.approved_count} approved
                      </span>
                      {tr.dismissed_count > 0 && (
                        <span className="rounded-full bg-slate-100 px-2 py-0.5 text-slate-600">
                          {tr.dismissed_count} dismissed
                        </span>
                      )}
                    </div>
                  </button>
                );
              })}
            </div>
          )}
        </div>

        <div className="space-y-4 lg:col-span-2">
          {!selectedId ? (
            <EmptyState
              icon={Sparkles}
              title="Select a transcript to review"
              description="Inspect the preserved original transcript, speaker labels, timestamps, and pending AI suggestions requiring your approval."
            />
          ) : loadingDetail || !detail ? (
            <div className="h-48 animate-pulse rounded-2xl bg-slate-100" />
          ) : (
            <div className="space-y-5 rounded-2xl border border-slate-200 bg-white p-5">
              <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-100 pb-4">
                <div>
                  <h4 className="text-lg font-bold text-navy-900">{detail.title}</h4>
                  <div className="mt-1 flex flex-wrap items-center gap-3 text-xs text-slate-500">
                    <Link
                      to={`/projects/${detail.project_id}`}
                      className="font-semibold text-brand-700 hover:underline"
                    >
                      {detail.project_name}
                    </Link>
                    {detail.client_name && <span>Client: {detail.client_name}</span>}
                    {detail.meeting_date && (
                      <span>Meeting: {formatDate(detail.meeting_date)}</span>
                    )}
                    {detail.file_name && <span>File: {detail.file_name}</span>}
                    <span>Imported {formatDateTime(detail.created_at)}</span>
                  </div>
                  {detail.speakers?.length > 0 && (
                    <p className="mt-1.5 flex items-center gap-1.5 text-xs text-slate-600">
                      <Users className="h-3.5 w-3.5 text-slate-400" />
                      Speakers: {detail.speakers.join(", ")}
                    </p>
                  )}
                </div>

                <button
                  type="button"
                  onClick={handleReExtract}
                  disabled={extracting}
                  className="btn-secondary px-3 py-1.5 text-xs"
                >
                  <Sparkles className={`h-3.5 w-3.5 text-brand-600 ${extracting ? "animate-pulse" : ""}`} />
                  {extracting ? "Extracting..." : "Run Gemini Extraction"}
                </button>
              </div>

              {/* AI Suggestions Approval Queue */}
              <div className="space-y-3">
                <h5 className="text-xs font-bold uppercase tracking-wider text-navy-500">
                  AI Suggestions — Approval Required ({detail.suggestions.length})
                </h5>
                {detail.suggestions.length === 0 ? (
                  <p className="rounded-xl bg-slate-50 p-4 text-xs text-slate-500">
                    No AI suggestions saved yet. Click &quot;Run Gemini Extraction&quot; to extract requirements, decisions, deliverables, action items, commitments, deadlines, and unresolved questions.
                  </p>
                ) : (
                  <div className="space-y-3">
                    {detail.suggestions.map((sug) => {
                      const meta = SUGGESTION_META[sug.suggestion_type] || SUGGESTION_META.action_item;
                      const isPending = sug.approval_status === "pending";
                      return (
                        <div
                          key={sug.id}
                          className="rounded-xl border border-slate-200 bg-slate-50/40 p-4"
                        >
                          <div className="flex flex-wrap items-start justify-between gap-2">
                            <div className="space-y-1">
                              <div className="flex flex-wrap items-center gap-2">
                                <span
                                  className={`rounded-full border px-2 py-0.5 text-[11px] font-semibold ${meta.classes}`}
                                >
                                  {meta.label}
                                </span>
                                <span className="text-sm font-bold text-navy-900">
                                  {sug.title}
                                </span>
                                {sug.due_date_text && (
                                  <span className="rounded bg-rose-50 px-1.5 py-0.5 text-[11px] font-semibold text-rose-700">
                                    Due: {sug.due_date_text}
                                  </span>
                                )}
                              </div>
                              <p className="text-xs leading-relaxed text-slate-700">
                                {sug.description}
                              </p>
                            </div>

                            <span
                              className={`rounded-full px-2 py-0.5 text-[11px] font-bold capitalize ${
                                sug.approval_status === "approved"
                                  ? "bg-emerald-100 text-emerald-800"
                                  : sug.approval_status === "dismissed"
                                  ? "bg-slate-200 text-slate-600"
                                  : "bg-amber-100 text-amber-800"
                              }`}
                            >
                              {sug.approval_status}
                            </span>
                          </div>

                          {sug.exact_quotation && (
                            <blockquote className="mt-2.5 border-l-2 border-brand-500 pl-3 text-xs italic text-slate-700">
                              &ldquo;{sug.exact_quotation}&rdquo;
                              <span className="mt-0.5 block not-italic text-[11px] text-slate-500">
                                {sug.speaker || "Unknown speaker"}
                                {sug.timestamp_label ? ` · ${sug.timestamp_label}` : ""}
                                {" · "}
                                <span
                                  className={
                                    sug.is_verified ? "font-semibold text-emerald-700" : "font-semibold text-amber-700"
                                  }
                                >
                                  {sug.is_verified ? "Verified in transcript" : "Unverified quote"}
                                </span>
                              </span>
                            </blockquote>
                          )}

                          {isPending ? (
                            <div className="mt-3 flex flex-wrap gap-2">
                              <button
                                type="button"
                                onClick={() => handleApprove(sug)}
                                disabled={actionId === sug.id}
                                className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
                              >
                                <CheckCircle2 className="h-3.5 w-3.5" />
                                Approve → Create {meta.target}
                              </button>
                              <button
                                type="button"
                                onClick={() => handleDismiss(sug)}
                                disabled={actionId === sug.id}
                                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-600 hover:bg-slate-100 disabled:opacity-50"
                              >
                                <XCircle className="h-3.5 w-3.5" />
                                Dismiss
                              </button>
                            </div>
                          ) : sug.applied_entity_type ? (
                            <p className="mt-2 text-[11px] font-semibold text-emerald-700">
                              Created {sug.applied_entity_type} #{sug.applied_entity_id} in{" "}
                              <Link
                                to={`/projects/${detail.project_id}`}
                                className="underline"
                              >
                                {detail.project_name}
                              </Link>
                            </p>
                          ) : null}
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>

              {/* Preserved Original Transcript */}
              <div className="space-y-2">
                <h5 className="text-xs font-bold uppercase tracking-wider text-navy-500">
                  Original Transcript (Preserved)
                </h5>
                <pre className="max-h-72 overflow-y-auto whitespace-pre-wrap rounded-xl border border-slate-100 bg-slate-50 p-4 font-sans text-xs leading-relaxed text-navy-800">
                  {detail.raw_content}
                </pre>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
