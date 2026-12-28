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
import ExtensionGuidePage from "./pages/ExtensionGuidePage";
import GoogleMeetPage from "./pages/GoogleMeetPage";
import HomePage from "./pages/HomePage";
import MeetingDetailPage from "./pages/MeetingDetailPage";
import MeetingsPage from "./pages/MeetingsPage";
import PrivacyPolicyPage from "./pages/PrivacyPolicyPage";
import ProjectDetailPage from "./pages/ProjectDetailPage";
import ProjectsPage from "./pages/ProjectsPage";
import SettingsPage from "./pages/SettingsPage";
import TasksPage from "./pages/TasksPage";

const PAGE_META = [
  {
    match: (path) => path === "/overview",
    title: "Overview",
    subtitle: "Active projects, upcoming meetings, deadlines, and pending work",
  },
  {
    match: (path) => path === "/clients",
    title: "Clients",
    subtitle: "Client profiles, contacts, projects, and feedback",
  },
  {
    match: (path) => path.startsWith("/clients/"),
    title: "Client",
    subtitle: "Associated projects, feedback, links, and activity",
  },
  {
    match: (path) => path === "/projects",
    title: "Projects",
    subtitle: "Track active client engagements, priorities, and target dates",
  },
  {
    match: (path) => path === "/projects/new",
    title: "New Project",
    subtitle: "Create a project linked to a client",
  },
  {
    match: (path) => path.startsWith("/projects/"),
    title: "Project",
    subtitle: "Requirements, client questions, checklist, brief, and delivery",
  },
  {
    match: (path) => path === "/tasks",
    title: "Tasks",
    subtitle: "Action items across all client projects",
  },
  {
    match: (path) => path === "/meetings",
    title: "Meetings",
    subtitle: "Schedule Google Meet calls and manage post-meeting transcription",
  },
  {
    match: (path) => path.startsWith("/meetings/"),
    title: "Meeting",
    subtitle: "Recording upload, transcript, AI analysis, and approval queue",
  },
  {
    match: (path) => path === "/conversations/new",
    title: "Transcript Input",
    subtitle: "Save notes, emails, or transcripts to a project",
  },
  {
    match: (path) => path === "/integrations/google-meet",
    title: "Google Meet",
    subtitle: "Connect Google Calendar and import meeting transcripts",
  },
  {
    match: (path) => path === "/help/extension" || path === "/extension",
    title: "Extension Setup",
    subtitle: "Download, install, connect, and troubleshoot the Chrome extension",
  },
  {
    match: (path) => path === "/privacy",
    title: "Privacy Policy",
    subtitle: "Audio handling, local storage, Gemini analysis, and Google OAuth disclosures",
  },
  {
    match: (path) => path === "/settings",
    title: "Settings",
    subtitle: "Workspace health, Groq Whisper transcription status, and data export",
  },
];

function WorkspaceShell() {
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
    checkHealth().catch(() => {});
  }, [checkHealth]);

  const currentMeta =
    PAGE_META.find((item) => item.match(location.pathname)) || PAGE_META[0];

  return (
    <div className="flex min-h-screen bg-canvas">
      <Sidebar open={sidebarOpen} onClose={() => setSidebarOpen(false)} />

      <div className="flex min-w-0 flex-1 flex-col">
        <TopBar
          title={currentMeta.title}
          subtitle={currentMeta.subtitle}
          onOpenMenu={() => setSidebarOpen(true)}
          health={health}
          healthLoading={healthLoading}
        />

        <main key={location.pathname} className="animate-fade-up mx-auto w-full max-w-6xl flex-1 px-4 py-6 sm:px-6 lg:px-8">
          <Routes>
            <Route path="/overview" element={<DashboardPage health={health} />} />
            <Route path="/dashboard" element={<Navigate to="/overview" replace />} />
            <Route path="/clients" element={<ClientsPage />} />
            <Route path="/clients/:clientId" element={<ClientDetailPage />} />
            <Route path="/projects" element={<ProjectsPage />} />
            <Route path="/projects/new" element={<CreateProjectPage />} />
            <Route path="/projects/:projectId" element={<ProjectDetailPage />} />
            <Route path="/tasks" element={<TasksPage />} />
            <Route path="/meetings" element={<MeetingsPage />} />
            <Route path="/meetings/:meetingId" element={<MeetingDetailPage />} />
            <Route path="/conversations/new" element={<ConversationInputPage />} />
            <Route path="/integrations/google-meet" element={<GoogleMeetPage />} />
            <Route path="/help/extension" element={<ExtensionGuidePage />} />
            <Route path="/extension" element={<Navigate to="/help/extension" replace />} />
            <Route path="/privacy" element={<PrivacyPolicyPage />} />
            <Route path="/history" element={<Navigate to="/projects" replace />} />
            <Route
              path="/settings"
              element={<SettingsPage health={health} onRefreshHealth={checkHealth} />}
            />
            <Route path="*" element={<Navigate to="/overview" replace />} />
          </Routes>
        </main>
      </div>
    </div>
  );
}

export default function App() {
  return (
    <Routes>
      {/* Public Home Page: Topbar ONLY (no workspace sidebar) */}
      <Route path="/" element={<HomePage />} />
      {/* Active Workspace App: Sidebar = workspace navigation, Topbar = current page context */}
      <Route path="/*" element={<WorkspaceShell />} />
    </Routes>
  );
}
