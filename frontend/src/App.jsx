import { useCallback, useEffect, useState } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import { api } from "./api/client";
import Sidebar from "./components/layout/Sidebar";
import TopBar from "./components/layout/TopBar";
import ClientDetailPage from "./pages/ClientDetailPage";
import ClientsPage from "./pages/ClientsPage";
import ConversationInputPage from "./pages/ConversationInputPage";
import CreateProjectPage from "./pages/CreateProjectPage";
import DashboardPage from "./pages/DashboardPage";
import GoogleMeetPage from "./pages/GoogleMeetPage";
import MeetingsPage from "./pages/MeetingsPage";
import ProjectDetailPage from "./pages/ProjectDetailPage";
import ProjectsPage from "./pages/ProjectsPage";
import SettingsPage from "./pages/SettingsPage";
import TasksPage from "./pages/TasksPage";

const PAGE_META = [
  {
    match: (path) => path === "/",
    title: "Dashboard Overview",
    subtitle: "Monitor saved projects and workspace readiness",
  },
  {
    match: (path) => path === "/clients",
    title: "Clients",
    subtitle: "Manage client profiles, contacts, and relationships",
  },
  {
    match: (path) => path.startsWith("/clients/"),
    title: "Client Profile",
    subtitle: "Projects, feedback, requirements, links, and activity history",
  },
  {
    match: (path) => path === "/projects",
    title: "Projects",
    subtitle: "Search, filter, and track every client project",
  },
  {
    match: (path) => path === "/projects/new",
    title: "Create New Project",
    subtitle: "Link a client, set dates and priority, and attach context",
  },
  {
    match: (path) => path.startsWith("/projects/"),
    title: "Project Workspace",
    subtitle: "Requirements, tasks, milestones, feedback, commitments, and history",
  },
  {
    match: (path) => path === "/tasks",
    title: "Tasks",
    subtitle: "Track work across all client projects with Kanban and list views",
  },
  {
    match: (path) => path === "/meetings",
    title: "Meetings",
    subtitle: "Schedule Google Meet calls linked to your clients and projects",
  },
  {
    match: (path) => path === "/conversations/new",
    title: "Conversation Input",
    subtitle: "Save transcripts, emails, and notes to a project",
  },
  {
    match: (path) => path === "/integrations/google-meet",
    title: "Google Meet & Calendar Integration",
    subtitle: "Connect Google Workspace to view Meet events and import transcripts",
  },
  {
    match: (path) => path === "/settings",
    title: "Settings",
    subtitle: "Workspace configuration, API health, and data export",
  },
];

export default function App() {
  const location = useLocation();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [health, setHealth] = useState(null);
  const [healthLoading, setHealthLoading] = useState(true);

  const checkHealth = useCallback(async () => {
    setHealthLoading(true);
    try {
      const data = await api.getHealth();
      setHealth(data);
      return data;
    } catch (err) {
      setHealth(null);
      throw err;
    } finally {
      setHealthLoading(false);
    }
  }, []);

  useEffect(() => {
    checkHealth().catch(() => {
      // TopBar and pages render the offline state cleanly.
    });
  }, [checkHealth]);

  const currentMeta =
    PAGE_META.find((item) => item.match(location.pathname)) || PAGE_META[0];

  return (
    <div className="flex min-h-screen bg-slate-50">
      <Sidebar open={sidebarOpen} onClose={() => setSidebarOpen(false)} />

      <div className="flex min-w-0 flex-1 flex-col">
        <TopBar
          title={currentMeta.title}
          subtitle={currentMeta.subtitle}
          onOpenMenu={() => setSidebarOpen(true)}
          health={health}
          healthLoading={healthLoading}
        />

        <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6 lg:px-8">
          <Routes>
            <Route path="/" element={<DashboardPage health={health} />} />
            <Route path="/clients" element={<ClientsPage />} />
            <Route path="/clients/:clientId" element={<ClientDetailPage />} />
            <Route path="/projects" element={<ProjectsPage />} />
            <Route path="/projects/new" element={<CreateProjectPage />} />
            <Route path="/projects/:projectId" element={<ProjectDetailPage />} />
            <Route path="/tasks" element={<TasksPage />} />
            <Route path="/meetings" element={<MeetingsPage />} />
            <Route
              path="/conversations/new"
              element={<ConversationInputPage />}
            />
            <Route
              path="/integrations/google-meet"
              element={<GoogleMeetPage />}
            />
            <Route path="/history" element={<Navigate to="/projects" replace />} />
            <Route
              path="/settings"
              element={
                <SettingsPage health={health} onRefreshHealth={checkHealth} />
              }
            />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </main>
      </div>
    </div>
  );
}
