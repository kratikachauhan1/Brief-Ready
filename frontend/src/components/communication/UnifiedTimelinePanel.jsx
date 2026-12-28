import { useCallback, useEffect, useState } from "react";
import {
  CalendarClock,
  ChevronDown,
  ChevronUp,
  Download,
  ExternalLink,
  FileAudio,
  FileText,
  MessageCircle,
  MessageSquareText,
  Search,
} from "lucide-react";
import { api } from "../../api/client";
import AlertBanner from "../ui/AlertBanner";
import EmptyState from "../ui/EmptyState";
import { formatDateTime } from "../../utils/format";

const KIND_META = {
  audio_recording: { label: "Audio Recording", icon: FileAudio, badge: "bg-indigo-50 text-indigo-700 border-indigo-200" },
  whatsapp_chat: { label: "WhatsApp Chat", icon: MessageCircle, badge: "bg-emerald-50 text-emerald-700 border-emerald-200" },
  meeting: { label: "Meeting", icon: CalendarClock, badge: "bg-brand-50 text-brand-700 border-brand-200" },
  transcript: { label: "Transcript", icon: FileText, badge: "bg-sky-50 text-sky-700 border-sky-200" },
  manual_source: { label: "Conversation Note", icon: MessageSquareText, badge: "bg-zinc-100 text-zinc-700 border-zinc-200" },
};

export default function UnifiedTimelinePanel({ projectId, onJumpSection }) {
  const [entries, setEntries] = useState([]);
  const [kindFilter, setKindFilter] = useState("all");
  const [search, setSearch] = useState("");
  const [order, setOrder] = useState("desc");
  const [expanded, setExpanded] = useState({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadTimeline = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await api.getProjectTimeline(projectId, {
        kind: kindFilter,
        search,
        order,
      });
      setEntries(data || []);
    } catch (err) {
      setError(err.message || "Could not load communication timeline.");
    } finally {
      setLoading(false);
    }
  }, [projectId, kindFilter, search, order]);

  useEffect(() => {
    loadTimeline();
  }, [loadTimeline]);

  function toggleExpand(id) {
    setExpanded((prev) => ({ ...prev, [id]: !prev[id] }));
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="text-sm font-semibold text-navy-900">
            Unified Communication Timeline ({entries.length})
          </h3>
          <p className="text-xs text-zinc-500">
            Meetings, audio recordings, WhatsApp chats, and notes connected with their extracted intelligence.
          </p>
        </div>
        {onJumpSection && (
          <div className="flex flex-wrap gap-1.5">
            <button type="button" onClick={() => onJumpSection("audio")} className="btn-secondary px-2.5 py-1.5 text-xs">
              <FileAudio className="h-3.5 w-3.5" /> Upload Audio
            </button>
            <button type="button" onClick={() => onJumpSection("whatsapp")} className="btn-secondary px-2.5 py-1.5 text-xs">
              <MessageCircle className="h-3.5 w-3.5" /> Import WhatsApp
            </button>
          </div>
        )}
      </div>

      {/* Filters */}
      <div className="flex flex-wrap items-center gap-2">
        <div className="relative w-full flex-1 sm:min-w-[200px]">
          <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-zinc-400" />
          <input
            type="text"
            className="form-input py-1.5 pl-8 text-xs"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search conversations, speakers, quotes..."
          />
        </div>
        <select className="form-input w-auto py-1.5 text-xs" value={kindFilter} onChange={(e) => setKindFilter(e.target.value)}>
          <option value="all">All sources</option>
          <option value="meeting">Meetings</option>
          <option value="audio_recording">Audio recordings</option>
          <option value="whatsapp_chat">WhatsApp chats</option>
          <option value="transcript">Transcripts</option>
          <option value="manual_source">Manual notes</option>
        </select>
        <select className="form-input w-auto py-1.5 text-xs" value={order} onChange={(e) => setOrder(e.target.value)}>
          <option value="desc">Newest first</option>
          <option value="asc">Oldest first</option>
        </select>
      </div>

      {error && <AlertBanner variant="error" message={error} onDismiss={() => setError("")} />}

      {loading ? (
        <div className="space-y-2.5">
          <div className="h-20 animate-pulse rounded-lg bg-zinc-100" />
          <div className="h-20 animate-pulse rounded-lg bg-zinc-100" />
        </div>
      ) : entries.length === 0 ? (
        <EmptyState
          icon={MessageSquareText}
          title="No communications in this timeline yet"
          description="Upload an audio call recording, import a WhatsApp .txt export, schedule a meeting, or add a conversation note."
        />
      ) : (
        <div className="relative space-y-3 before:absolute before:bottom-4 before:left-4 before:top-4 before:w-px before:bg-zinc-200">
          {entries.map((entry) => {
            const meta = KIND_META[entry.entry_kind] || KIND_META.manual_source;
            const Icon = meta.icon;
            const isOpen = Boolean(expanded[entry.entry_id]);
            return (
              <div key={entry.entry_id} className="relative pl-10">
                <span className="absolute left-1.5 top-4 flex h-5 w-5 items-center justify-center rounded-full border border-zinc-200 bg-white text-zinc-600">
                  <Icon className="h-3 w-3" />
                </span>

                <div className="rounded-lg border border-zinc-200 bg-white p-4">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className={`rounded-md border px-2 py-0.5 text-[10px] font-medium ${meta.badge}`}>
                          {meta.label}
                        </span>
                        <span className="rounded bg-zinc-100 px-1.5 py-0.5 text-[10px] font-medium capitalize text-zinc-600">
                          {entry.status}
                        </span>
                        {entry.approval_summary?.pending > 0 && (
                          <span className="rounded bg-amber-50 px-1.5 py-0.5 text-[10px] font-medium text-amber-800">
                            {entry.approval_summary.pending} pending review
                          </span>
                        )}
                        {entry.approval_summary?.approved > 0 && (
                          <span className="rounded bg-emerald-50 px-1.5 py-0.5 text-[10px] font-medium text-emerald-700">
                            {entry.approval_summary.approved} approved
                          </span>
                        )}
                      </div>
                      <h4 className="mt-1.5 text-sm font-semibold text-navy-900">{entry.title}</h4>
                      <p className="mt-0.5 text-xs text-zinc-500">
                        {formatDateTime(entry.event_at)}
                        {entry.speakers?.length > 0 ? ` · ${entry.speakers.join(", ")}` : ""}
                        {entry.message_count ? ` · ${entry.message_count} messages` : ""}
                      </p>
                      {entry.subtitle && (
                        <p className="mt-1 text-xs text-zinc-600">{entry.subtitle}</p>
                      )}
                    </div>

                    <div className="flex shrink-0 items-center gap-1.5">
                      {entry.meet_link && (
                        <a
                          href={entry.meet_link}
                          target="_blank"
                          rel="noreferrer"
                          className="btn-secondary px-2 py-1 text-[11px]"
                        >
                          <ExternalLink className="h-3 w-3" /> Meet
                        </a>
                      )}
                      {entry.audio_download_url && (
                        <a
                          href={api.getAudioDownloadUrl(entry.audio_recording_id)}
                          className="btn-secondary px-2 py-1 text-[11px]"
                        >
                          <Download className="h-3 w-3" /> Audio
                        </a>
                      )}
                      <button
                        type="button"
                        onClick={() => toggleExpand(entry.entry_id)}
                        className="btn-secondary px-2.5 py-1 text-[11px]"
                      >
                        {isOpen ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
                        {isOpen ? "Hide Evidence" : "Open Evidence"}
                      </button>
                    </div>
                  </div>

                  {/* Compact linked items summary */}
                  {entry.linked_items?.length > 0 && (
                    <div className="mt-3 flex flex-wrap gap-1.5 border-t border-zinc-100 pt-2.5">
                      {entry.linked_items.slice(0, isOpen ? 100 : 5).map((li) => (
                        <span
                          key={`${li.item_kind}-${li.id}`}
                          className={`rounded-md border px-2 py-0.5 text-[11px] ${
                            li.item_kind === "change_alert"
                              ? "border-rose-200 bg-rose-50 text-rose-800"
                              : li.approval_status === "approved"
                              ? "border-emerald-200 bg-emerald-50 text-emerald-800"
                              : "border-zinc-200 bg-zinc-50 text-zinc-700"
                          }`}
                        >
                          <strong className="capitalize">{li.item_kind.replace("_", " ")}:</strong> {li.title}
                        </span>
                      ))}
                      {!isOpen && entry.linked_items.length > 5 && (
                        <span className="text-[11px] text-zinc-400">
                          +{entry.linked_items.length - 5} more
                        </span>
                      )}
                    </div>
                  )}

                  {/* Expanded Original Evidence */}
                  {isOpen && (
                    <div className="mt-3 space-y-3 border-t border-zinc-100 pt-3">
                      {entry.audio_recording_id && (
                        <div className="rounded-md border border-zinc-200 bg-zinc-50 p-2.5">
                          <audio controls className="w-full" src={api.getAudioStreamUrl(entry.audio_recording_id)} />
                        </div>
                      )}

                      {entry.whatsapp_messages?.length > 0 ? (
                        <div className="max-h-72 space-y-1.5 overflow-y-auto rounded-md border border-zinc-200 bg-zinc-50 p-3 text-xs">
                          {entry.whatsapp_messages.map((m) => (
                            <div
                              key={m.id}
                              className={
                                m.is_system_message
                                  ? "text-center text-[11px] italic text-zinc-400"
                                  : "rounded border border-zinc-200 bg-white px-2.5 py-1.5"
                              }
                            >
                              {!m.is_system_message && (
                                <div className="flex justify-between gap-2 text-[10px]">
                                  <span className="font-semibold text-navy-900">{m.sender}</span>
                                  <span className="font-mono text-zinc-400">{m.timestamp_raw}</span>
                                </div>
                              )}
                              <p className="whitespace-pre-wrap text-zinc-700">{m.content}</p>
                            </div>
                          ))}
                        </div>
                      ) : entry.raw_content ? (
                        <pre className="max-h-72 overflow-y-auto whitespace-pre-wrap rounded-md border border-zinc-200 bg-zinc-50 p-3 font-sans text-xs leading-relaxed text-zinc-700">
                          {entry.raw_content}
                        </pre>
                      ) : (
                        <p className="text-xs italic text-zinc-400">No transcript attached to this record yet.</p>
                      )}
                    </div>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
