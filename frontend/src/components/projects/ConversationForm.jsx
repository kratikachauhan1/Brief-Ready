import { useState } from "react";
import { Save } from "lucide-react";
import { SOURCE_TYPES } from "../../constants/projectTypes";
import AlertBanner from "../ui/AlertBanner";

export default function ConversationForm({
  onSubmit,
  submitting = false,
  submitLabel = "Save Conversation",
  defaultTitle = "",
}) {
  const [title, setTitle] = useState(defaultTitle);
  const [sourceType, setSourceType] = useState("manual_conversation");
  const [participants, setParticipants] = useState("");
  const [rawContent, setRawContent] = useState("");
  const [error, setError] = useState("");

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");

    if (!title.trim()) {
      setError("Please enter a title for this conversation source.");
      return;
    }
    if (!rawContent.trim()) {
      setError("Please paste the client conversation or meeting notes.");
      return;
    }

    try {
      await onSubmit({
        title: title.trim(),
        source_type: sourceType,
        participants: participants.trim() || null,
        raw_content: rawContent.trim(),
      });
      setTitle("");
      setParticipants("");
      setRawContent("");
      setSourceType("manual_conversation");
    } catch (err) {
      setError(err.message || "Unable to save conversation.");
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      {error && (
        <AlertBanner
          variant="error"
          message={error}
          onDismiss={() => setError("")}
        />
      )}

      <div className="grid gap-4 sm:grid-cols-2">
        <div>
          <label htmlFor="source-title" className="form-label">
            Conversation Title <span className="text-rose-500">*</span>
          </label>
          <input
            id="source-title"
            type="text"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="e.g., Discovery Call Notes"
            className="form-input"
            maxLength={200}
            required
          />
        </div>

        <div>
          <label htmlFor="source-type" className="form-label">
            Source Type
          </label>
          <select
            id="source-type"
            value={sourceType}
            onChange={(e) => setSourceType(e.target.value)}
            className="form-input"
          >
            {SOURCE_TYPES.map((item) => (
              <option key={item.value} value={item.value}>
                {item.label}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div>
        <label htmlFor="source-participants" className="form-label">
          Participants <span className="font-normal text-slate-400">(optional)</span>
        </label>
        <input
          id="source-participants"
          type="text"
          value={participants}
          onChange={(e) => setParticipants(e.target.value)}
          placeholder="e.g., Alex (Client PM), Maya (Lead Engineer)"
          className="form-input"
          maxLength={500}
        />
      </div>

      <div>
        <div className="mb-1.5 flex items-center justify-between">
          <label htmlFor="source-content" className="form-label mb-0">
            Client Conversation <span className="text-rose-500">*</span>
          </label>
          <span className="text-xs text-slate-400">
            {rawContent.length.toLocaleString()} characters
          </span>
        </div>
        <textarea
          id="source-content"
          rows={8}
          value={rawContent}
          onChange={(e) => setRawContent(e.target.value)}
          placeholder="Paste client messages, discovery call transcripts, emails, or scoping notes here..."
          className="form-input resize-y font-sans leading-relaxed"
          required
        />
      </div>

      <div className="flex justify-end">
        <button type="submit" disabled={submitting} className="btn-primary">
          <Save className="h-4 w-4" />
          {submitting ? "Saving..." : submitLabel}
        </button>
      </div>
    </form>
  );
}
