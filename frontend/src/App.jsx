import { useCallback, useEffect, useState } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import { api } from "./api/client";
import Sidebar from "./components/layout/Sidebar";
import TopBar from "./components/layout/TopBar";
import ConversationInputPage from "./pages/ConversationInputPage";
import CreateProjectPage from "./pages/CreateProjectPage";
import DashboardPage from "./pages/DashboardPage";
import GoogleMeetPage from "./pages/GoogleMeetPage";
import ProjectDetailPage from "./pages/ProjectDetailPage";
import ProjectHistoryPage from "./pages/ProjectHistoryPage";
import SettingsPage from "./pages/SettingsPage";

const PAGE_META = [
  {
    match: (path) => path === "/",
    title: "Dashboard Overview",
    subtitle: "Monitor saved projects and workspace readiness",
  },
  {
    match: (path) => path === "/projects/new",
    title: "Create New Project",
    subtitle: "Register a client project and initial conversation",
  },
  {
    match: (path) => path.startsWith("/projects/"),
    title: "Project Workspace",
    subtitle: "Inspect saved client conversations and brief structure",
  },
  {
    match: (path) => path === "/conversations/new",
    title: "Manual Conversation Input",
    subtitle: "Save transcripts, emails, and notes to a project",
  },
  {
    match: (path) => path === "/integrations/google-meet",
    title: "Google Meet & Calendar Integration",
    subtitle: "Connect Google Workspace to view Meet events and import transcripts",
  },
  {
    match: (path) => path === "/history",
    title: "Project History",
    subtitle: "Search, filter, and manage saved projects",
  },
  {
    match: (path) => path === "/settings",
    title: "Settings",
    subtitle: "API health, SQLite schema, and JSON export",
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
            <Route path="/projects/new" element={<CreateProjectPage />} />
            <Route path="/projects/:projectId" element={<ProjectDetailPage />} />
            <Route
              path="/conversations/new"
              element={<ConversationInputPage />}
            />
            <Route
              path="/integrations/google-meet"
              element={<GoogleMeetPage />}
            />
            <Route path="/history" element={<ProjectHistoryPage />} />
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
