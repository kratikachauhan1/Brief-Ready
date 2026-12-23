import { useCallback, useEffect, useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import {
  AlertTriangle,
  Calendar,
  CheckCircle2,
  Download,
  ExternalLink,
  Info,
  Loader2,
  LogOut,
  RefreshCw,
  Upload,
  Users,
  Video,
} from "lucide-react";
import { api } from "../api/client";
import TranscriptImportPanel from "../components/meetings/TranscriptImportPanel";
import AlertBanner from "../components/ui/AlertBanner";
import EmptyState from "../components/ui/EmptyState";
import { formatDateTime } from "../utils/format";

export default function GoogleMeetPage() {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const handledParamsRef = useRef(false);

  const [statusInfo, setStatusInfo] = useState(null);
  const [meetings, setMeetings] = useState([]);
  const [calendarEvents, setCalendarEvents] = useState([]);
  const [projects, setProjects] = useState([]);
  const [clients, setClients] = useState([]);
  const [selectedMeeting, setSelectedMeeting] = useState(null);
  const [targetProjectId, setTargetProjectId] = useState("");
  const [customTitle, setCustomTitle] = useState("");
  const [prefillMeeting, setPrefillMeeting] = useState(null);

  const [loadingStatus, setLoadingStatus] = useState(true);
  const [connecting, setConnecting] = useState(false);
  const [authFailed, setAuthFailed] = useState(false);
  const [loadingCalendar, setLoadingCalendar] = useState(false);
  const [checkingNativeMeet, setCheckingNativeMeet] = useState(false);
  const [nativeMeetChecked, setNativeMeetChecked] = useState(false);
  const [importing, setImporting] = useState(false);
  const [error, setError] = useState("");
  const [meetNotice, setMeetNotice] = useState("");
  const [notice, setNotice] = useState("");

  const loadCalendarAndWorkspace = useCallback(async () => {
    setLoadingCalendar(true);
    try {
      const [calResult, projResult, clientResult] = await Promise.allSettled([
        api.listGoogleCalendarEvents(),
        api.listProjects(),
        api.listClients(),
      ]);

      if (calResult.status === "fulfilled") {
        setCalendarEvents(calResult.value.events || []);
      } else {
        setCalendarEvents([]);
        setError(calResult.reason?.message || "Unable to fetch Calendar events.");
      }

      if (projResult.status === "fulfilled") {
        const list = projResult.value || [];
        setProjects(list);
        if (list.length > 0) {
          setTargetProjectId((prev) => prev || String(list[0].id));
        }
      }
      if (clientResult.status === "fulfilled") {
        setClients(clientResult.value || []);
      }
    } finally {
      setLoadingCalendar(false);
    }
  }, []);

  const loadStatus = useCallback(async () => {
    setLoadingStatus(true);
    try {
      const [st, projList, clientList] = await Promise.all([
        api.getGoogleMeetStatus(),
        api.listProjects().catch(() => []),
        api.listClients().catch(() => []),
      ]);
      setStatusInfo(st);
      setProjects(projList || []);
      setClients(clientList || []);
      if (projList?.length > 0) {
        setTargetProjectId((prev) => prev || String(projList[0].id));
      }
      if (st.connected) {
        setAuthFailed(false);
        await loadCalendarAndWorkspace();
      }
    } catch (err) {
      setError(err.message || "Could not check Google Meet integration status.");
    } finally {
      setLoadingStatus(false);
    }
  }, [loadCalendarAndWorkspace]);

  // Explicit on-demand native Meet transcript check (never retried automatically for free Gmail accounts).
  async function handleCheckNativeTranscripts() {
    setCheckingNativeMeet(true);
    setError("");
    setMeetNotice("");
    try {
      const res = await api.listGoogleMeetings();
      const list = res.meetings || [];
      setMeetings(list);
      setNativeMeetChecked(true);
      if (list.length === 0) {
        setMeetNotice(
          "No accessible native Google Meet transcripts were returned for this account. Free personal Gmail accounts do not include native Meet recording/transcription — use Manual Transcript Import below."
        );
      }
    } catch (err) {
      setMeetings([]);
      setNativeMeetChecked(true);
      setMeetNotice(
        `Native Meet transcript API returned no accessible transcripts (${err.message || "Permission or Workspace plan required"}). Native Meet transcription depends on the meeting host's eligible Google Workspace subscription — use Manual Transcript Import below.`
      );
    } finally {
      setCheckingNativeMeet(false);
    }
  }

  useEffect(() => {
    if (!handledParamsRef.current) {
      handledParamsRef.current = true;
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
    }
  }, [loadStatus, searchParams, setSearchParams]);

  async function handleConnect() {
    setError("");
    setAuthFailed(false);
    setConnecting(true);
    try {
      const { auth_url } = await api.getGoogleMeetAuthUrl();
      if (!auth_url) {
        throw new Error("Server returned an empty Google authorization URL.");
      }
      window.location.href = auth_url;
    } catch (err) {
      setConnecting(false);
      setAuthFailed(true);
      setError(err.message || "Could not start Google OAuth flow.");
    }
  }

  async function handleDisconnect() {
    setError("");
    setMeetNotice("");
    setNotice("");
    try {
      await api.disconnectGoogleMeet();
      setMeetings([]);
      setCalendarEvents([]);
      setSelectedMeeting(null);
      setNativeMeetChecked(false);
      setAuthFailed(false);
      setNotice("Disconnected Google Account.");
      await loadStatus();
    } catch (err) {
      setError(err.message || "Failed to disconnect.");
    }
  }

  async function handleImportNative() {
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

  function handlePrefillFromEvent(ev) {
    setPrefillMeeting({
      summary: ev.summary || "Google Meet Call",
      date: ev.start_time ? ev.start_time.slice(0, 10) : "",
      ref: ev.event_id || ev.meeting_code || "",
      participants: (ev.attendees || []).join(", "),
    });
    const el = document.getElementById("manual-transcript-import");
    if (el) el.scrollIntoView({ behavior: "smooth" });
  }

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
    <div className="mx-auto max-w-6xl space-y-6">
      {notice && (
        <AlertBanner variant="success" message={notice} onDismiss={() => setNotice("")} />
      )}
      {error && (
        <AlertBanner
          variant="error"
          title="Meetings & Google Meet"
          message={error}
          onDismiss={() => setError("")}
        />
      )}

      {statusInfo?.needs_reconnect && (
        <div className="flex flex-col items-start justify-between gap-3 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-950 sm:flex-row sm:items-center">
          <div>
            <p className="font-bold">Reconnect Google to enable Calendar Meet scheduling</p>
            <p className="mt-0.5 text-xs text-amber-900">
              BriefReady now supports creating real Google Meet links via Google Calendar. Your current connection only has read-only Calendar scope — reconnect once to grant <code>calendar.events</code> permission.
            </p>
          </div>
          <button
            type="button"
            onClick={handleConnect}
            disabled={connecting}
            className="inline-flex shrink-0 items-center gap-1.5 rounded-xl bg-amber-600 px-4 py-2 text-xs font-semibold text-white hover:bg-amber-700"
          >
            <ExternalLink className="h-3.5 w-3.5" />
            {connecting ? "Redirecting..." : "Reconnect Google"}
          </button>
        </div>
      )}

      {/* Honest Gmail vs Workspace notice */}
      <div className="flex items-start gap-3 rounded-2xl border border-sky-200 bg-sky-50/80 p-4 text-xs leading-relaxed text-sky-950">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-sky-700" />
        <div>
          <p className="font-bold">Personal Gmail &amp; Google Meet Transcription Availability</p>
          <p className="mt-0.5 text-sky-900">
            Native Google Meet transcription depends on the meeting host&apos;s eligible Google Workspace subscription. Free personal Gmail accounts do not include native Meet recording or transcription. Calendar sync remains active below, and you can import any <code>.txt</code>, <code>.docx</code>, or <code>.vtt</code> transcript manually without upgrading.
          </p>
        </div>
      </div>

      {/* Google Connection Card */}
      <div className="surface-card overflow-hidden">
        <div className="flex flex-col gap-5 border-b border-slate-100 bg-gradient-to-r from-navy-900 to-navy-800 p-6 text-white sm:flex-row sm:items-center sm:justify-between">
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
                Meetings &amp; Google Meet Integration
              </h2>
              <p className="mt-1 max-w-2xl text-sm text-slate-300">
                Sync Calendar Meet links, check native Meet transcripts when eligible, or import transcript files manually for Gemini extraction.
              </p>
            </div>
          </div>

          <div className="flex shrink-0 flex-wrap gap-2.5">
            {statusInfo?.connected ? (
              <>
                <button
                  type="button"
                  onClick={loadCalendarAndWorkspace}
                  disabled={loadingCalendar}
                  className="inline-flex items-center gap-2 rounded-xl border border-white/20 bg-white/10 px-4 py-2.5 text-sm font-semibold text-white hover:bg-white/20"
                >
                  <RefreshCw className={`h-4 w-4 ${loadingCalendar ? "animate-spin" : ""}`} />
                  Refresh Calendar
                </button>
                <button
                  type="button"
                  onClick={handleDisconnect}
                  className="inline-flex items-center gap-2 rounded-xl border border-rose-300/30 bg-rose-500/20 px-4 py-2.5 text-sm font-semibold text-rose-100 hover:bg-rose-500/30"
                >
                  <LogOut className="h-4 w-4" />
                  Disconnect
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
              <p className="font-bold">Google OAuth credentials are not configured yet</p>
              <p className="mt-1 text-xs">
                Add <code>GOOGLE_CLIENT_ID</code> and <code>GOOGLE_CLIENT_SECRET</code> to{" "}
                <code>backend/.env</code> (local) or Render Environment Variables (cloud). Manual
                transcript import below works immediately without Google OAuth.
              </p>
            </div>
          )}

          {statusInfo?.connected && (
            <>
              {/* Google Calendar Events */}
              <section className="space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h3 className="text-sm font-bold uppercase tracking-wider text-navy-500">
                    Google Calendar Events with Meet Links ({calendarEvents.length})
                  </h3>
                  <button
                    type="button"
                    onClick={handleCheckNativeTranscripts}
                    disabled={checkingNativeMeet}
                    className="btn-secondary px-3 py-1.5 text-xs"
                  >
                    <RefreshCw className={`h-3.5 w-3.5 ${checkingNativeMeet ? "animate-spin" : ""}`} />
                    {checkingNativeMeet ? "Checking API..." : "Check Native Meet Transcripts"}
                  </button>
                </div>

                {loadingCalendar ? (
                  <div className="h-24 animate-pulse rounded-xl bg-slate-100" />
                ) : calendarEvents.length === 0 ? (
                  <EmptyState
                    icon={Calendar}
                    title="No Calendar events with Google Meet links found"
                    description="No upcoming or recent (last 60 days) Google Calendar events with a Meet link were returned."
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
                            <span className="truncate">{ev.attendees.join(", ")}</span>
                          </p>
                        )}
                        <div className="mt-3 flex flex-wrap items-center gap-3">
                          <a
                            href={ev.meet_link}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-1 text-xs font-semibold text-brand-700 hover:underline"
                          >
                            <ExternalLink className="h-3 w-3" />
                            Open Meet
                          </a>
                          <button
                            type="button"
                            onClick={() => handlePrefillFromEvent(ev)}
                            className="inline-flex items-center gap-1 rounded-lg border border-brand-200 bg-brand-50 px-2.5 py-1 text-xs font-semibold text-brand-700 hover:bg-brand-100"
                          >
                            <Upload className="h-3 w-3" />
                            Import Transcript
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </section>

              {meetNotice && (
                <AlertBanner
                  variant="info"
                  title="Native Meet Transcript Status"
                  message={meetNotice}
                  onDismiss={() => setMeetNotice("")}
                />
              )}

              {/* Native Meet Transcript API Results (only shown after user check or if available) */}
              {nativeMeetChecked && meetings.length > 0 && (
                <section className="grid gap-6 border-t border-slate-100 pt-5 lg:grid-cols-3">
                  <div className="space-y-3 lg:col-span-2">
                    <h3 className="text-sm font-bold uppercase tracking-wider text-navy-500">
                      Native Google Meet Transcripts ({meetings.length})
                    </h3>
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
                              meeting.transcript_available && setSelectedMeeting(meeting)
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
                  </div>

                  <div className="rounded-2xl border border-slate-200 bg-slate-50/70 p-5">
                    <h3 className="text-sm font-bold text-navy-900">
                      Import Native Transcript
                    </h3>
                    {!selectedMeeting ? (
                      <p className="mt-2 text-xs text-slate-500">
                        Select a meeting with an available transcript on the left.
                      </p>
                    ) : (
                      <div className="mt-4 space-y-3">
                        <select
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
                        <input
                          type="text"
                          value={customTitle}
                          onChange={(e) => setCustomTitle(e.target.value)}
                          placeholder="Source title (optional)"
                          className="form-input"
                        />
                        <button
                          type="button"
                          onClick={handleImportNative}
                          disabled={importing || !targetProjectId}
                          className="btn-primary w-full"
                        >
                          <Download className="h-4 w-4" />
                          {importing ? "Importing..." : "Import & Extract"}
                        </button>
                      </div>
                    )}
                  </div>
                </section>
              )}
            </>
          )}

          <hr className="border-slate-100" />

          {/* Manual Transcript Import & Approval Queue */}
          <TranscriptImportPanel
            projects={projects}
            clients={clients}
            prefillMeeting={prefillMeeting}
            onClearPrefill={() => setPrefillMeeting(null)}
          />
        </div>
      </div>
    </div>
  );
}
