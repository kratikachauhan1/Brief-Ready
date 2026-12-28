export const PROJECTS_UPDATED_EVENT = "briefready:projects-updated";

export function notifyProjectsUpdated() {
  if (typeof window !== "undefined") {
    window.dispatchEvent(new CustomEvent(PROJECTS_UPDATED_EVENT));
  }
}
