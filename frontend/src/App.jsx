import { useCallback, useEffect, useState } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import { api } from "./api/client";
import FloatingHeading from "./components/layout/FloatingHeading";
import Sidebar from "./components/layout/Sidebar";
import ThemeToggle from "./components/layout/ThemeToggle";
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
import TermsPage from "./pages/TermsPage";

const PAGE_META = [
  {
    match: (path) => path === "/",
    title: "Home",
    subtitle: "Your workspace for conversations, recordings and client intelligence.",
  },
  {
    match: (path) => path === "/dashboard" || path === "/overview",
    title: "Dashboard",
    subtitle: "A clear overview of your projects, tasks and upcoming commitments.",
  },
  {
    match: (path) => path === "/meet" || path === "/meetings",
    title: "Meet",
    subtitle: "Create or join meetings and capture important conversations.",
  },
  {
    match: (path) => path.startsWith("/meetings/"),
    title: "Meeting",
    subtitle: "Recording upload, transcript, AI analysis, and approval queue.",
  },
  {
    match: (path) => path === "/projects",
    title: "Projects",
    subtitle: "Track active client engagements, priorities, and target dates.",
  },
  {
    match: (path) => path === "/projects/new",
    title: "New Project",
    subtitle: "Create a project linked to a client.",
  },
  {
    match: (path) => path.startsWith("/projects/"),
    title: "Project",
    subtitle: "Requirements, client questions, checklist, brief, and delivery.",
  },
  {
    match: (path) => path === "/tasks",
    title: "Tasks",
    subtitle: "Action items across all client projects.",
  },
  {
    match: (path) => path === "/clients",
    title: "Clients",
    subtitle: "Client profiles, contacts, projects, and feedback.",
  },
  {
    match: (path) => path.startsWith("/clients/"),
    title: "Client",
    subtitle: "Associated projects, feedback, links, and activity.",
  },
  {
    match: (path) => path === "/conversations/new",
    title: "Import",
    subtitle: "Save notes, emails, audio recordings, or WhatsApp chats to a project.",
  },
  {
    match: (path) => path === "/integrations/google-meet",
    title: "Google Meet",
    subtitle: "Connect Google Calendar and import meeting transcripts.",
  },
  {
    match: (path) => path === "/help/extension" || path === "/extension",
    title: "Get Extension",
    subtitle: "Download, install, connect, and troubleshoot the Chrome extension.",
  },
  {
    match: (path) => path === "/terms",
    title: "Terms of Service",
    subtitle: "Workspace usage, consent, and data ownership guidelines.",
  },
  {
    match: (path) => path === "/privacy",
    title: "Privacy Policy",
    subtitle: "Audio handling, local storage, API processing, and OAuth disclosures.",
  },
  {
    match: (path) => path === "/settings",
    title: "Settings",
    subtitle: "Workspace health, Groq Whisper status, and data export.",
  },
];

export default function App() {
  const location = useLocation();
  const [sidebarPinned, setSidebarPinned] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [health, setHealth] = useState(null);

  const checkHealth = useCallback(async () => {
    try {
      const data = await api.getHealth();
      setHealth(data);
      return data;
    } catch (err) {
      setHealth(null);
      throw err;
    }
  }, []);

  useEffect(() => {
    checkHealth().catch(() => {});
  }, [checkHealth]);

  // Close mobile drawer on route change
  useEffect(() => {
    setMobileMenuOpen(false);
  }, [location.pathname]);

  const currentMeta =
    PAGE_META.find((item) => item.match(location.pathname)) || PAGE_META[0];
  const isHomeRoute = location.pathname === "/";

  return (
    <div className="flex min-h-screen bg-canvas text-navy-900">
      <Sidebar
        pinned={sidebarPinned}
        onTogglePin={() => setSidebarPinned((prev) => !prev)}
        mobileOpen={mobileMenuOpen}
        onCloseMobile={() => setMobileMenuOpen(false)}
      />

      {/* Main working area: shifts smoothly ONLY when sidebar is pinned open */}
      <div
        className={`flex min-h-screen min-w-0 flex-1 flex-col transition-[padding-left] duration-[240ms] ease-[cubic-bezier(0.22,1,0.36,1)] ${
          sidebarPinned ? "lg:pl-[252px]" : "lg:pl-[64px]"
        }`}
      >
        {/* Top floating elements row (NO full-width top navigation bar) */}
        <div className="pointer-events-none flex items-start justify-between gap-4 px-4 pt-4 sm:px-6 sm:pt-5 lg:px-8">
          <div className="pointer-events-auto min-w-0">
            <FloatingHeading
              title={currentMeta.title}
              subtitle={currentMeta.subtitle}
              onOpenMobileMenu={() => setMobileMenuOpen(true)}
            />
          </div>
          <div className="pointer-events-auto shrink-0">
            <ThemeToggle />
          </div>
        </div>

        {/* Independent scrollable page content area */}
        <main
          key={location.pathname}
          className={`animate-fade-up mx-auto flex w-full max-w-6xl flex-1 flex-col px-4 pb-8 pt-5 sm:px-6 lg:px-8 ${
            isHomeRoute ? "justify-center" : ""
          }`}
        >
          <Routes>
            <Route path="/" element={<HomePage />} />
            <Route path="/dashboard" element={<DashboardPage health={health} />} />
            <Route path="/overview" element={<Navigate to="/dashboard" replace />} />
            <Route path="/meet" element={<MeetingsPage />} />
            <Route path="/meetings" element={<MeetingsPage />} />
            <Route path="/meetings/:meetingId" element={<MeetingDetailPage />} />
            <Route path="/clients" element={<ClientsPage />} />
            <Route path="/clients/:clientId" element={<ClientDetailPage />} />
            <Route path="/projects" element={<ProjectsPage />} />
            <Route path="/projects/new" element={<CreateProjectPage />} />
            <Route path="/projects/:projectId" element={<ProjectDetailPage />} />
            <Route path="/tasks" element={<TasksPage />} />
            <Route path="/conversations/new" element={<ConversationInputPage />} />
            <Route path="/integrations/google-meet" element={<GoogleMeetPage />} />
            <Route path="/help/extension" element={<ExtensionGuidePage />} />
            <Route path="/extension" element={<Navigate to="/help/extension" replace />} />
            <Route path="/terms" element={<TermsPage />} />
            <Route path="/privacy" element={<PrivacyPolicyPage />} />
            <Route path="/history" element={<Navigate to="/projects" replace />} />
            <Route
              path="/settings"
              element={<SettingsPage health={health} onRefreshHealth={checkHealth} />}
            />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </main>
      </div>
    </div>
  );
}
