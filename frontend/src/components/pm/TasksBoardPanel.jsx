import { useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertCircle,
  Calendar,
  Columns3,
  List,
  Plus,
  Trash2,
} from "lucide-react";
import EmptyState from "../ui/EmptyState";
import {
  PRIORITIES,
  PRIORITY_META,
  TASK_STATUSES,
  TASK_STATUS_META,
} from "../../constants/projectTypes";
import { formatDate } from "../../utils/format";

export default function TasksBoardPanel({
  tasks,
  projects = [],
  milestones = [],
  fixedProjectId = null,
  onCreateTask,
  onUpdateTask,
  onDeleteTask,
  loading = false,
}) {
  const [viewMode, setViewMode] = useState("kanban"); // kanban | list
  const [showForm, setShowForm] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [priorityFilter, setPriorityFilter] = useState("all");
  const [overdueOnly, setOverdueOnly] = useState(false);

  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [projectId, setProjectId] = useState(
    fixedProjectId ? String(fixedProjectId) : projects[0] ? String(projects[0].id) : ""
  );
  const [milestoneId, setMilestoneId] = useState("");
  const [priority, setPriority] = useState("medium");
  const [status, setStatus] = useState("not_started");
  const [dueDate, setDueDate] = useState("");

  const filtered = tasks.filter((task) => {
    if (priorityFilter !== "all" && task.priority !== priorityFilter) return false;
    if (overdueOnly && !task.is_overdue) return false;
    return true;
  });

  async function handleSubmit(e) {
    e.preventDefault();
    if (!title.trim()) return;
    const targetPid = fixedProjectId ? Number(fixedProjectId) : Number(projectId);
    if (!targetPid) return;
    setSubmitting(true);
    try {
      await onCreateTask({
        project_id: targetPid,
        milestone_id: milestoneId ? Number(milestoneId) : null,
        title: title.trim(),
        description: description.trim() || null,
        priority,
        status,
        due_date: dueDate || null,
      });
      setTitle("");
      setDescription("");
      setMilestoneId("");
      setDueDate("");
      setPriority("medium");
      setStatus("not_started");
      setShowForm(false);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <div className="inline-flex rounded-xl border border-slate-200 bg-white p-0.5">
            <button
              type="button"
              onClick={() => setViewMode("kanban")}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors ${
                viewMode === "kanban"
                  ? "bg-navy-900 text-white"
                  : "text-slate-600 hover:text-navy-900"
              }`}
            >
              <Columns3 className="h-3.5 w-3.5" />
              Kanban
            </button>
            <button
              type="button"
              onClick={() => setViewMode("list")}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors ${
                viewMode === "list"
                  ? "bg-navy-900 text-white"
                  : "text-slate-600 hover:text-navy-900"
              }`}
            >
              <List className="h-3.5 w-3.5" />
              List
            </button>
          </div>

          <select
            value={priorityFilter}
            onChange={(e) => setPriorityFilter(e.target.value)}
            className="form-input w-auto py-1.5 text-xs"
            aria-label="Filter tasks by priority"
          >
            <option value="all">All priorities</option>
            {PRIORITIES.map((p) => (
              <option key={p} value={p}>
                {PRIORITY_META[p].label}
              </option>
            ))}
          </select>

          <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700">
            <input
              type="checkbox"
              checked={overdueOnly}
              onChange={(e) => setOverdueOnly(e.target.checked)}
              className="rounded border-slate-300 text-brand-600 focus:ring-brand-500"
            />
            Overdue only
          </label>
        </div>

        <button
          type="button"
          onClick={() => {
            if (!fixedProjectId && !projectId && projects[0]) {
              setProjectId(String(projects[0].id));
            }
            setShowForm((prev) => !prev);
          }}
          className="btn-primary px-3.5 py-2 text-xs"
          disabled={!fixedProjectId && projects.length === 0}
        >
          <Plus className="h-4 w-4" />
          {showForm ? "Cancel" : "Add Task"}
        </button>
      </div>

      {showForm && (
        <form
          onSubmit={handleSubmit}
          className="space-y-4 rounded-2xl border border-brand-200 bg-brand-50/40 p-5"
        >
          <h4 className="text-sm font-bold text-navy-900">New Task</h4>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <div className="sm:col-span-2">
              <label className="form-label">Task Title *</label>
              <input
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="e.g., Deliver mobile homepage wireframe"
                className="form-input"
                required
              />
            </div>

            {!fixedProjectId && (
              <div>
                <label className="form-label">Project *</label>
                <select
                  value={projectId}
                  onChange={(e) => setProjectId(e.target.value)}
                  className="form-input"
                  required
                >
                  {projects.map((p) => (
                    <option key={p.id} value={String(p.id)}>
                      {p.name}
                    </option>
                  ))}
                </select>
              </div>
            )}

            {fixedProjectId && milestones.length > 0 && (
              <div>
                <label className="form-label">Milestone</label>
                <select
                  value={milestoneId}
                  onChange={(e) => setMilestoneId(e.target.value)}
                  className="form-input"
                >
                  <option value="">No milestone</option>
                  {milestones.map((m) => (
                    <option key={m.id} value={String(m.id)}>
                      {m.title}
                    </option>
                  ))}
                </select>
              </div>
            )}

            <div>
              <label className="form-label">Status</label>
              <select
                value={status}
                onChange={(e) => setStatus(e.target.value)}
                className="form-input"
              >
                {TASK_STATUSES.map((s) => (
                  <option key={s} value={s}>
                    {TASK_STATUS_META[s].label}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="form-label">Priority</label>
              <select
                value={priority}
                onChange={(e) => setPriority(e.target.value)}
                className="form-input"
              >
                {PRIORITIES.map((p) => (
                  <option key={p} value={p}>
                    {PRIORITY_META[p].label}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="form-label">Due Date</label>
              <input
                type="date"
                value={dueDate}
                onChange={(e) => setDueDate(e.target.value)}
                className="form-input"
              />
            </div>

            <div className="sm:col-span-2 lg:col-span-4">
              <label className="form-label">Description</label>
              <textarea
                rows={2}
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="Notes, acceptance details, or client expectations..."
                className="form-input resize-y"
              />
            </div>
          </div>

          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setShowForm(false)}
              className="btn-secondary px-3 py-1.5 text-xs"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="btn-primary px-4 py-1.5 text-xs"
            >
              {submitting ? "Saving..." : "Create Task"}
            </button>
          </div>
        </form>
      )}

      {loading ? (
        <div className="grid gap-4 md:grid-cols-3">
          {[1, 2, 3].map((i) => (
            <div key={i} className="h-40 animate-pulse rounded-2xl bg-slate-100" />
          ))}
        </div>
      ) : filtered.length === 0 ? (
        <EmptyState
          icon={Columns3}
          title="No tasks yet"
          description="Create tasks to track deliverables, client follow-ups, and deadlines."
          action={
            !showForm && (fixedProjectId || projects.length > 0) ? (
              <button
                type="button"
                onClick={() => setShowForm(true)}
                className="btn-primary"
              >
                <Plus className="h-4 w-4" />
                Add First Task
              </button>
            ) : null
          }
        />
      ) : viewMode === "kanban" ? (
        <div className="overflow-x-auto pb-2">
          <div className="grid min-w-[1120px] grid-cols-5 gap-4">
          {TASK_STATUSES.map((colStatus) => {
            const colMeta = TASK_STATUS_META[colStatus];
            const colTasks = filtered.filter((t) => t.status === colStatus);
            return (
              <div
                key={colStatus}
                className="flex min-w-0 flex-col rounded-2xl border border-slate-200/80 bg-slate-50/70 p-3"
              >
                <div
                  className={`mb-3 flex items-center justify-between border-b-2 pb-2 ${colMeta.headerBorder}`}
                >
                  <span className="text-xs font-bold text-navy-900">
                    {colMeta.label}
                  </span>
                  <span className="rounded-full bg-white px-2 py-0.5 text-[11px] font-bold text-slate-600 shadow-sm">
                    {colTasks.length}
                  </span>
                </div>

                <div className="space-y-2.5">
                  {colTasks.map((task) => {
                    const pMeta = PRIORITY_META[task.priority] || PRIORITY_META.medium;
                    return (
                      <div
                        key={task.id}
                        className="rounded-xl border border-slate-200 bg-white p-3 shadow-card"
                      >
                        <div className="flex items-start justify-between gap-2">
                          <p className="text-xs font-bold leading-snug text-navy-900">
                            {task.title}
                          </p>
                          <button
                            type="button"
                            onClick={() => onDeleteTask(task)}
                            className="shrink-0 text-slate-400 hover:text-rose-600"
                            aria-label={`Delete task ${task.title}`}
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        </div>

                        {!fixedProjectId && task.project_name && (
                          <Link
                            to={`/projects/${task.project_id}`}
                            className="mt-1 inline-block text-[11px] font-semibold text-brand-700 hover:underline"
                          >
                            {task.project_name}
                          </Link>
                        )}

                        {task.milestone_title && (
                          <p className="mt-1 text-[11px] text-slate-500">
                            Milestone: {task.milestone_title}
                          </p>
                        )}

                        {task.origin_type && (
                          <p className="mt-1.5 rounded bg-zinc-50 px-1.5 py-0.5 text-[10px] text-zinc-500" title={task.origin_quote || task.why_created || ""}>
                            Source: <span className="font-medium capitalize">{task.origin_type.replace(/_/g, " ")}</span>
                            {task.origin_speaker ? ` · ${task.origin_speaker}` : ""}
                          </p>
                        )}

                        <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
                          <span
                            className={`rounded-full border px-2 py-0.5 text-[10px] font-semibold ${pMeta.classes}`}
                          >
                            {pMeta.label}
                          </span>
                          {task.due_date && (
                            <span
                              className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                                task.is_overdue
                                  ? "bg-rose-50 text-rose-700"
                                  : "bg-slate-100 text-slate-600"
                              }`}
                            >
                              {task.is_overdue ? (
                                <AlertCircle className="h-3 w-3" />
                              ) : (
                                <Calendar className="h-3 w-3" />
                              )}
                              {formatDate(task.due_date)}
                            </span>
                          )}
                        </div>

                        <select
                          value={task.status}
                          onChange={(e) =>
                            onUpdateTask(task.id, { status: e.target.value })
                          }
                          className="mt-2.5 w-full rounded-lg border border-slate-200 bg-slate-50 px-2 py-1 text-[11px] font-medium text-navy-800 focus:border-brand-500 focus:outline-none"
                          aria-label={`Change status for ${task.title}`}
                        >
                          {TASK_STATUSES.map((s) => (
                            <option key={s} value={s}>
                              Move to: {TASK_STATUS_META[s].label}
                            </option>
                          ))}
                        </select>
                      </div>
                    );
                  })}
                  {colTasks.length === 0 && (
                    <p className="py-4 text-center text-[11px] text-slate-400">
                      Empty
                    </p>
                  )}
                </div>
              </div>
            );
          })}
          </div>
        </div>
      ) : (
        <div className="overflow-x-auto rounded-2xl border border-slate-200 bg-white">
          <table className="w-full min-w-[680px] text-left text-sm">
            <thead>
              <tr className="border-b border-slate-100 text-xs font-semibold uppercase tracking-wide text-slate-400">
                <th className="px-4 py-3">Task</th>
                {!fixedProjectId && <th className="px-4 py-3">Project</th>}
                <th className="px-4 py-3">Priority</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Due</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {filtered.map((task) => {
                const pMeta = PRIORITY_META[task.priority] || PRIORITY_META.medium;
                return (
                  <tr key={task.id} className="hover:bg-slate-50/70">
                    <td className="px-4 py-3">
                      <p className="font-semibold text-navy-900">{task.title}</p>
                      {task.milestone_title && (
                        <p className="text-xs text-slate-500">
                          {task.milestone_title}
                        </p>
                      )}
                    </td>
                    {!fixedProjectId && (
                      <td className="px-4 py-3 text-xs">
                        <Link
                          to={`/projects/${task.project_id}`}
                          className="font-semibold text-brand-700 hover:underline"
                        >
                          {task.project_name}
                        </Link>
                      </td>
                    )}
                    <td className="px-4 py-3">
                      <span
                        className={`rounded-full border px-2 py-0.5 text-xs font-semibold ${pMeta.classes}`}
                      >
                        {pMeta.label}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <select
                        value={task.status}
                        onChange={(e) =>
                          onUpdateTask(task.id, { status: e.target.value })
                        }
                        className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-semibold text-navy-800"
                      >
                        {TASK_STATUSES.map((s) => (
                          <option key={s} value={s}>
                            {TASK_STATUS_META[s].label}
                          </option>
                        ))}
                      </select>
                    </td>
                    <td className="px-4 py-3 text-xs">
                      {task.due_date ? (
                        <span
                          className={
                            task.is_overdue
                              ? "font-bold text-rose-600"
                              : "text-slate-600"
                          }
                        >
                          {formatDate(task.due_date)}
                          {task.is_overdue ? " (Overdue)" : ""}
                        </span>
                      ) : (
                        <span className="text-slate-400">—</span>
                      )}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <button
                        type="button"
                        onClick={() => onDeleteTask(task)}
                        className="rounded-lg p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                        aria-label={`Delete task ${task.title}`}
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
