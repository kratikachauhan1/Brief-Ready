import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import {
  AlertTriangle,
  ArrowRight,
  Calendar,
  CheckCircle2,
  Download,
  ExternalLink,
  Loader2,
  LogOut,
  MessageSquareText,
  RefreshCw,
  Users,
  Video,
} from "lucide-react";
import { api } from "../api/client";
import AlertBanner from "../components/ui/AlertBanner";
import EmptyState from "../components/ui/EmptyState";
import { formatDateTime } from "../utils/format";

export default function GoogleMeetPage() {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();

  const [statusInfo, setStatusInfo] = useState(null);
  const [meetings, setMeetings] = useState([]);
  const [calendarEvents, setCalendarEvents] = useState([]);
  const [projects, setProjects] = useState([]);
  const [selectedMeeting, setSelectedMeeting] = useState(null);
  const [targetProjectId, setTargetProjectId] = useState("");
  const [customTitle, setCustomTitle] = useState("");

  const [loadingStatus, setLoadingStatus] = useState(true);
  const [connecting, setConnecting] = useState(false);
  const [authFailed, setAuthFailed] = useState(false);
  const [loadingMeetings, setLoadingMeetings] = useState(false);
  const [importing, setImporting] = useState(false);
  const [error, setError] = useState("");
  const [meetWarning, setMeetWarning] = useState("");
  const [notice, setNotice] = useState("");

  const loadMeetingsAndProjects = useCallback(async () => {
    setLoadingMeetings(true);
    setError("");
    setMeetWarning("");
    try {
      const [meetResult, calResult, projResult] = await Promise.allSettled([
        api.listGoogleMeetings(),
        api.listGoogleCalendarEvents(),
        api.listProjects(),
      ]);

      if (meetResult.status === "fulfilled") {
        setMeetings(meetResult.value.meetings || []);
      } else {
        setMeetings([]);
        setMeetWarning(
          `Meet transcript API: ${meetResult.reason?.message || "Unavailable for this account."}`
        );
      }

      if (calResult.status === "fulfilled") {
        setCalendarEvents(calResult.value.events || []);
      } else {
        setCalendarEvents([]);
        const calMsg = calResult.reason?.message || "Unable to fetch Calendar events.";
        if (calMsg.toLowerCase().includes("permission")) {
          setMeetWarning((prev) => (prev ? `${prev} | ${calMsg}` : calMsg));
        } else {
          setError(calMsg);
        }
      }

      if (projResult.status === "fulfilled") {
        const projList = projResult.value || [];
        setProjects(projList);
        if (projList.length > 0) {
          setTargetProjectId((prev) => prev || String(projList[0].id));
        }
      }
    } finally {
      setLoadingMeetings(false);
    }
  }, []);

  const loadStatus = useCallback(async () => {
    setLoadingStatus(true);
    try {
      const st = await api.getGoogleMeetStatus();
      setStatusInfo(st);
      if (st.connected) {
        setAuthFailed(false);
        await loadMeetingsAndProjects();
      } else {
        const projList = await api.listProjects();
        setProjects(projList || []);
      }
    } catch (err) {
      setError(err.message || "Could not check Google Meet integration status.");
    } finally {
      setLoadingStatus(false);
    }
  }, [loadMeetingsAndProjects]);

  useEffect(() => {
    const oauthError = searchParams.get("oauth_error");
    const connected = searchParams.get("connected");
    if (oauthError) {
      setAuthFailed(true);
      setError(`Authentication failed: ${oauthError}`);
      setSearchParams({}, { replace: true });
    } else if (connected === "1") {
      setAuthFailed(false);
      setNotice("Google Workspace account connected successfully.");
      setSearchParams({}, { replace: true });
    }
    loadStatus();
  }, [loadStatus, searchParams, setSearchParams]);

  async function handleConnect() {
    setError("");
    setAuthFailed(false);
    setConnecting(true);
    try {
      const { auth_url } = await api.getGoogleMeetAuthUrl();
      window.location.href = auth_url;
    } catch (err) {
      setConnecting(false);
      setAuthFailed(true);
      setError(err.message || "Could not start Google OAuth flow.");
    }
  }

  async function handleDisconnect() {
    setError("");
    setMeetWarning("");
    setNotice("");
    try {
      await api.disconnectGoogleMeet();
      setMeetings([]);
      setCalendarEvents([]);
      setSelectedMeeting(null);
      setAuthFailed(false);
      setNotice("Disconnected Google Account.");
      await loadStatus();
    } catch (err) {
      setError(err.message || "Failed to disconnect.");
    }
  }

  async function handleImport() {
    if (!selectedMeeting || !targetProjectId) return;
    setImporting(true);
    setError("");
    setNotice("");
    try {
      const res = await api.importGoogleMeeting({
        project_id: Number(targetProjectId),
        conference_record_name: selectedMeeting.conference_record_name,
        transcript_name: selectedMeeting.transcript_name,
        title: customTitle.trim() || null,
        analyze: true,
      });
      navigate(`/projects/${targetProjectId}`, {
        state: {
          banner: `Imported ${res.entry_count} Google Meet transcript entries. ${res.analysis.message}`,
        },
      });
    } catch (err) {
      setError(err.message || "Failed to import transcript.");
    } finally {
      setImporting(false);
    }
  }

  // Determine exact human-readable status label
  let connectionLabel = "Checking...";
  let badgeStyle = "bg-slate-400/20 text-slate-200 ring-slate-300/30";
  if (!loadingStatus) {
    if (connecting) {
      connectionLabel = "Connecting...";
      badgeStyle = "bg-brand-400/25 text-brand-100 ring-brand-300/40";
    } else if (!statusInfo?.configured) {
      connectionLabel = "Not configured";
      badgeStyle = "bg-amber-400/20 text-amber-200 ring-amber-300/30";
    } else if (authFailed) {
      connectionLabel = "Authentication failed";
      badgeStyle = "bg-rose-400/20 text-rose-200 ring-rose-300/30";
    } else if (statusInfo?.connected) {
      connectionLabel = "Connected";
      badgeStyle = "bg-emerald-400/20 text-emerald-200 ring-emerald-300/30";
    } else {
      connectionLabel = "Not connected";
      badgeStyle = "bg-amber-400/20 text-amber-200 ring-amber-300/30";
    }
  }

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      {notice && (
        <AlertBanner
          variant="success"
          message={notice}
          onDismiss={() => setNotice("")}
        />
      )}
      {error && (
        <AlertBanner
          variant="error"
          title="Google Meet Integration"
          message={error}
          onDismiss={() => setError("")}
        />
      )}
      {meetWarning && (
        <AlertBanner
          variant="info"
          title="Transcript Access Notice"
          message={meetWarning}
          onDismiss={() => setMeetWarning("")}
        />
      )}

      {/* Connection card */}
      <div className="surface-card overflow-hidden">
        <div className="flex flex-col gap-5 border-b border-slate-100 bg-gradient-to-r from-navy-900 to-navy-800 p-6 text-white sm:flex-row sm:items-center sm:justify-between sm:p-7">
          <div className="flex items-start gap-4">
            <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-white/10 text-brand-200 ring-1 ring-white/15">
              <Video className="h-6 w-6" />
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <span
                  className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1 ${badgeStyle}`}
                >
                  {connecting ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : statusInfo?.connected ? (
                    <CheckCircle2 className="h-3.5 w-3.5" />
                  ) : (
                    <AlertTriangle className="h-3.5 w-3.5" />
                  )}
                  {connectionLabel}
                </span>
                {statusInfo?.connected && statusInfo.account_email && (
                  <span className="text-xs text-slate-300">
                    {statusInfo.account_name ? `${statusInfo.account_name} · ` : ""}
                    {statusInfo.account_email}
                  </span>
                )}
              </div>
              <h2 className="mt-2 text-xl font-bold tracking-tight">
                Google Meet &amp; Calendar Integration
              </h2>
              <p className="mt-1 max-w-2xl text-sm text-slate-300">
                Connect your Google account via OAuth 2.0 to view Calendar events
                with Google Meet links and import available post-meeting
                transcripts into BriefReady.
              </p>
            </div>
          </div>

          <div className="flex shrink-0 flex-wrap gap-2.5">
            {statusInfo?.connected ? (
              <>
                <button
                  type="button"
                  onClick={loadMeetingsAndProjects}
                  disabled={loadingMeetings}
                  className="inline-flex items-center gap-2 rounded-xl border border-white/20 bg-white/10 px-4 py-2.5 text-sm font-semibold text-white hover:bg-white/20"
                >
                  <RefreshCw
                    className={`h-4 w-4 ${loadingMeetings ? "animate-spin" : ""}`}
                  />
                  Refresh Meetings
                </button>
                <button
                  type="button"
                  onClick={handleDisconnect}
                  className="inline-flex items-center gap-2 rounded-xl border border-rose-300/30 bg-rose-500/20 px-4 py-2.5 text-sm font-semibold text-rose-100 hover:bg-rose-500/30"
                >
                  <LogOut className="h-4 w-4" />
                  Disconnect Google Account
                </button>
              </>
            ) : (
              <button
                type="button"
                onClick={handleConnect}
                disabled={loadingStatus || connecting || !statusInfo?.configured}
                className="inline-flex items-center gap-2 rounded-xl bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-brand-500 disabled:cursor-not-allowed disabled:opacity-50"
              >
                {connecting ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <ExternalLink className="h-4 w-4" />
                )}
                {connecting ? "Connecting..." : "Connect Google Workspace"}
              </button>
            )}
          </div>
        </div>

        <div className="space-y-6 p-6">
          {!loadingStatus && statusInfo && !statusInfo.configured && (
            <div className="rounded-2xl border border-amber-200 bg-amber-50 p-5 text-sm text-amber-900">
              <p className="font-bold">
                Google OAuth credentials are not configured yet
              </p>
              <p className="mt-1 text-xs leading-relaxed">
                Add the following variables to <code>backend/.env</code> and
                restart the FastAPI server to enable live Google Workspace OAuth:
              </p>
              <div className="mt-3 flex flex-wrap gap-2">
                {statusInfo.missing_env_vars.map((envVar) => (
                  <code
                    key={envVar}
                    className="rounded-lg border border-amber-300 bg-white px-2.5 py-1 text-xs font-semibold text-amber-900"
                  >
                    {envVar}
                  </code>
                ))}
              </div>
              <p className="mt-2 text-xs text-amber-800">
                Authorized redirect URI:{" "}
                <code className="font-semibold">{statusInfo.redirect_uri}</code>
              </p>
            </div>
          )}

          {statusInfo?.connected && (
            <>
              {/* Google Calendar Events with Meet Links */}
              <section className="space-y-3">
                <div className="flex items-center justify-between">
                  <h3 className="text-sm font-bold uppercase tracking-wider text-navy-500">
                    Google Calendar Events with Meet Links ({calendarEvents.length})
                  </h3>
                </div>

                {loadingMeetings ? (
                  <div className="h-24 animate-pulse rounded-xl bg-slate-100" />
                ) : calendarEvents.length === 0 ? (
                  <EmptyState
                    icon={Calendar}
                    title="No Calendar events with Google Meet links found"
                    description="No upcoming or recent (last 60 days) Google Calendar events with a Meet link were returned for this account."
                  />
                ) : (
                  <div className="grid gap-3 sm:grid-cols-2">
                    {calendarEvents.map((ev) => (
                      <div
                        key={ev.event_id}
                        className="rounded-2xl border border-slate-200 bg-white p-4 shadow-card"
                      >
                        <div className="flex items-start justify-between gap-2">
                          <h4 className="font-bold text-navy-900">{ev.summary}</h4>
                          {ev.meeting_code && (
                            <span className="rounded-md bg-slate-100 px-2 py-0.5 font-mono text-[11px] font-semibold text-navy-700">
                              {ev.meeting_code}
                            </span>
                          )}
                        </div>
                        <p className="mt-1 text-xs text-slate-500">
                          {formatDateTime(ev.start_time)}
                        </p>
                        {ev.attendees?.length > 0 && (
                          <p className="mt-1.5 flex items-center gap-1 text-xs text-slate-500">
                            <Users className="h-3.5 w-3.5 shrink-0" />
                            <span className="truncate">
                              {ev.attendees.join(", ")}
                            </span>
                          </p>
                        )}
                        <a
                          href={ev.meet_link}
                          target="_blank"
                          rel="noreferrer"
                          className="mt-2.5 inline-flex items-center gap-1 text-xs font-semibold text-brand-700 hover:underline"
                        >
                          <ExternalLink className="h-3 w-3" />
                          {ev.meet_link}
                        </a>
                      </div>
                    ))}
                  </div>
                )}
              </section>

              <hr className="border-slate-100" />

              {/* Completed Meet Records & Transcripts */}
              <div className="grid gap-6 lg:grid-cols-3">
                <div className="space-y-3 lg:col-span-2">
                  <h3 className="text-sm font-bold uppercase tracking-wider text-navy-500">
                    Completed Meetings &amp; Transcripts ({meetings.length})
                  </h3>

                  {loadingMeetings ? (
                    <div className="space-y-3">
                      {[1, 2].map((i) => (
                        <div
                          key={i}
                          className="h-20 animate-pulse rounded-xl bg-slate-100"
                        />
                      ))}
                    </div>
                  ) : meetings.length === 0 ? (
                    <EmptyState
                      icon={Video}
                      title="No Meet REST API transcripts available"
                      description="No completed Google Meet conference records with accessible transcripts were returned. Transcripts require Google Workspace Meet recording/transcription permissions."
                    />
                  ) : (
                    <div className="space-y-3">
                      {meetings.map((meeting) => {
                        const isSelected =
                          selectedMeeting?.conference_record_name ===
                          meeting.conference_record_name;
                        return (
                          <button
                            key={meeting.conference_record_name}
                            type="button"
                            onClick={() =>
                              meeting.transcript_available &&
                              setSelectedMeeting(meeting)
                            }
                            disabled={!meeting.transcript_available}
                            className={`w-full rounded-2xl border p-4 text-left transition-all ${
                              isSelected
                                ? "border-brand-600 bg-brand-50/50 ring-2 ring-brand-500/20"
                                : meeting.transcript_available
                                ? "border-slate-200 bg-white hover:border-brand-300"
                                : "cursor-not-allowed border-slate-200 bg-slate-50 opacity-70"
                            }`}
                          >
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <p className="font-semibold text-navy-900">
                                {meeting.meeting_code
                                  ? `Meeting ${meeting.meeting_code}`
                                  : meeting.conference_record_name}
                              </p>
                              <span
                                className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                                  meeting.transcript_available
                                    ? "bg-emerald-50 text-emerald-700"
                                    : "bg-slate-200 text-slate-600"
                                }`}
                              >
                                {meeting.transcript_available
                                  ? "Transcript Ready"
                                  : meeting.transcript_state || "No Transcript"}
                              </span>
                            </div>
                            <p className="mt-1 text-xs text-slate-500">
                              Ended: {formatDateTime(meeting.end_time)}
                            </p>
                          </button>
                        );
                      })}
                    </div>
                  )}
                </div>

                {/* Import panel */}
                <div className="rounded-2xl border border-slate-200 bg-slate-50/70 p-5">
                  <h3 className="text-sm font-bold text-navy-900">
                    Import Selected Transcript
                  </h3>
                  {!selectedMeeting ? (
                    <p className="mt-2 text-xs leading-relaxed text-slate-500">
                      Select a completed meeting with an available transcript on
                      the left to import it into a BriefReady project and run AI
                      requirement extraction.
                    </p>
                  ) : (
                    <div className="mt-4 space-y-4">
                      <div>
                        <label htmlFor="meet-project" className="form-label">
                          Target Project
                        </label>
                        <select
                          id="meet-project"
                          value={targetProjectId}
                          onChange={(e) => setTargetProjectId(e.target.value)}
                          className="form-input"
                        >
                          {projects.map((proj) => (
                            <option key={proj.id} value={String(proj.id)}>
                              {proj.name}
                            </option>
                          ))}
                        </select>
                      </div>

                      <div>
                        <label htmlFor="meet-title" className="form-label">
                          Source Title (optional)
                        </label>
                        <input
                          id="meet-title"
                          type="text"
                          value={customTitle}
                          onChange={(e) => setCustomTitle(e.target.value)}
                          placeholder="e.g., Client Discovery Call"
                          className="form-input"
                        />
                      </div>

                      <button
                        type="button"
                        onClick={handleImport}
                        disabled={importing || !targetProjectId}
                        className="btn-primary w-full"
                      >
                        <Download className="h-4 w-4" />
                        {importing
                          ? "Importing & Analyzing..."
                          : "Import & Extract"}
                      </button>
                    </div>
                  )}
                </div>
              </div>
            </>
          )}

          {/* Fallback to Manual Conversation Input */}
          <div className="flex flex-col items-start justify-between gap-4 rounded-2xl border border-brand-200/70 bg-brand-50/60 p-5 sm:flex-row sm:items-center">
            <div>
              <p className="text-sm font-bold text-navy-900">
                Manual Conversation Input Fallback
              </p>
              <p className="mt-0.5 text-xs text-slate-600">
                If a meeting has no Google Meet transcript or OAuth is not yet
                configured, paste the conversation manually — it runs through
                the exact same AI extraction engine.
              </p>
            </div>
            <Link to="/conversations/new" className="btn-primary shrink-0">
              <MessageSquareText className="h-4 w-4" />
              Paste Conversation
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
