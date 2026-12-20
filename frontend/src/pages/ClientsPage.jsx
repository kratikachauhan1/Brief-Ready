import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Building2,
  FolderKanban,
  Mail,
  Phone,
  Plus,
  Search,
  Users,
} from "lucide-react";
import { api } from "../api/client";
import AlertBanner from "../components/ui/AlertBanner";
import EmptyState from "../components/ui/EmptyState";

export default function ClientsPage() {
  const [clients, setClients] = useState([]);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [showForm, setShowForm] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const [name, setName] = useState("");
  const [companyName, setCompanyName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [website, setWebsite] = useState("");
  const [notes, setNotes] = useState("");

  const loadClients = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await api.listClients(search.trim());
      setClients(data);
    } catch (err) {
      setError(err.message || "Failed to load clients.");
    } finally {
      setLoading(false);
    }
  }, [search]);

  useEffect(() => {
    const t = setTimeout(loadClients, 150);
    return () => clearTimeout(t);
  }, [loadClients]);

  async function handleCreate(e) {
    e.preventDefault();
    if (!name.trim()) return;
    setSaving(true);
    setError("");
    setNotice("");
    try {
      const created = await api.createClient({
        name: name.trim(),
        company_name: companyName.trim() || null,
        email: email.trim() || null,
        phone: phone.trim() || null,
        website: website.trim() || null,
        notes: notes.trim() || null,
      });
      setName("");
      setCompanyName("");
      setEmail("");
      setPhone("");
      setWebsite("");
      setNotes("");
      setShowForm(false);
      setNotice(`Added client "${created.name}".`);
      await loadClients();
    } catch (err) {
      setError(err.message || "Failed to create client.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="surface-card p-5">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search clients by name, company, or email..."
              className="form-input pl-10"
              aria-label="Search clients"
            />
          </div>
          <button
            type="button"
            onClick={() => setShowForm((prev) => !prev)}
            className="btn-primary shrink-0"
          >
            <Plus className="h-4 w-4" />
            {showForm ? "Cancel" : "Add Client"}
          </button>
        </div>
      </div>

      {error && (
        <AlertBanner variant="error" message={error} onDismiss={() => setError("")} />
      )}
      {notice && (
        <AlertBanner variant="success" message={notice} onDismiss={() => setNotice("")} />
      )}

      {showForm && (
        <form
          onSubmit={handleCreate}
          className="surface-card space-y-4 border-brand-200 p-6"
        >
          <h2 className="text-base font-bold text-navy-900">New Client Profile</h2>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            <div>
              <label className="form-label">Client Name *</label>
              <input
                type="text"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="e.g., Maya Sharma"
                className="form-input"
                required
              />
            </div>
            <div>
              <label className="form-label">Company Name</label>
              <input
                type="text"
                value={companyName}
                onChange={(e) => setCompanyName(e.target.value)}
                placeholder="e.g., Northstar Studio"
                className="form-input"
              />
            </div>
            <div>
              <label className="form-label">Email</label>
              <input
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="client@company.com"
                className="form-input"
              />
            </div>
            <div>
              <label className="form-label">Phone</label>
              <input
                type="text"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                placeholder="+91 ..."
                className="form-input"
              />
            </div>
            <div className="sm:col-span-2">
              <label className="form-label">Website</label>
              <input
                type="url"
                value={website}
                onChange={(e) => setWebsite(e.target.value)}
                placeholder="https://company.com"
                className="form-input"
              />
            </div>
            <div className="sm:col-span-2 lg:col-span-3">
              <label className="form-label">Internal Notes</label>
              <textarea
                rows={2}
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                placeholder="Communication preferences, timezone, key context..."
                className="form-input resize-y"
              />
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setShowForm(false)}
              className="btn-secondary"
            >
              Cancel
            </button>
            <button type="submit" disabled={saving} className="btn-primary">
              {saving ? "Saving..." : "Save Client"}
            </button>
          </div>
        </form>
      )}

      {loading ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {[1, 2, 3].map((i) => (
            <div key={i} className="h-36 animate-pulse rounded-2xl bg-slate-100" />
          ))}
        </div>
      ) : clients.length === 0 ? (
        <div className="surface-card p-6">
          <EmptyState
            icon={Users}
            title={search ? "No matching clients" : "No clients yet"}
            description="Create a client profile to organize multiple projects, feedback, links, and relationship history."
            action={
              !showForm ? (
                <button
                  type="button"
                  onClick={() => setShowForm(true)}
                  className="btn-primary"
                >
                  <Plus className="h-4 w-4" />
                  Add First Client
                </button>
              ) : null
            }
          />
        </div>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {clients.map((client) => (
            <Link
              key={client.id}
              to={`/clients/${client.id}`}
              className="surface-card group flex flex-col justify-between p-5 transition-all hover:border-brand-300"
            >
              <div>
                <h3 className="text-base font-bold text-navy-900 group-hover:text-brand-700">
                  {client.name}
                </h3>
                {client.company_name && (
                  <p className="mt-0.5 flex items-center gap-1.5 text-xs font-medium text-slate-500">
                    <Building2 className="h-3.5 w-3.5" />
                    {client.company_name}
                  </p>
                )}
                <div className="mt-3 space-y-1 text-xs text-slate-600">
                  {client.email && (
                    <p className="flex items-center gap-1.5 truncate">
                      <Mail className="h-3.5 w-3.5 shrink-0 text-slate-400" />
                      {client.email}
                    </p>
                  )}
                  {client.phone && (
                    <p className="flex items-center gap-1.5">
                      <Phone className="h-3.5 w-3.5 shrink-0 text-slate-400" />
                      {client.phone}
                    </p>
                  )}
                </div>
              </div>

              <div className="mt-4 flex items-center justify-between border-t border-slate-100 pt-3 text-xs">
                <span className="inline-flex items-center gap-1 font-semibold text-navy-800">
                  <FolderKanban className="h-3.5 w-3.5 text-brand-600" />
                  {client.active_project_count} active · {client.project_count} total
                </span>
                {client.pending_feedback_count > 0 && (
                  <span className="rounded-full bg-amber-50 px-2 py-0.5 font-semibold text-amber-800">
                    {client.pending_feedback_count} feedback
                  </span>
                )}
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
