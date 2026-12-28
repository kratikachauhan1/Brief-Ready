// Real status groupings derived strictly from backend/app/schemas/pm.py ProjectStatusLiteral.
// Mutually exclusive — completed and cancelled projects are excluded from both.
export const ACTIVE_PROJECT_STATUSES = new Set([
  "in_progress",
  "in_review",
  "source_added",
  "approved",
]);

export const PENDING_PROJECT_STATUSES = new Set([
  "planning",
  "not_started",
  "waiting_for_client",
  "on_hold",
  "draft",
]);

export function isActiveProject(project) {
  return Boolean(project && ACTIVE_PROJECT_STATUSES.has(project.status));
}

export function isPendingProject(project) {
  return Boolean(project && PENDING_PROJECT_STATUSES.has(project.status));
}

export function getTodayIsoLocal() {
  const now = new Date();
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, "0");
  const d = String(now.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

export function buildUpcomingDeadlines(overviewMilestones = [], tasks = [], daysAhead = 21) {
  const today = getTodayIsoLocal();
  const horizonDate = new Date();
  horizonDate.setDate(horizonDate.getDate() + daysAhead);
  const horizon = `${horizonDate.getFullYear()}-${String(horizonDate.getMonth() + 1).padStart(2, "0")}-${String(horizonDate.getDate()).padStart(2, "0")}`;

  const seen = new Set();
  const items = [];

  for (const m of overviewMilestones || []) {
    if (!m?.due_date || m.status === "completed") continue;
    if (m.due_date < today || m.due_date > horizon) continue;
    const key = `milestone:${m.id}`;
    if (seen.has(key)) continue;
    seen.add(key);
    items.push({
      key,
      kind: "milestone",
      id: m.id,
      title: m.title,
      due_date: m.due_date,
      status: m.status,
      project_id: m.project_id,
      project_name: m.project_name || `Project #${m.project_id}`,
    });
  }

  for (const t of tasks || []) {
    if (!t?.due_date || t.status === "completed") continue;
    if (t.due_date < today || t.due_date > horizon) continue;
    const key = `task:${t.id}`;
    if (seen.has(key)) continue;
    seen.add(key);
    items.push({
      key,
      kind: "task",
      id: t.id,
      title: t.title,
      due_date: t.due_date,
      status: t.status,
      priority: t.priority,
      project_id: t.project_id,
      project_name: t.project_name || `Project #${t.project_id}`,
    });
  }

  items.sort((a, b) => a.due_date.localeCompare(b.due_date));
  return items;
}
