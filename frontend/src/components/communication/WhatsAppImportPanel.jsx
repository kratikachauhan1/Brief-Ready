import { useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  Eye,
  Loader2,
  MessageCircle,
  Search,
  Sparkles,
  Trash2,
  Upload,
} from "lucide-react";
import { api } from "../../api/client";
import AlertBanner from "../ui/AlertBanner";
import EmptyState from "../ui/EmptyState";
import SuggestionCard from "./SuggestionCard";
import { formatDateTime } from "../../utils/format";

export default function WhatsAppImportPanel({
  projectId,
  projects = [],
  onDataChanged,
}) {
  const [selectedProjectId, setSelectedProjectId] = useState(
    projectId ? String(projectId) : projects[0] ? String(projects[0].id) : ""
  );
  const [imports, setImports] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [detail, setDetail] = useState(null);
  const [loading, setLoading] = useState(true);

  const [file, setFile] = useState(null);
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [analyze, setAnalyze] = useState(true);
  const [preview, setPreview] = useState(null);
  const [previewing, setPreviewing] = useState(false);
  const [importing, setImporting] = useState(false);
  const [analyzing, setAnalyzing] = useState(false);
  const [msgSearch, setMsgSearch] = useState("");

  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    if (projectId) setSelectedProjectId(String(projectId));
  }, [projectId]);

  const effectivePid = projectId ? Number(projectId) : selectedProjectId ? Number(selectedProjectId) : null;

  const loadList = useCallback(async () => {
    setLoading(true);
    try {
      const list = await api.listWhatsAppImports(effectivePid);
      setImports(list || []);
    } catch (err) {
      setError(err.message || "Could not load WhatsApp imports.");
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
      const d = await api.getWhatsAppImport(id);
      setDetail(d);
    } catch (err) {
      setError(err.message || "Could not load WhatsApp conversation.");
    }
  }, []);

  useEffect(() => {
    loadList();
  }, [loadList]);

  useEffect(() => {
    loadDetail(selectedId);
  }, [selectedId, loadDetail]);

  async function handlePreview() {
    if (!file) {
      setError("Choose an exported WhatsApp .txt file first.");
      return;
    }
    setPreviewing(true);
    setError("");
    setPreview(null);
    try {
      const fd = new FormData();
      fd.append("file", file);
      if (effectivePid) fd.append("project_id", String(effectivePid));
      const res = await api.previewWhatsAppFile(fd);
      setPreview(res);
    } catch (err) {
      setError(err.message || "Could not parse WhatsApp export.");
    } finally {
      setPreviewing(false);
    }
  }

  async function handleImport(e) {
    e.preventDefault();
    setError("");
    setNotice("");
    if (!effectivePid) {
      setError("Please select a project.");
      return;
    }
    if (!file) {
      setError("Please select a WhatsApp exported .txt file.");
      return;
    }
    setImporting(true);
    try {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("project_id", String(effectivePid));
      if (title.trim()) fd.append("title", title.trim());
      if (description.trim()) fd.append("description", description.trim());
      fd.append("analyze", analyze ? "true" : "false");

      const created = await api.importWhatsAppFile(fd);
      setFile(null);
      setTitle("");
      setDescription("");
      setPreview(null);
      const input = document.getElementById("round3-whatsapp-input");
      if (input) input.value = "";
      setSelectedId(created.id);
      setDetail(created);
      await loadList();
      if (onDataChanged) onDataChanged();
      if (created.analysis?.status === "failed") {
        setError(`Imported chat, but AI analysis failed: ${created.analysis.message}`);
      } else {
        setNotice(
          `Imported "${created.title}" (${created.message_count} messages). ${
            created.analysis?.message || "Ready for AI analysis."
          }`
        );
      }
    } catch (err) {
      setError(err.message || "WhatsApp import failed.");
    } finally {
      setImporting(false);
    }
  }

  async function handleReAnalyze(id) {
    setAnalyzing(true);
    setError("");
    setNotice("");
    try {
      const res = await api.analyzeWhatsAppImport(id);
      if (res.status === "failed") setError(res.message);
      else setNotice(res.message);
      await loadDetail(id);
      await loadList();
      if (onDataChanged) onDataChanged();
    } catch (err) {
      setError(err.message || "Analysis failed.");
    } finally {
      setAnalyzing(false);
    }
  }

  async function handleDelete(imp) {
    if (!window.confirm(`Delete imported WhatsApp chat "${imp.title}"?`)) return;
    try {
      await api.deleteWhatsAppImport(imp.id);
      if (selectedId === imp.id) {
        setSelectedId(null);
        setDetail(null);
      }
      await loadList();
      if (onDataChanged) onDataChanged();
      setNotice("WhatsApp import deleted.");
    } catch (err) {
      setError(err.message || "Could not delete import.");
    }
  }

  const filteredMessages = (detail?.messages || []).filter((m) => {
    if (!msgSearch.trim()) return true;
    const q = msgSearch.toLowerCase();
    return (
      (m.content || "").toLowerCase().includes(q) ||
      (m.sender || "").toLowerCase().includes(q)
    );
  });

  return (
    <div className="space-y-5">
      {notice && <AlertBanner variant="success" message={notice} onDismiss={() => setNotice("")} />}
      {error && <AlertBanner variant="error" message={error} onDismiss={() => setError("")} />}

      {/* Import Form */}
      <form onSubmit={handleImport} className="space-y-3 rounded-lg border border-zinc-200 bg-zinc-50/70 p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="text-sm font-semibold text-navy-900">Import WhatsApp Chat (.txt)</h3>
            <p className="text-xs text-zinc-500">
              In WhatsApp: Open chat → More → Export chat → Without media → Upload the .txt file here.
            </p>
          </div>
          <span className="rounded-md border border-emerald-200 bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-700">
            Android &amp; iOS Formats
          </span>
        </div>

        <div className="grid gap-3 sm:grid-cols-2">
          {!projectId && (
            <div className="sm:col-span-2">
              <label className="form-label">Project *</label>
              <select
                className="form-input"
                value={selectedProjectId}
                onChange={(e) => {
                  setSelectedProjectId(e.target.value);
                  setPreview(null);
                }}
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
            <label htmlFor="round3-whatsapp-input" className="form-label">
              Exported Chat File (.txt) *
            </label>
            <input
              id="round3-whatsapp-input"
              type="file"
              accept=".txt,text/plain"
              onChange={(e) => {
                setFile(e.target.files?.[0] || null);
                setPreview(null);
              }}
              className="form-input bg-white py-2 text-xs file:mr-3 file:rounded-md file:border-0 file:bg-zinc-100 file:px-3 file:py-1 file:text-xs file:font-medium file:text-navy-900"
              required
            />
          </div>

          <div>
            <label className="form-label">Conversation Title (optional)</label>
            <input
              type="text"
              className="form-input text-xs"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g., Client Feedback Thread (Jan)"
            />
          </div>

          <div>
            <label className="form-label">Notes (optional)</label>
            <input
              type="text"
              className="form-input text-xs"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Context for this chat export..."
            />
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
          <label className="inline-flex cursor-pointer items-center gap-2 text-xs text-zinc-700">
            <input
              type="checkbox"
              checked={analyze}
              onChange={(e) => setAnalyze(e.target.checked)}
              className="rounded border-zinc-300 text-brand-600"
            />
            Run AI analysis &amp; scope-change checks after import
          </label>
          <div className="flex gap-2">
            <button
              type="button"
              onClick={handlePreview}
              disabled={!file || previewing}
              className="btn-secondary px-3 py-1.5 text-xs"
            >
              {previewing ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Eye className="h-3.5 w-3.5" />}
              Preview Chat
            </button>
            <button
              type="submit"
              disabled={importing || preview?.is_duplicate_in_project}
              className="btn-primary px-3.5 py-1.5 text-xs"
            >
              {importing ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Upload className="h-3.5 w-3.5" />}
              {importing ? "Importing..." : "Import & Analyze"}
            </button>
          </div>
        </div>

        {/* Live Preview before saving */}
        {preview && (
          <div className="space-y-3 rounded-lg border border-zinc-200 bg-white p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <p className="text-xs font-semibold text-navy-900">
                  Preview: {preview.original_filename} ({preview.message_count} messages)
                </p>
                <p className="text-[11px] text-zinc-500">
                  Format: {preview.detected_format} ({preview.date_order.toUpperCase()}) · Senders:{" "}
                  {preview.senders.join(", ") || "None"} · {preview.first_timestamp} → {preview.last_timestamp}
                </p>
              </div>
              {preview.system_message_count > 0 && (
                <span className="rounded bg-zinc-100 px-2 py-0.5 text-[10px] font-medium text-zinc-600">
                  {preview.system_message_count} system msg
                </span>
              )}
            </div>

            {preview.is_duplicate_in_project && (
              <div className="flex items-center gap-2 rounded-md border border-amber-200 bg-amber-50 p-2.5 text-xs text-amber-900">
                <AlertTriangle className="h-4 w-4 shrink-0" />
                This exact chat was already imported as &ldquo;{preview.duplicate_import_title}&rdquo;. Duplicate imports are blocked.
              </div>
            )}

            {preview.warnings?.length > 0 && (
              <p className="text-[11px] text-amber-700">{preview.warnings.join(" · ")}</p>
            )}

            <div className="max-h-56 space-y-1.5 overflow-y-auto rounded-md border border-zinc-100 bg-zinc-50 p-3 text-xs">
              {preview.sample_messages.map((m) => (
                <div key={m.seq} className={m.is_system_message ? "text-center italic text-zinc-400" : ""}>
                  {m.is_system_message ? (
                    <span>{m.content}</span>
                  ) : (
                    <>
                      <span className="font-mono text-[10px] text-zinc-400">[{m.timestamp_raw}] </span>
                      <span className="font-semibold text-navy-900">{m.sender}: </span>
                      <span className="whitespace-pre-wrap text-zinc-700">{m.content}</span>
                    </>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}
      </form>

      {/* Imported Chats List + Detail */}
      <div className="grid gap-5 lg:grid-cols-3">
        <div className="space-y-2.5">
          <h4 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
            Imported Chats ({imports.length})
          </h4>
          {loading ? (
            <div className="h-24 animate-pulse rounded-lg bg-zinc-100" />
          ) : imports.length === 0 ? (
            <EmptyState
              icon={MessageCircle}
              title="No WhatsApp chats yet"
              description="Upload an exported .txt file above to parse messages and extract requirements, instructions, and deadlines."
            />
          ) : (
            <div className="space-y-2">
              {imports.map((imp) => {
                const active = selectedId === imp.id;
                return (
                  <button
                    key={imp.id}
                    type="button"
                    onClick={() => setSelectedId(imp.id)}
                    className={`w-full rounded-lg border p-3 text-left transition-colors ${
                      active
                        ? "border-navy-900 bg-zinc-50 ring-1 ring-navy-900/10"
                        : "border-zinc-200 bg-white hover:border-zinc-300"
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <p className="truncate text-xs font-semibold text-navy-900">{imp.title}</p>
                      <span className="shrink-0 rounded bg-emerald-50 px-1.5 py-0.5 text-[10px] font-medium text-emerald-700">
                        {imp.message_count} msg
                      </span>
                    </div>
                    <p className="mt-1 truncate text-[11px] text-zinc-500">
                      {imp.senders.join(", ") || imp.original_filename}
                    </p>
                    <div className="mt-1.5 flex flex-wrap gap-2 text-[10px] text-zinc-500">
                      {imp.pending_count > 0 && (
                        <span className="font-medium text-amber-700">{imp.pending_count} pending</span>
                      )}
                      {imp.approved_count > 0 && (
                        <span className="font-medium text-emerald-700">{imp.approved_count} approved</span>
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
              icon={MessageCircle}
              title="Select a chat to inspect"
              description="Browse parsed messages with sender names and timestamps, and review AI-extracted items before approving."
            />
          ) : (
            <div className="space-y-4 rounded-lg border border-zinc-200 bg-white p-4">
              <div className="flex flex-wrap items-start justify-between gap-3 border-b border-zinc-100 pb-3">
                <div>
                  <h4 className="text-base font-semibold text-navy-900">{detail.title}</h4>
                  <p className="mt-0.5 text-xs text-zinc-500">
                    {detail.original_filename} · {detail.message_count} messages · {detail.senders.join(", ")} · Imported {formatDateTime(detail.created_at)}
                  </p>
                </div>
                <div className="flex gap-1.5">
                  <button
                    type="button"
                    onClick={() => handleReAnalyze(detail.id)}
                    disabled={analyzing}
                    className="btn-secondary px-2.5 py-1.5 text-xs"
                  >
                    <Sparkles className={`h-3.5 w-3.5 text-brand-600 ${analyzing ? "animate-pulse" : ""}`} />
                    {analyzing ? "Analyzing..." : "Run AI Analysis"}
                  </button>
                  <button
                    type="button"
                    onClick={() => handleDelete(detail)}
                    className="rounded-md border border-rose-200 px-2 py-1.5 text-xs text-rose-600 hover:bg-rose-50"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>

              {/* Extracted Suggestions */}
              <div className="space-y-2.5">
                <h5 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
                  Extracted Intelligence — Approval Required ({detail.suggestions?.length || 0})
                </h5>
                {(!detail.suggestions || detail.suggestions.length === 0) ? (
                  <p className="rounded-md bg-zinc-50 p-3 text-xs text-zinc-500">
                    No AI suggestions yet. Click &ldquo;Run AI Analysis&rdquo; to analyze discussions, suggestions, instructions, confirmed decisions, and scope changes.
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

              {/* Full Preserved Conversation */}
              <div className="space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h5 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
                    Original Conversation ({filteredMessages.length}/{detail.messages.length})
                  </h5>
                  <div className="relative">
                    <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3 w-3 -translate-y-1/2 text-zinc-400" />
                    <input
                      type="text"
                      value={msgSearch}
                      onChange={(e) => setMsgSearch(e.target.value)}
                      placeholder="Filter messages..."
                      className="form-input py-1 pl-7 text-xs"
                    />
                  </div>
                </div>
                <div className="max-h-80 space-y-2 overflow-y-auto rounded-md border border-zinc-200 bg-zinc-50/70 p-3">
                  {filteredMessages.map((m) => (
                    <div
                      key={m.id}
                      className={
                        m.is_system_message
                          ? "rounded bg-zinc-200/60 px-2.5 py-1 text-center text-[11px] italic text-zinc-500"
                          : "rounded-md border border-zinc-200 bg-white px-3 py-2 text-xs"
                      }
                    >
                      {m.is_system_message ? (
                        <span>{m.content}</span>
                      ) : (
                        <>
                          <div className="mb-0.5 flex flex-wrap items-center justify-between gap-2 text-[11px]">
                            <span className="font-semibold text-navy-900">{m.sender}</span>
                            <span className="font-mono text-zinc-400">{m.timestamp_raw}</span>
                          </div>
                          <p className="whitespace-pre-wrap leading-relaxed text-zinc-700">{m.content}</p>
                        </>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
