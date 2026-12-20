import { useEffect, useState } from "react";
import { CalendarClock, ExternalLink, Loader2, X } from "lucide-react";
import { api } from "../../api/client";
import AlertBanner from "../ui/AlertBanner";

function defaultLocalDateTime(offsetMinutes = 60) {
  const dt = new Date(Date.now() + offsetMinutes * 60 * 1000);
  dt.setMinutes(Math.ceil(dt.getMinutes() / 15) * 15, 0, 0);
  const pad = (n) => String(n).padStart(2, "0");
  return `${dt.getFullYear()}-${pad(dt.getMonth() + 1)}-${pad(dt.getDate())}T${pad(
    dt.getHours()
  )}:${pad(dt.getMinutes())}`;
}

export default function ScheduleMeetingModal({
  open,
  onClose,
  onScheduled,
  defaultClientId = "",
  defaultProjectId = "",
  googleStatus = null,
}) {
  const [clients, setClients] = useState([]);
  const [projects, setProjects] = useState([]);
  const [clientId, setClientId] = useState(defaultClientId ? String(defaultClientId) : "");
  const [projectId, setProjectId] = useState(defaultProjectId ? String(defaultProjectId) : "");
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [startLocal, setStartLocal] = useState(() => defaultLocalDateTime(60));
  const [durationMinutes, setDurationMinutes] = useState("45");
  const [attendeesRaw, setAttendeesRaw] = useState("");
  const [generateMeet, setGenerateMeet] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [reconnecting, setReconnecting] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open) return;
    setError("");
    setClientId(defaultClientId ? String(defaultClientId) : "");
    setProjectId(defaultProjectId ? String(defaultProjectId) : "");
    setStartLocal(defaultLocalDateTime(60));
    Promise.all([api.listClients(), api.listProjects()])
      .then(([cList, pList]) => {
        setClients(cList || []);
        setProjects(pList || []);
        if (!defaultClientId && cList?.length === 1) {
          setClientId(String(cList[0].id));
        }
        if (!defaultProjectId && pList?.length > 0) {
          const matching = defaultClientId
            ? pList.find((p) => String(p.client_id) === String(defaultClientId))
            : pList[0];
          if (matching) setProjectId(String(matching.id));
        }
      })
      .catch(() => {
        setError("Could not load clients and projects.");
      });
  }, [open, defaultClientId, defaultProjectId]);

  if (!open) return null;

  const canGenerateMeet = Boolean(googleStatus?.calendar_write_enabled);

  async function handleReconnect() {
    setReconnecting(true);
    try {
      const { auth_url } = await api.getGoogleMeetAuthUrl();
      if (auth_url) window.location.href = auth_url;
    } catch (err) {
      setReconnecting(false);
      setError(err.message || "Could not start Google reconnect flow.");
    }
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    if (!title.trim()) {
      setError("Meeting title is required.");
      return;
    }
    if (!clientId) {
      setError("Please select a client for this meeting.");
      return;
    }
    if (!projectId) {
      setError("Please select a project for this meeting.");
      return;
    }

    const startDt = new Date(startLocal);
    if (Number.isNaN(startDt.getTime())) {
      setError("Please enter a valid date and time.");
      return;
    }
    const endDt = new Date(startDt.getTime() + Number(durationMinutes) * 60 * 1000);
    const attendees = attendeesRaw
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);

    setSubmitting(true);
    try {
      const created = await api.scheduleMeeting({
        title: title.trim(),
        client_id: Number(clientId),
        project_id: Number(projectId),
        description: description.trim() || null,
        start_time: startDt.toISOString(),
        end_time: endDt.toISOString(),
        timezone: Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC",
        attendees,
        generate_meet_link: generateMeet && canGenerateMeet,
      });
      setTitle("");
      setDescription("");
      setAttendeesRaw("");
      if (onScheduled) onScheduled(created);
      onClose();
    } catch (err) {
      setError(err.message || "Could not schedule meeting.");
    } finally {
      setSubmitting(false);
    }
  }

  const filteredProjects = clientId
    ? projects.filter((p) => !p.client_id || String(p.client_id) === String(clientId))
    : projects;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center overflow-y-auto bg-navy-950/50 p-4 backdrop-blur-[2px]">
      <div className="max-h-[90vh] w-full max-w-xl overflow-y-auto rounded-2xl border border-slate-200 bg-white shadow-xl">
        <div className="flex items-center justify-between border-b border-slate-100 px-6 py-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-brand-600 text-white">
              <CalendarClock className="h-4 w-4" />
            </div>
            <div>
              <h3 className="text-base font-bold text-navy-900">Schedule Meeting</h3>
              <p className="text-xs text-slate-500">
                Creates a Google Calendar event with a live Google Meet link
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-navy-900"
            aria-label="Close modal"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4 p-6">
          {error && (
            <AlertBanner variant="error" message={error} onDismiss={() => setError("")} />
          )}

          {googleStatus?.needs_reconnect && (
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-amber-200 bg-amber-50 p-3.5 text-xs text-amber-950">
              <span>
                <strong>Reconnect required:</strong> Your Google connection is read-only. Reconnect once to allow creating Google Meet links.
              </span>
              <button
                type="button"
                onClick={handleReconnect}
                disabled={reconnecting}
                className="inline-flex shrink-0 items-center gap-1.5 rounded-lg bg-amber-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-amber-700"
              >
                <ExternalLink className="h-3.5 w-3.5" />
                {reconnecting ? "Redirecting..." : "Reconnect Google"}
              </button>
            </div>
          )}

          <div className="grid gap-3 sm:grid-cols-2">
            <div className="sm:col-span-2">
              <label htmlFor="sm-title" className="form-label">
                Meeting Title *
              </label>
              <input
                id="sm-title"
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="e.g., Homepage Design Review"
                className="form-input"
                required
              />
            </div>

            <div>
              <label htmlFor="sm-client" className="form-label">
                Client *
              </label>
              <select
                id="sm-client"
                value={clientId}
                onChange={(e) => {
                  const val = e.target.value;
                  setClientId(val);
                  const first = projects.find((p) => String(p.client_id) === val);
                  if (first) setProjectId(String(first.id));
                }}
                className="form-input"
                required
              >
                <option value="">Select client...</option>
                {clients.map((c) => (
                  <option key={c.id} value={String(c.id)}>
                    {c.name}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="sm-project" className="form-label">
                Project *
              </label>
              <select
                id="sm-project"
                value={projectId}
                onChange={(e) => setProjectId(e.target.value)}
                className="form-input"
                required
              >
                <option value="">Select project...</option>
                {filteredProjects.map((p) => (
                  <option key={p.id} value={String(p.id)}>
                    {p.name}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="sm-start" className="form-label">
                Date &amp; Start Time *
              </label>
              <input
                id="sm-start"
                type="datetime-local"
                value={startLocal}
                onChange={(e) => setStartLocal(e.target.value)}
                className="form-input"
                required
              />
            </div>

            <div>
              <label htmlFor="sm-duration" className="form-label">
                Duration
              </label>
              <select
                id="sm-duration"
                value={durationMinutes}
                onChange={(e) => setDurationMinutes(e.target.value)}
                className="form-input"
              >
                <option value="15">15 minutes</option>
                <option value="30">30 minutes</option>
                <option value="45">45 minutes</option>
                <option value="60">60 minutes</option>
                <option value="90">90 minutes</option>
              </select>
            </div>

            <div className="sm:col-span-2">
              <label htmlFor="sm-attendees" className="form-label">
                Participant Emails{" "}
                <span className="font-normal text-slate-400">(comma-separated, optional)</span>
              </label>
              <input
                id="sm-attendees"
                type="text"
                value={attendeesRaw}
                onChange={(e) => setAttendeesRaw(e.target.value)}
                placeholder="client@company.com, teammate@studio.com"
                className="form-input"
              />
            </div>

            <div className="sm:col-span-2">
              <label htmlFor="sm-desc" className="form-label">
                Agenda / Notes (optional)
              </label>
              <textarea
                id="sm-desc"
                rows={2}
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="Topics to cover during the call..."
                className="form-input resize-y"
              />
            </div>
          </div>

          <label className="inline-flex cursor-pointer items-center gap-2 text-xs font-semibold text-navy-800">
            <input
              type="checkbox"
              checked={generateMeet && canGenerateMeet}
              disabled={!canGenerateMeet}
              onChange={(e) => setGenerateMeet(e.target.checked)}
              className="rounded border-slate-300 text-brand-600 focus:ring-brand-500 disabled:opacity-50"
            />
            Generate Google Meet link automatically via connected Google Calendar
          </label>

          <div className="flex justify-end gap-2 border-t border-slate-100 pt-4">
            <button type="button" onClick={onClose} className="btn-secondary">
              Cancel
            </button>
            <button type="submit" disabled={submitting} className="btn-primary">
              {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <CalendarClock className="h-4 w-4" />}
              {submitting ? "Scheduling..." : "Schedule Meeting"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
