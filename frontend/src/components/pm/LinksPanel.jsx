import { useState } from "react";
import { ExternalLink, Link2, Plus, Trash2 } from "lucide-react";
import EmptyState from "../ui/EmptyState";
import { LINK_TYPES, LINK_TYPE_LABELS } from "../../constants/projectTypes";
import { formatDate } from "../../utils/format";

export default function LinksPanel({ links, onCreate, onDelete }) {
  const [showForm, setShowForm] = useState(false);
  const [title, setTitle] = useState("");
  const [url, setUrl] = useState("");
  const [linkType, setLinkType] = useState("document");
  const [description, setDescription] = useState("");
  const [saving, setSaving] = useState(false);

  async function handleSubmit(e) {
    e.preventDefault();
    if (!title.trim() || !url.trim()) return;
    setSaving(true);
    try {
      await onCreate({
        title: title.trim(),
        url: url.trim(),
        link_type: linkType,
        description: description.trim() || null,
      });
      setTitle("");
      setUrl("");
      setDescription("");
      setLinkType("document");
      setShowForm(false);
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <h3 className="text-sm font-bold text-navy-900">
            Documents &amp; Links ({links.length})
          </h3>
          <p className="text-xs text-slate-500">
            Store Figma boards, specs, Drive docs, repositories, and reference URLs.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setShowForm((prev) => !prev)}
          className="btn-primary px-3.5 py-2 text-xs"
        >
          <Plus className="h-4 w-4" />
          {showForm ? "Cancel" : "Add Link"}
        </button>
      </div>

      {showForm && (
        <form
          onSubmit={handleSubmit}
          className="grid gap-3 rounded-2xl border border-brand-200 bg-brand-50/40 p-5 sm:grid-cols-2 lg:grid-cols-4"
        >
          <div>
            <label className="form-label">Title *</label>
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g., Figma Design File"
              className="form-input"
              required
            />
          </div>
          <div className="sm:col-span-2">
            <label className="form-label">URL *</label>
            <input
              type="url"
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              placeholder="https://..."
              className="form-input"
              required
            />
          </div>
          <div>
            <label className="form-label">Type</label>
            <select
              value={linkType}
              onChange={(e) => setLinkType(e.target.value)}
              className="form-input"
            >
              {LINK_TYPES.map((t) => (
                <option key={t.value} value={t.value}>
                  {t.label}
                </option>
              ))}
            </select>
          </div>
          <div className="sm:col-span-2 lg:col-span-4">
            <label className="form-label">Notes</label>
            <input
              type="text"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Optional description..."
              className="form-input"
            />
          </div>
          <div className="flex justify-end gap-2 sm:col-span-2 lg:col-span-4">
            <button
              type="button"
              onClick={() => setShowForm(false)}
              className="btn-secondary px-3 py-1.5 text-xs"
            >
              Cancel
            </button>
            <button type="submit" disabled={saving} className="btn-primary px-4 py-1.5 text-xs">
              {saving ? "Saving..." : "Save Link"}
            </button>
          </div>
        </form>
      )}

      {links.length === 0 ? (
        <EmptyState
          icon={Link2}
          title="No documents or links saved"
          description="Keep important URLs, specs, designs, and reference materials attached to this record."
        />
      ) : (
        <div className="grid gap-3 sm:grid-cols-2">
          {links.map((link) => (
            <div
              key={link.id}
              className="flex items-start justify-between gap-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-card"
            >
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="rounded-md bg-slate-100 px-2 py-0.5 text-[10px] font-bold uppercase text-navy-700">
                    {LINK_TYPE_LABELS[link.link_type] || link.link_type}
                  </span>
                  <span className="text-[11px] text-slate-400">
                    {formatDate(link.created_at)}
                  </span>
                </div>
                <a
                  href={link.url}
                  target="_blank"
                  rel="noreferrer"
                  className="mt-1.5 inline-flex max-w-full items-center gap-1.5 font-bold text-navy-900 hover:text-brand-700"
                >
                  <span className="truncate">{link.title}</span>
                  <ExternalLink className="h-3.5 w-3.5 shrink-0" />
                </a>
                {link.description && (
                  <p className="mt-1 text-xs text-slate-500">{link.description}</p>
                )}
              </div>

              <button
                type="button"
                onClick={() => onDelete(link)}
                className="shrink-0 rounded-lg p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                aria-label={`Delete link ${link.title}`}
              >
                <Trash2 className="h-4 w-4" />
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
