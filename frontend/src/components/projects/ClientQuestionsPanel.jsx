import { useCallback, useEffect, useState } from "react";
import { Check, Copy, HelpCircle, Plus, Save, Sparkles, Trash2 } from "lucide-react";
import { api } from "../../api/client";
import EmptyState from "../ui/EmptyState";

export default function ClientQuestionsPanel({ projectId, onError, onNotice }) {
  const [questions, setQuestions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [copiedId, setCopiedId] = useState(null);
  const [newQuestion, setNewQuestion] = useState("");
  const [newField, setNewField] = useState("");
  const [editingId, setEditingId] = useState(null);
  const [editText, setEditText] = useState("");
  const [editAnswer, setEditAnswer] = useState("");

  const loadQuestions = useCallback(async () => {
    setLoading(true);
    try {
      const data = await api.listQuestions(projectId);
      setQuestions(data);
    } catch (err) {
      onError(err.message || "Failed to load questions.");
    } finally {
      setLoading(false);
    }
  }, [projectId, onError]);

  useEffect(() => {
    loadQuestions();
  }, [loadQuestions]);

  async function handleGenerate() {
    setGenerating(true);
    try {
      const data = await api.generateQuestions(projectId);
      setQuestions(data);
      if (onNotice) {
        onNotice(`Generated client clarification list (${data.length} total question(s)).`);
      }
    } catch (err) {
      onError(err.message || "Failed to generate questions.");
    } finally {
      setGenerating(false);
    }
  }

  async function handleAddCustom(e) {
    e.preventDefault();
    if (!newQuestion.trim()) return;
    try {
      await api.createQuestion(projectId, {
        question_text: newQuestion.trim(),
        checklist_field: newField.trim() || null,
      });
      setNewQuestion("");
      setNewField("");
      await loadQuestions();
    } catch (err) {
      onError(err.message || "Failed to add question.");
    }
  }

  async function handleSaveEdit(qId) {
    try {
      await api.updateQuestion(projectId, qId, {
        question_text: editText.trim(),
        answer_text: editAnswer.trim() || null,
        status: editAnswer.trim() ? "answered" : "open",
      });
      setEditingId(null);
      await loadQuestions();
    } catch (err) {
      onError(err.message || "Failed to save question.");
    }
  }

  async function handleDelete(qId) {
    try {
      await api.deleteQuestion(projectId, qId);
      await loadQuestions();
    } catch (err) {
      onError(err.message || "Failed to delete question.");
    }
  }

  async function copyText(text, id) {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedId(id);
      setTimeout(() => setCopiedId(null), 1800);
    } catch {
      onError("Clipboard permission denied in browser.");
    }
  }

  function handleCopyAll() {
    const open = questions.filter((q) => q.status === "open");
    if (open.length === 0) return;
    const formatted = open
      .map((q, idx) => `${idx + 1}. ${q.checklist_field ? `[${q.checklist_field}] ` : ""}${q.question_text}`)
      .join("\n");
    copyText(formatted, "all");
  }

  if (loading) {
    return <div className="h-48 animate-pulse rounded-2xl bg-slate-100" />;
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="text-base font-bold text-navy-900">
            Client Clarification Questions ({questions.length})
          </h3>
          <p className="text-xs text-slate-500">
            Focused questions linked to MISSING and UNCLEAR requirements or checklist fields.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          {questions.some((q) => q.status === "open") && (
            <button type="button" onClick={handleCopyAll} className="btn-secondary px-3 py-2 text-xs">
              {copiedId === "all" ? <Check className="h-3.5 w-3.5 text-emerald-600" /> : <Copy className="h-3.5 w-3.5" />}
              {copiedId === "all" ? "Copied Open Questions" : "Copy All Open"}
            </button>
          )}
          <button
            type="button"
            onClick={handleGenerate}
            disabled={generating}
            className="btn-primary px-3.5 py-2 text-xs"
          >
            <Sparkles className="h-3.5 w-3.5" />
            {generating ? "Generating..." : "Generate Questions"}
          </button>
        </div>
      </div>

      {/* Add custom question */}
      <form onSubmit={handleAddCustom} className="flex flex-col gap-2 rounded-xl border border-slate-200 bg-slate-50 p-3 sm:flex-row">
        <input
          type="text"
          value={newField}
          onChange={(e) => setNewField(e.target.value)}
          placeholder="Checklist field (optional)"
          className="form-input py-1.5 text-xs sm:w-48"
        />
        <input
          type="text"
          value={newQuestion}
          onChange={(e) => setNewQuestion(e.target.value)}
          placeholder="Add a custom question for the client..."
          className="form-input flex-1 py-1.5 text-xs"
        />
        <button type="submit" className="btn-secondary px-3 py-1.5 text-xs">
          <Plus className="h-3.5 w-3.5" />
          Add Question
        </button>
      </form>

      {questions.length === 0 ? (
        <EmptyState
          icon={HelpCircle}
          title="No client questions yet"
          description="Click 'Generate Questions' to create focused questions for all missing and unclear checklist fields or requirements."
        />
      ) : (
        <div className="space-y-3">
          {questions.map((q) => {
            const isEditing = editingId === q.id;
            return (
              <div key={q.id} className="rounded-2xl border border-slate-200 bg-white p-4 shadow-card">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2 text-xs">
                    {q.checklist_field && (
                      <span className="rounded-full bg-brand-50 px-2.5 py-0.5 font-semibold text-brand-700">
                        {q.checklist_field}
                      </span>
                    )}
                    <span
                      className={`rounded-full px-2.5 py-0.5 font-semibold ${
                        q.status === "answered"
                          ? "bg-emerald-50 text-emerald-700"
                          : "bg-amber-50 text-amber-700"
                      }`}
                    >
                      {q.status}
                    </span>
                  </div>

                  <div className="flex items-center gap-1.5">
                    <button
                      type="button"
                      onClick={() => copyText(q.question_text, q.id)}
                      className="rounded-lg border border-slate-200 p-1.5 text-slate-500 hover:bg-slate-50"
                      title="Copy question"
                    >
                      {copiedId === q.id ? (
                        <Check className="h-3.5 w-3.5 text-emerald-600" />
                      ) : (
                        <Copy className="h-3.5 w-3.5" />
                      )}
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        setEditingId(isEditing ? null : q.id);
                        setEditText(q.question_text);
                        setEditAnswer(q.answer_text || "");
                      }}
                      className="rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-semibold text-navy-700 hover:bg-slate-50"
                    >
                      {isEditing ? "Cancel" : "Edit / Answer"}
                    </button>
                    <button
                      type="button"
                      onClick={() => handleDelete(q.id)}
                      className="rounded-lg border border-slate-200 p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                      title="Delete question"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>

                {isEditing ? (
                  <div className="mt-3 space-y-2">
                    <input
                      type="text"
                      value={editText}
                      onChange={(e) => setEditText(e.target.value)}
                      className="form-input text-sm"
                    />
                    <textarea
                      rows={2}
                      value={editAnswer}
                      onChange={(e) => setEditAnswer(e.target.value)}
                      placeholder="Client response (optional)..."
                      className="form-input text-sm"
                    />
                    <div className="flex justify-end">
                      <button
                        type="button"
                        onClick={() => handleSaveEdit(q.id)}
                        className="btn-primary px-3 py-1.5 text-xs"
                      >
                        <Save className="h-3.5 w-3.5" />
                        Save
                      </button>
                    </div>
                  </div>
                ) : (
                  <>
                    <p className="mt-2 text-sm font-semibold text-navy-900">
                      {q.question_text}
                    </p>
                    {q.rationale && (
                      <p className="mt-1 text-xs text-slate-500">{q.rationale}</p>
                    )}
                    {q.answer_text && (
                      <div className="mt-2 rounded-lg border border-emerald-200 bg-emerald-50/70 px-3 py-2 text-xs text-emerald-900">
                        <strong>Answer:</strong> {q.answer_text}
                      </div>
                    )}
                  </>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
