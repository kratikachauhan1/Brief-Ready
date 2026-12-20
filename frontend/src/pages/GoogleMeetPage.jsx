import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import {
  AlertTriangle,
  ArrowRight,
  Calendar,
  CheckCircle2,
  Download,
  ExternalLink,
  LogOut,
  MessageSquareText,
  RefreshCw,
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
  const [projects, setProjects] = useState([]);
  const [selectedMeeting, setSelectedMeeting] = useState(null);
  const [targetProjectId, setTargetProjectId] = useState("");
  const [customTitle, setCustomTitle] = useState("");

  const [loadingStatus, setLoadingStatus] = useState(true);
  const [loadingMeetings, setLoadingMeetings] = useState(false);
  const [importing, setImporting] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const loadMeetingsAndProjects = useCallback(async () => {
    setLoadingMeetings(true);
    setError("");
    try {
      const [meetData, projList] = await Promise.all([
        api.listGoogleMeetings(),
        api.listProjects(),
      ]);
      setMeetings(meetData.meetings || []);
      setProjects(projList || []);
      if (projList.length > 0) {
        setTargetProjectId((prev) => prev || String(projList[0].id));
      }
    } catch (err) {
      setError(
        err.message ||
          "Unable to fetch completed Google Meet records. You can use Manual Conversation Input as a fallback."
      );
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
      setError(`Google OAuth failed: ${oauthError}`);
      setSearchParams({}, { replace: true });
    } else if (connected === "1") {
      setNotice("Google Workspace account connected successfully.");
      setSearchParams({}, { replace: true });
    }
    loadStatus();
  }, [loadStatus, searchParams, setSearchParams]);

  async function handleConnect() {
    setError("");
    try {
      const { auth_url } = await api.getGoogleMeetAuthUrl();
      window.location.href = auth_url;
    } catch (err) {
      setError(err.message || "Could not start Google OAuth flow.");
    }
  }

  async function handleDisconnect() {
    setError("");
    setNotice("");
    try {
      await api.disconnectGoogleMeet();
      setMeetings([]);
      setSelectedMeeting(null);
      setNotice("Disconnected Google Workspace account.");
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

      {/* Connection card */}
      <div className="surface-card overflow-hidden">
        <div className="flex flex-col gap-5 border-b border-slate-100 bg-gradient-to-r from-navy-900 to-navy-800 p-6 text-white sm:flex-row sm:items-center sm:justify-between sm:p-7">
          <div className="flex items-start gap-4">
            <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-white/10 text-brand-200 ring-1 ring-white/15">
              <Video className="h-6 w-6" />
            </div>
            <div>
              <span
                className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                  statusInfo?.connected
                    ? "bg-emerald-400/20 text-emerald-200 ring-1 ring-emerald-300/30"
                    : "bg-amber-400/20 text-amber-200 ring-1 ring-amber-300/30"
                }`}
              >
                {statusInfo?.connected ? (
                  <>
                    <CheckCircle2 className="h-3.5 w-3.5" />
                    Connected ({statusInfo.account_email || "Workspace Account"})
                  </>
                ) : (
                  <>
                    <AlertTriangle className="h-3.5 w-3.5" />
                    Not Connected
                  </>
                )}
              </span>
              <h2 className="mt-2 text-xl font-bold tracking-tight">
                Google Meet Post-Meeting Transcripts
              </h2>
              <p className="mt-1 max-w-2xl text-sm text-slate-300">
                Connect your Google Workspace account via OAuth 2.0 to retrieve
                completed meeting transcripts, preserve speaker &amp; timestamp
                metadata, and run BriefReady AI requirement extraction.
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
                  Disconnect
                </button>
              </>
            ) : (
              <button
                type="button"
                onClick={handleConnect}
                disabled={loadingStatus || !statusInfo?.configured}
                className="inline-flex items-center gap-2 rounded-xl bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-brand-500 disabled:cursor-not-allowed disabled:opacity-50"
              >
                <ExternalLink className="h-4 w-4" />
                Connect Google Workspace
              </button>
            )}
          </div>
        </div>

        <div className="p-6 space-y-6">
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
            <div className="grid gap-6 lg:grid-cols-3">
              {/* Meetings list */}
              <div className="space-y-3 lg:col-span-2">
                <h3 className="text-sm font-bold uppercase tracking-wider text-navy-500">
                  Completed Meetings ({meetings.length})
                </h3>

                {loadingMeetings ? (
                  <div className="space-y-3">
                    {[1, 2, 3].map((i) => (
                      <div
                        key={i}
                        className="h-20 animate-pulse rounded-xl bg-slate-100"
                      />
                    ))}
                  </div>
                ) : meetings.length === 0 ? (
                  <EmptyState
                    icon={Calendar}
                    title="No completed meetings returned"
                    description="No completed Google Meet conference records were found for this Workspace account."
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
