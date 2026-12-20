import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  Activity,
  ArrowLeft,
  Building2,
  CalendarClock,
  FolderKanban,
  FolderPlus,
  Globe,
  Link2,
  Mail,
  MessageSquareWarning,
  Phone,
  Save,
  Trash2,
} from "lucide-react";
import { api } from "../api/client";
import ScheduleMeetingModal from "../components/meetings/ScheduleMeetingModal";
import ActivityTimeline from "../components/pm/ActivityTimeline";
import LinksPanel from "../components/pm/LinksPanel";
import AlertBanner from "../components/ui/AlertBanner";
import EmptyState from "../components/ui/EmptyState";
import StatusBadge from "../components/ui/StatusBadge";
import {
  FEEDBACK_STATUS_META,
  PRIORITY_META,
} from "../constants/projectTypes";
import { formatDate } from "../utils/format";

export default function ClientDetailPage() {
  const { clientId } = useParams();
  const navigate = useNavigate();

  const [client, setClient] = useState(null);
  const [activeTab, setActiveTab] = useState("projects");
  const [loading, setLoading] = useState(true);
  const [editing, setEditing] = useState(false);
  const [scheduleOpen, setScheduleOpen] = useState(false);
  const [googleStatus, setGoogleStatus] = useState(null);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [form, setForm] = useState({});

  const loadClient = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await api.getClient(clientId);
      setClient(data);
      api.getGoogleMeetStatus().then(setGoogleStatus).catch(() => {});
      setForm({
        name: data.name || "",
        company_name: data.company_name || "",
        email: data.email || "",
        phone: data.phone || "",
        website: data.website || "",
        company_info: data.company_info || "",
        contact_info: data.contact_info || "",
        notes: data.notes || "",
      });
    } catch (err) {
      setError(err.message || "Client not found.");
    } finally {
      setLoading(false);
    }
  }, [clientId]);

  useEffect(() => {
    loadClient();
  }, [loadClient]);

  async function handleSaveProfile(e) {
    e.preventDefault();
    setSaving(true);
    setError("");
    setNotice("");
    try {
      await api.updateClient(client.id, form);
      setEditing(false);
      setNotice("Client profile updated.");
      await loadClient();
    } catch (err) {
      setError(err.message || "Failed to update client.");
    } finally {
      setSaving(false);
    }
  }

  async function handleDelete() {
    if (!window.confirm(`Delete client "${client.name}"? Projects will remain unassigned.`)) {
      return;
    }
    try {
      await api.deleteClient(client.id);
      navigate("/clients");
    } catch (err) {
      setError(err.message || "Failed to delete client.");
    }
  }

  async function handleAddLink(payload) {
    await api.createClientLink(client.id, payload);
    setNotice("Link added to client profile.");
    await loadClient();
  }

  async function handleDeleteLink(link) {
    await api.deleteLink(link.id);
    setNotice("Link removed.");
    await loadClient();
  }

  if (loading) {
    return (
      <div className="space-y-4">
        <div className="h-32 animate-pulse rounded-2xl bg-slate-100" />
        <div className="h-64 animate-pulse rounded-2xl bg-slate-100" />
      </div>
    );
  }

  if (!client) {
    return (
      <EmptyState
        icon={Building2}
        title="Client unavailable"
        description={error || "This client could not be loaded."}
        action={
          <Link to="/clients" className="btn-primary">
            <ArrowLeft className="h-4 w-4" />
            Back to Clients
          </Link>
        }
      />
    );
  }

  const tabs = [
    { id: "projects", label: "Projects", count: client.projects.length, icon: FolderKanban },
    { id: "feedback", label: "Feedback", count: client.feedback_items.length, icon: MessageSquareWarning },
    { id: "links", label: "Docs & Links", count: client.links.length, icon: Link2 },
    { id: "activity", label: "Activity", count: client.activity_events.length, icon: Activity },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link
          to="/clients"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-navy-900"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Clients
        </Link>
        <div className="flex gap-2">
          <button
            type="button"
            onClick={() => setEditing((prev) => !prev)}
            className="btn-secondary px-3.5 py-2 text-xs"
          >
            {editing ? "Close Editor" : "Edit Profile"}
          </button>
          <button
            type="button"
            onClick={handleDelete}
            className="inline-flex items-center gap-1.5 rounded-xl border border-rose-200 bg-white px-3.5 py-2 text-xs font-semibold text-rose-600 hover:bg-rose-50"
          >
            <Trash2 className="h-3.5 w-3.5" />
            Delete
          </button>
        </div>
      </div>

      {notice && (
        <AlertBanner variant="success" message={notice} onDismiss={() => setNotice("")} />
      )}
      {error && (
        <AlertBanner variant="error" message={error} onDismiss={() => setError("")} />
      )}

      <div className="surface-card p-6">
        <div className="flex flex-col gap-4 md:flex-row md:items-start md:justify-between">
          <div>
            <h2 className="text-2xl font-bold text-navy-900">{client.name}</h2>
            {client.company_name && (
              <p className="mt-0.5 flex items-center gap-1.5 text-sm font-medium text-brand-700">
                <Building2 className="h-4 w-4" />
                {client.company_name}
              </p>
            )}
            <div className="mt-3 flex flex-wrap gap-4 text-xs text-slate-600">
              {client.email && (
                <span className="inline-flex items-center gap-1.5">
                  <Mail className="h-3.5 w-3.5 text-slate-400" />
                  {client.email}
                </span>
              )}
              {client.phone && (
                <span className="inline-flex items-center gap-1.5">
                  <Phone className="h-3.5 w-3.5 text-slate-400" />
                  {client.phone}
                </span>
              )}
              {client.website && (
                <a
                  href={client.website}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1.5 text-brand-700 hover:underline"
                >
                  <Globe className="h-3.5 w-3.5" />
                  {client.website}
                </a>
              )}
            </div>
            {client.notes && (
              <p className="mt-3 max-w-3xl rounded-xl bg-slate-50 p-3 text-sm text-slate-700">
                {client.notes}
              </p>
            )}
          </div>

          <div className="flex shrink-0 flex-wrap gap-2">
            <button
              type="button"
              onClick={() => setScheduleOpen(true)}
              className="btn-secondary"
            >
              <CalendarClock className="h-4 w-4 text-brand-600" />
              Schedule Meeting
            </button>
            <Link
              to={`/projects/new?client_id=${client.id}`}
              className="btn-primary"
            >
              <FolderPlus className="h-4 w-4" />
              New Project for Client
            </Link>
          </div>
        </div>

        <ScheduleMeetingModal
          open={scheduleOpen}
          onClose={() => setScheduleOpen(false)}
          defaultClientId={client.id}
          googleStatus={googleStatus}
          onScheduled={(m) => {
            setNotice(
              m.meet_link
                ? `Scheduled "${m.title}" with Google Meet link ready.`
                : `Scheduled "${m.title}".`
            );
            loadClient();
          }}
        />

        {editing && (
          <form
            onSubmit={handleSaveProfile}
            className="mt-6 grid gap-3 border-t border-slate-100 pt-6 sm:grid-cols-2 lg:grid-cols-3"
          >
            <div>
              <label className="form-label">Name *</label>
              <input
                className="form-input"
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
                required
              />
            </div>
            <div>
              <label className="form-label">Company</label>
              <input
                className="form-input"
                value={form.company_name}
                onChange={(e) => setForm({ ...form, company_name: e.target.value })}
              />
            </div>
            <div>
              <label className="form-label">Email</label>
              <input
                className="form-input"
                type="email"
                value={form.email}
                onChange={(e) => setForm({ ...form, email: e.target.value })}
              />
            </div>
            <div>
              <label className="form-label">Phone</label>
              <input
                className="form-input"
                value={form.phone}
                onChange={(e) => setForm({ ...form, phone: e.target.value })}
              />
            </div>
            <div className="sm:col-span-2">
              <label className="form-label">Website</label>
              <input
                className="form-input"
                value={form.website}
                onChange={(e) => setForm({ ...form, website: e.target.value })}
              />
            </div>
            <div className="sm:col-span-2 lg:col-span-3">
              <label className="form-label">Internal Notes</label>
              <textarea
                rows={2}
                className="form-input"
                value={form.notes}
                onChange={(e) => setForm({ ...form, notes: e.target.value })}
              />
            </div>
            <div className="flex justify-end gap-2 sm:col-span-2 lg:col-span-3">
              <button type="submit" disabled={saving} className="btn-primary">
                <Save className="h-4 w-4" />
                {saving ? "Saving..." : "Save Changes"}
              </button>
            </div>
          </form>
        )}
      </div>

      <div className="surface-card overflow-hidden">
        <div className="flex overflow-x-auto border-b border-slate-100 px-4">
          {tabs.map(({ id, label, count, icon: Icon }) => {
            const active = activeTab === id;
            return (
              <button
                key={id}
                type="button"
                onClick={() => setActiveTab(id)}
                className={`inline-flex shrink-0 items-center gap-2 border-b-2 px-4 py-3.5 text-sm font-semibold ${
                  active
                    ? "border-brand-600 text-brand-700"
                    : "border-transparent text-slate-500 hover:text-navy-900"
                }`}
              >
                <Icon className="h-4 w-4" />
                {label}
                <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-bold text-slate-600">
                  {count}
                </span>
              </button>
            );
          })}
        </div>

        <div className="p-6">
          {activeTab === "projects" &&
            (client.projects.length === 0 ? (
              <EmptyState
                icon={FolderKanban}
                title="No projects for this client"
                description="Start a new project linked directly to this client profile."
                action={
                  <Link
                    to={`/projects/new?client_id=${client.id}`}
                    className="btn-primary"
                  >
                    <FolderPlus className="h-4 w-4" />
                    Create Project
                  </Link>
                }
              />
            ) : (
              <div className="grid gap-4 sm:grid-cols-2">
                {client.projects.map((p) => {
                  const prMeta = PRIORITY_META[p.priority] || PRIORITY_META.medium;
                  return (
                    <Link
                      key={p.id}
                      to={`/projects/${p.id}`}
                      className="rounded-2xl border border-slate-200 bg-white p-5 shadow-card transition-all hover:border-brand-300"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <h4 className="font-bold text-navy-900">{p.name}</h4>
                        <StatusBadge status={p.status} />
                      </div>
                      <p className="mt-1 text-xs font-medium text-brand-700">
                        {p.project_type}
                      </p>
                      <div className="mt-3 flex flex-wrap items-center gap-2 text-xs text-slate-500">
                        <span className={`rounded-full border px-2 py-0.5 font-semibold ${prMeta.classes}`}>
                          {prMeta.label}
                        </span>
                        <span>
                          {p.completed_task_count}/{p.task_count} tasks done
                        </span>
                        {p.target_end_date && (
                          <span>Target {formatDate(p.target_end_date)}</span>
                        )}
                      </div>
                    </Link>
                  );
                })}
              </div>
            ))}

          {activeTab === "feedback" &&
            (client.feedback_items.length === 0 ? (
              <EmptyState
                icon={MessageSquareWarning}
                title="No client feedback logged yet"
                description="Feedback added inside any of this client's projects will appear here."
              />
            ) : (
              <div className="space-y-3">
                {client.feedback_items.map((fb) => {
                  const meta = FEEDBACK_STATUS_META[fb.status] || FEEDBACK_STATUS_META.new_feedback;
                  return (
                    <div
                      key={fb.id}
                      className="rounded-2xl border border-slate-200 bg-white p-4 shadow-card"
                    >
                      <div className="flex flex-wrap items-center gap-2 text-xs">
                        <Link
                          to={`/projects/${fb.project_id}`}
                          className="font-bold text-brand-700 hover:underline"
                        >
                          {fb.project_name}
                        </Link>
                        {fb.deliverable && (
                          <span className="font-semibold text-navy-900">
                            · {fb.deliverable}
                          </span>
                        )}
                        <span className={`rounded-full border px-2 py-0.5 font-semibold ${meta.classes}`}>
                          {meta.label}
                        </span>
                      </div>
                      <p className="mt-1.5 text-sm text-navy-800">{fb.description}</p>
                      <p className="mt-1 text-xs text-slate-400">
                        {formatDate(fb.date_received)}
                      </p>
                    </div>
                  );
                })}
              </div>
            ))}

          {activeTab === "links" && (
            <LinksPanel
              links={client.links}
              onCreate={handleAddLink}
              onDelete={handleDeleteLink}
            />
          )}

          {activeTab === "activity" && (
            <ActivityTimeline events={client.activity_events} />
          )}
        </div>
      </div>
    </div>
  );
}
