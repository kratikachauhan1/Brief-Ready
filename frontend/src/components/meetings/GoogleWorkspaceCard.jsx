import { useCallback, useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import {
  ChevronDown,
  ChevronUp,
  ExternalLink,
  Loader2,
} from "lucide-react";
import { api } from "../../api/client";
import AlertBanner from "../ui/AlertBanner";
import { formatDateTime } from "../../utils/format";

export default function GoogleWorkspaceCard({ onStatusChange }) {
  const [searchParams, setSearchParams] = useSearchParams();
  const handledParamsRef = useRef(false);

  const [statusInfo, setStatusInfo] = useState(null);
  const [calendarEvents, setCalendarEvents] = useState([]);
  const [loadingStatus, setLoadingStatus] = useState(true);
  const [connecting, setConnecting] = useState(false);
  const [authFailed, setAuthFailed] = useState(false);
  const [loadingCalendar, setLoadingCalendar] = useState(false);
  const [showCalendar, setShowCalendar] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const loadCalendarEvents = useCallback(async () => {
    setLoadingCalendar(true);
    try {
      const res = await api.listGoogleCalendarEvents();
      setCalendarEvents(res?.events || []);
    } catch (err) {
      setCalendarEvents([]);
      setError(err.message || "Unable to fetch Google Calendar events.");
    } finally {
      setLoadingCalendar(false);
    }
  }, []);

  const loadStatus = useCallback(async () => {
    setLoadingStatus(true);
    try {
      const st = await api.getGoogleMeetStatus();
      setStatusInfo(st);
      if (typeof onStatusChange === "function") {
        onStatusChange(st);
      }
      if (st?.connected) {
        setAuthFailed(false);
      }
    } catch (err) {
      setError(err.message || "Could not check Google Workspace connection status.");
    } finally {
      setLoadingStatus(false);
    }
  }, [onStatusChange]);

  useEffect(() => {
    if (!handledParamsRef.current) {
      handledParamsRef.current = true;
      const oauthError = searchParams.get("oauth_error");
      const connected = searchParams.get("connected");
      if (oauthError) {
        setAuthFailed(true);
        setError(`Authentication failed: ${oauthError}`);
        const next = new URLSearchParams(searchParams);
        next.delete("oauth_error");
        setSearchParams(next, { replace: true });
      } else if (connected === "1") {
        setAuthFailed(false);
        setNotice("Google Workspace account connected successfully.");
        const next = new URLSearchParams(searchParams);
        next.delete("connected");
        setSearchParams(next, { replace: true });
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
    setNotice("");
    try {
      await api.disconnectGoogleMeet();
      setCalendarEvents([]);
      setShowCalendar(false);
      setAuthFailed(false);
      setNotice("Disconnected Google Workspace account.");
      await loadStatus();
    } catch (err) {
      setError(err.message || "Failed to disconnect Google Workspace.");
    }
  }

  function handleToggleCalendar() {
    const next = !showCalendar;
    setShowCalendar(next);
    if (next && calendarEvents.length === 0) {
      loadCalendarEvents();
    }
  }

  let badgeLabel = "Checking…";
  let badgeClass = "border-zinc-200 bg-zinc-100 text-zinc-600";
  if (!loadingStatus) {
    if (connecting) {
      badgeLabel = "Connecting…";
      badgeClass = "border-brand-200 bg-brand-50 text-brand-700";
    } else if (!statusInfo?.configured) {
      badgeLabel = "Not configured";
      badgeClass = "border-amber-200 bg-amber-50 text-amber-800";
    } else if (authFailed) {
      badgeLabel = "Auth failed";
      badgeClass = "border-rose-200 bg-rose-50 text-rose-700";
    } else if (statusInfo?.connected) {
      badgeLabel = "Connected";
      badgeClass = "border-emerald-200 bg-emerald-50 text-emerald-700";
    } else {
      badgeLabel = "Not connected";
      badgeClass = "border-amber-200 bg-amber-50 text-amber-800";
    }
  }

  return (
    <section className="surface-card space-y-4 p-4 sm:p-5">
      {notice && (
        <AlertBanner variant="success" message={notice} onDismiss={() => setNotice("")} />
      )}
      {error && (
        <AlertBanner variant="error" message={error} onDismiss={() => setError("")} />
      )}

      <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
        <div className="min-w-0 space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="text-sm font-semibold text-navy-900">
              Google Workspace
            </h2>
            <span
              className={`inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-[11px] font-medium ${badgeClass}`}
            >
              {connecting && <Loader2 className="h-3 w-3 animate-spin" />}
              {badgeLabel}
            </span>
          </div>

          {statusInfo?.connected && statusInfo.account_email ? (
            <p className="truncate text-xs text-zinc-500">
              {statusInfo.account_name ? `${statusInfo.account_name} · ` : ""}
              {statusInfo.account_email}
              {statusInfo.calendar_write_enabled ? " · Calendar Meet scheduling enabled" : ""}
            </p>
          ) : !loadingStatus && statusInfo && !statusInfo.configured ? (
            <p className="text-xs leading-relaxed text-zinc-500">
              Configure <code>GOOGLE_CLIENT_ID</code> and <code>GOOGLE_CLIENT_SECRET</code> in your backend environment to enable Google OAuth.
            </p>
          ) : (
            <p className="text-xs leading-relaxed text-zinc-500">
              Connect your Google account to create real Google Meet links and sync Calendar meetings.
            </p>
          )}
        </div>

        <div className="flex shrink-0 flex-wrap items-center gap-2">
          {statusInfo?.connected ? (
            <>
              <button
                type="button"
                onClick={handleToggleCalendar}
                className="btn-secondary px-3 py-1.5 text-xs"
              >
                Calendar Events
                {showCalendar ? (
                  <ChevronUp className="h-3.5 w-3.5 text-zinc-400" />
                ) : (
                  <ChevronDown className="h-3.5 w-3.5 text-zinc-400" />
                )}
              </button>
              {statusInfo?.needs_reconnect && (
                <button
                  type="button"
                  onClick={handleConnect}
                  disabled={connecting}
                  className="btn-secondary px-3 py-1.5 text-xs"
                >
                  Reconnect
                </button>
              )}
              <button
                type="button"
                onClick={handleDisconnect}
                className="inline-flex items-center justify-center rounded-lg border border-rose-200 bg-surface-raised px-3 py-1.5 text-xs font-medium text-rose-600 transition-colors hover:bg-rose-50"
              >
                Disconnect
              </button>
            </>
          ) : (
            <button
              type="button"
              onClick={handleConnect}
              disabled={loadingStatus || connecting || !statusInfo?.configured}
              className="btn-primary px-3.5 py-2 text-xs"
            >
              {connecting ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <ExternalLink className="h-3.5 w-3.5" />
              )}
              {connecting ? "Connecting…" : "Connect Google Workspace"}
            </button>
          )}
        </div>
      </div>

      {statusInfo?.needs_reconnect && (
        <AlertBanner
          variant="info"
          title="Reconnect required for Calendar Meet scheduling"
          message="Your existing Google connection only has read-only Calendar access. Click Reconnect once to enable creating Meet links directly."
        />
      )}

      {/* Expandable Google Calendar Meet Events */}
      {statusInfo?.connected && showCalendar && (
        <div className="space-y-3 border-t border-zinc-200/70 pt-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-xs font-semibold uppercase tracking-wide text-zinc-500">
              Google Calendar Meet Events ({calendarEvents.length})
            </h3>
            <button
              type="button"
              onClick={loadCalendarEvents}
              disabled={loadingCalendar}
              className="btn-secondary px-2.5 py-1 text-xs"
            >
              {loadingCalendar ? "Refreshing…" : "Refresh"}
            </button>
          </div>

          {loadingCalendar ? (
            <div className="h-20 animate-pulse rounded-xl bg-zinc-100" />
          ) : calendarEvents.length === 0 ? (
            <p className="rounded-xl border border-dashed border-zinc-200 bg-surface-soft/50 px-4 py-5 text-center text-xs text-zinc-500">
              No upcoming or recent Calendar events with Google Meet links found.
            </p>
          ) : (
            <div className="grid gap-3 sm:grid-cols-2">
              {calendarEvents.map((ev) => (
                <div
                  key={ev.event_id}
                  className="rounded-xl border border-zinc-200 bg-surface-raised p-3.5"
                >
                  <div className="flex items-start justify-between gap-2">
                    <h4 className="min-w-0 truncate text-[13px] font-semibold text-navy-900">
                      {ev.summary}
                    </h4>
                    {ev.meeting_code && (
                      <span className="shrink-0 rounded bg-surface-soft px-1.5 py-0.5 font-mono text-[10px] font-medium text-zinc-600">
                        {ev.meeting_code}
                      </span>
                    )}
                  </div>
                  <p className="mt-1 text-[11px] text-zinc-500">
                    {formatDateTime(ev.start_time)}
                  </p>
                  {ev.attendees?.length > 0 && (
                    <p className="mt-1 truncate text-[11px] text-zinc-500">
                      {ev.attendees.join(", ")}
                    </p>
                  )}
                  {ev.meet_link && (
                    <a
                      href={ev.meet_link}
                      target="_blank"
                      rel="noreferrer"
                      className="mt-2.5 inline-flex items-center gap-1 text-xs font-medium text-brand-700 hover:underline"
                    >
                      <ExternalLink className="h-3 w-3" />
                      Open Meet
                    </a>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </section>
  );
}
