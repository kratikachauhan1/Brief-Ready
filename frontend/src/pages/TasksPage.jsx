import { useCallback, useEffect, useState } from "react";
import { api } from "../api/client";
import TasksBoardPanel from "../components/pm/TasksBoardPanel";
import AlertBanner from "../components/ui/AlertBanner";

export default function TasksPage() {
  const [tasks, setTasks] = useState([]);
  const [projects, setProjects] = useState([]);
  const [projectFilter, setProjectFilter] = useState("all");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const loadData = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [taskData, projData] = await Promise.all([
        api.listTasks({ projectId: projectFilter }),
        api.listProjects(),
      ]);
      setTasks(taskData);
      setProjects(projData);
    } catch (err) {
      setError(err.message || "Failed to load tasks.");
    } finally {
      setLoading(false);
    }
  }, [projectFilter]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  async function handleCreateTask(payload) {
    setError("");
    await api.createTask(payload);
    setNotice("Task created.");
    await loadData();
  }

  async function handleUpdateTask(taskId, payload) {
    setError("");
    await api.updateTask(taskId, payload);
    await loadData();
  }

  async function handleDeleteTask(task) {
    if (!window.confirm(`Delete task "${task.title}"?`)) return;
    await api.deleteTask(task.id);
    setNotice("Task deleted.");
    await loadData();
  }

  return (
    <div className="space-y-6">
      <div className="surface-card flex flex-wrap items-center justify-between gap-3 p-5">
        <div>
          <h2 className="text-base font-bold text-navy-900">
            All Workspace Tasks ({tasks.length})
          </h2>
          <p className="text-xs text-slate-500">
            Manage tasks across every active client project.
          </p>
        </div>

        <select
          value={projectFilter}
          onChange={(e) => setProjectFilter(e.target.value)}
          className="form-input w-full py-1.5 text-xs sm:w-auto sm:min-w-[200px]"
          aria-label="Filter tasks by project"
        >
          <option value="all">All projects</option>
          {projects.map((p) => (
            <option key={p.id} value={String(p.id)}>
              {p.name}
            </option>
          ))}
        </select>
      </div>

      {error && (
        <AlertBanner variant="error" message={error} onDismiss={() => setError("")} />
      )}
      {notice && (
        <AlertBanner variant="success" message={notice} onDismiss={() => setNotice("")} />
      )}

      <div className="surface-card p-6">
        <TasksBoardPanel
          tasks={tasks}
          projects={projects}
          loading={loading}
          onCreateTask={handleCreateTask}
          onUpdateTask={handleUpdateTask}
          onDeleteTask={handleDeleteTask}
        />
      </div>
    </div>
  );
}
