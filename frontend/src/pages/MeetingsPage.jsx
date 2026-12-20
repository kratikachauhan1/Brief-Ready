import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  CalendarClock,
  Check,
  Copy,
  ExternalLink,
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
  scheduled: { label: "Scheduled", classes: "bg-brand-50 text-brand-700 border-brand-200" },
  in_progress: { label: "In Progress", classes: "bg-amber-50 text-amber-800 border-amber-200" },
  completed: { label: "Completed", classes: "bg-emerald-50 text-emerald-700 border-emerald-200" },
  cancelled: { label: "Cancelled", classes: "bg-slate-100 text-slate-600 border-slate-200" },
};

export default function MeetingsPage() {
  const [meetings, setMeetings] = useState([]);
  const [googleStatus, setGoogleStatus] = useState(null);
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
      const [mList, st] = await Promise.all([
        api.listMeetings(),
        api.getGoogleMeetStatus().catch(() => null),
      ]);
      setMeetings(mList || []);
      setGoogleStatus(st);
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
    <div className="space-y-6">
      {notice && (
        <AlertBanner variant="success" message={notice} onDismiss={() => setNotice("")} />
      )}
      {error && (
        <AlertBanner variant="error" message={error} onDismiss={() => setError("")} />
      )}

      {googleStatus?.needs_reconnect && (
        <div className="flex flex-col items-start justify-between gap-3 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-950 sm:flex-row sm:items-center">
          <div>
            <p className="font-bold">Reconnect Google to enable Google Meet scheduling</p>
            <p className="mt-0.5 text-xs text-amber-900">
              Your existing Google connection only has read-only Calendar permission. Reconnect once to grant <code>calendar.events</code> permission so BriefReady can generate real Meet links automatically.
            </p>
          </div>
          <button
            type="button"
            onClick={handleReconnect}
            disabled={reconnecting}
            className="inline-flex shrink-0 items-center gap-1.5 rounded-xl bg-amber-600 px-4 py-2 text-xs font-semibold text-white hover:bg-amber-700"
          >
            <ExternalLink className="h-3.5 w-3.5" />
            {reconnecting ? "Redirecting..." : "Reconnect Google"}
          </button>
        </div>
      )}

      <div className="surface-card flex flex-wrap items-center justify-between gap-4 p-5">
        <div>
          <h2 className="text-base font-bold text-navy-900">
            Client Meetings ({loading ? "…" : meetings.length})
          </h2>
          <p className="text-xs text-slate-500">
            Schedule Google Meet calls tied to your clients and projects. Live tab-capture transcription comes in Phase B/C.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link to="/integrations/google-meet" className="btn-secondary px-3.5 py-2 text-xs">
            <Video className="h-4 w-4" />
            Fallback Transcript Import
          </Link>
          <button
            type="button"
            onClick={() => setModalOpen(true)}
            className="btn-primary px-4 py-2 text-xs"
          >
            <Plus className="h-4 w-4" />
            Schedule Meeting
          </button>
        </div>
      </div>

      {loading ? (
        <div className="space-y-3">
          {[1, 2].map((i) => (
            <div key={i} className="h-28 animate-pulse rounded-2xl bg-slate-100" />
          ))}
        </div>
      ) : meetings.length === 0 ? (
        <div className="surface-card p-6">
          <EmptyState
            icon={CalendarClock}
            title="No meetings scheduled yet"
            description="Schedule a meeting linked to a client and project to generate a real Google Meet link you can share and join from BriefReady."
            action={
              <button
                type="button"
                onClick={() => setModalOpen(true)}
                className="btn-primary"
              >
                <Plus className="h-4 w-4" />
                Schedule First Meeting
              </button>
            }
          />
        </div>
      ) : (
        <div className="space-y-3">
          {meetings.map((m) => {
            const stMeta = MEETING_STATUS_META[m.status] || MEETING_STATUS_META.scheduled;
            return (
              <div
                key={m.id}
                className="surface-card flex flex-col justify-between gap-4 p-5 sm:flex-row sm:items-center"
              >
                <div className="space-y-1.5">
                  <div className="flex flex-wrap items-center gap-2">
                    <h3 className="text-base font-bold text-navy-900">{m.title}</h3>
                    <span
                      className={`rounded-full border px-2.5 py-0.5 text-xs font-semibold ${stMeta.classes}`}
                    >
                      {stMeta.label}
                    </span>
                    {m.conference_status === "pending" && (
                      <span className="rounded-full bg-amber-50 px-2 py-0.5 text-[11px] font-semibold text-amber-800">
                        Meet link pending
                      </span>
                    )}
                  </div>
                  <div className="flex flex-wrap items-center gap-3 text-xs text-slate-600">
                    <Link
                      to={`/projects/${m.project_id}`}
                      className="font-semibold text-brand-700 hover:underline"
                    >
                      {m.project_name}
                    </Link>
                    {m.client_id && (
                      <Link
                        to={`/clients/${m.client_id}`}
                        className="font-medium text-navy-800 hover:underline"
                      >
                        Client: {m.client_name}
                      </Link>
                    )}
                    <span>{formatDateTime(m.start_time)}</span>
                    {m.meeting_code && (
                      <span className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[11px] font-semibold text-navy-700">
                        {m.meeting_code}
                      </span>
                    )}
                  </div>
                  {m.attendees?.length > 0 && (
                    <p className="flex items-center gap-1.5 text-xs text-slate-500">
                      <Users className="h-3.5 w-3.5 text-slate-400" />
                      {m.attendees.join(", ")}
                    </p>
                  )}
                </div>

                <div className="flex shrink-0 flex-wrap items-center gap-2">
                  {m.meet_link ? (
                    <>
                      <a
                        href={m.meet_link}
                        target="_blank"
                        rel="noreferrer"
                        className="btn-primary px-3.5 py-2 text-xs"
                      >
                        <ExternalLink className="h-3.5 w-3.5" />
                        Join Meeting
                      </a>
                      <button
                        type="button"
                        onClick={() => handleCopyLink(m)}
                        className="btn-secondary px-3 py-2 text-xs"
                      >
                        {copiedId === m.id ? (
                          <>
                            <Check className="h-3.5 w-3.5 text-emerald-600" />
                            Copied
                          </>
                        ) : (
                          <>
                            <Copy className="h-3.5 w-3.5" />
                            Copy Link
                          </>
                        )}
                      </button>
                    </>
                  ) : m.calendar_event_id ? (
                    <button
                      type="button"
                      onClick={() => handleRefreshLink(m)}
                      disabled={refreshingId === m.id}
                      className="btn-secondary px-3 py-2 text-xs"
                    >
                      <RefreshCw
                        className={`h-3.5 w-3.5 ${refreshingId === m.id ? "animate-spin" : ""}`}
                      />
                      Refresh Meet Link
                    </button>
                  ) : null}

                  <button
                    type="button"
                    onClick={() => handleDelete(m)}
                    className="rounded-xl border border-slate-200 p-2 text-slate-400 hover:border-rose-200 hover:bg-rose-50 hover:text-rose-600"
                    aria-label={`Delete ${m.title}`}
                  >
                    <Trash2 className="h-4 w-4" />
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
