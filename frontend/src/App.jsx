import { useCallback, useEffect, useState } from "react";
import { Link, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { api } from "./api/client";
import FloatingHeading from "./components/layout/FloatingHeading";
import Sidebar from "./components/layout/Sidebar";
import SnowToggle from "./components/layout/SnowToggle";
import ThemeToggle from "./components/layout/ThemeToggle";
import WinterSnowOverlay from "./components/winter/WinterSnowOverlay";
import ClientDetailPage from "./pages/ClientDetailPage";
import ClientsPage from "./pages/ClientsPage";
import CreateProjectPage from "./pages/CreateProjectPage";
import DashboardPage from "./pages/DashboardPage";
import ExtensionGuidePage from "./pages/ExtensionGuidePage";
import HomePage from "./pages/HomePage";
import HowItWorksPage from "./pages/HowItWorksPage";
import MeetingDetailPage from "./pages/MeetingDetailPage";
import MeetingsPage from "./pages/MeetingsPage";
import PrivacyPolicyPage from "./pages/PrivacyPolicyPage";
import ProjectDetailPage from "./pages/ProjectDetailPage";
import ProjectsPage from "./pages/ProjectsPage";
import SettingsPage from "./pages/SettingsPage";
import TasksPage from "./pages/TasksPage";
import TermsPage from "./pages/TermsPage";

const PAGE_META = [
  { match: (path) => path === "/", title: "Home" },
  { match: (path) => path === "/dashboard" || path === "/overview", title: "Dashboard" },
  { match: (path) => path === "/meet" || path === "/meetings", title: "Meet" },
  { match: (path) => path.startsWith("/meetings/"), title: "Meeting" },
  { match: (path) => path === "/projects", title: "Projects" },
  { match: (path) => path === "/projects/new", title: "New Project" },
  { match: (path) => path.startsWith("/projects/"), title: "Project" },
  { match: (path) => path === "/tasks", title: "Tasks" },
  { match: (path) => path === "/clients", title: "Clients" },
  { match: (path) => path.startsWith("/clients/"), title: "Client" },
  { match: (path) => path === "/help/extension" || path === "/extension", title: "Get Extension" },
  { match: (path) => path === "/how-it-works", title: "How BriefReady Works" },
  { match: (path) => path === "/terms", title: "Terms of Service" },
  { match: (path) => path === "/privacy", title: "Privacy Policy" },
  { match: (path) => path === "/settings", title: "Settings" },
];

// Preserves OAuth query params (?connected=1 / ?oauth_error=...) when redirecting old callback route
function RedirectPreserveSearch({ to }) {
  const location = useLocation();
  return <Navigate to={{ pathname: to, search: location.search }} replace />;
}

const SNOW_SESSION_KEY = "briefready_snow_enabled";

function readInitialSnow() {
  try {
    const saved = window.sessionStorage.getItem(SNOW_SESSION_KEY);
    // Default ON for every visitor; only OFF if explicitly toggled off in this session
    return saved === "0" ? false : true;
  } catch {
    return true;
  }
}

export default function App() {
  const location = useLocation();
  const [sidebarPinned, setSidebarPinned] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [health, setHealth] = useState(null);
  const [snowEnabled, setSnowEnabled] = useState(readInitialSnow);

  const toggleSnow = useCallback(() => {
    setSnowEnabled((prev) => {
      const next = !prev;
      try {
        window.sessionStorage.setItem(SNOW_SESSION_KEY, next ? "1" : "0");
      } catch {}
      return next;
    });
  }, []);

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

  useEffect(() => {
    setMobileMenuOpen(false);
  }, [location.pathname]);

  const currentMeta =
    PAGE_META.find((item) => item.match(location.pathname)) || PAGE_META[0];
  const isHomeRoute = location.pathname === "/";
  const isDashboardRoute =
    location.pathname === "/dashboard" || location.pathname === "/overview";
  const showWinter = isHomeRoute && snowEnabled;

  return (
    <div className="flex min-h-screen w-full overflow-x-hidden bg-canvas text-navy-900">
      {/* Winter snowfall canvas ONLY on Home when enabled — sits behind interactive UI */}
      {showWinter && <WinterSnowOverlay active={showWinter} />}

      <Sidebar
        pinned={sidebarPinned}
        onTogglePin={() => setSidebarPinned((prev) => !prev)}
        mobileOpen={mobileMenuOpen}
        onCloseMobile={() => setMobileMenuOpen(false)}
      />

      {/* Main working area: shifts smoothly ONLY when desktop sidebar is pinned open */}
      <div
        className={`flex min-h-screen min-w-0 flex-1 flex-col transition-[padding-left] duration-[240ms] ease-[cubic-bezier(0.22,1,0.36,1)] ${
          sidebarPinned ? "lg:pl-[252px]" : "lg:pl-[64px]"
        }`}
      >
        {/* Top floating elements row (NO top navigation bar, heading only) */}
        <div className="pointer-events-none relative z-30 flex items-center justify-between gap-3 px-3.5 pt-3.5 sm:px-6 sm:pt-5 lg:px-8">
          <div className="pointer-events-auto min-w-0">
            <FloatingHeading
              title={currentMeta.title}
              onOpenMobileMenu={() => setMobileMenuOpen(true)}
            />
          </div>
          <div className="pointer-events-auto flex shrink-0 items-center gap-2.5">
            {isHomeRoute && (
              <SnowToggle enabled={snowEnabled} onToggle={toggleSnow} />
            )}
            <ThemeToggle />
          </div>
        </div>

        {/* Main scrollable page workspace */}
        <main
          key={location.pathname}
          className={`animate-fade-up relative z-20 mx-auto flex w-full flex-1 flex-col px-3.5 pb-6 pt-4 sm:px-6 sm:pt-5 lg:px-8 ${
            isDashboardRoute ? "max-w-none" : "max-w-6xl"
          } ${isHomeRoute ? "justify-center" : ""}`}
        >
          <Routes>
            <Route path="/" element={<HomePage snowEnabled={showWinter} />} />
            <Route path="/dashboard" element={<DashboardPage />} />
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
            {/* Obsolete routes cleanly redirected */}
            <Route path="/conversations/new" element={<Navigate to="/" replace />} />
            <Route
              path="/integrations/google-meet"
              element={<RedirectPreserveSearch to="/meetings" />}
            />
            <Route path="/help/extension" element={<ExtensionGuidePage />} />
            <Route path="/extension" element={<Navigate to="/help/extension" replace />} />
            <Route path="/how-it-works" element={<HowItWorksPage />} />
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

      {/* Fixed to the TRUE viewport extreme bottom-right (outside transformed <main>) */}
      {isHomeRoute && (
        <Link
          to="/how-it-works"
          aria-label="How BriefReady Works"
          className="floating-pill group fixed bottom-6 right-7 z-30 inline-flex h-10 w-10 items-center justify-center rounded-full text-sm font-semibold text-zinc-700 transition-all duration-200 hover:-translate-y-0.5 hover:border-zinc-300 hover:bg-surface-raised hover:text-navy-900 hover:shadow-card-hover focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-400/50 sm:bottom-7 sm:right-9"
        >
          <span aria-hidden="true">?</span>
          <span
            role="tooltip"
            className="pointer-events-none absolute right-12 whitespace-nowrap rounded-lg border border-zinc-200 bg-surface-raised px-2.5 py-1.5 text-xs font-medium text-navy-900 opacity-0 shadow-floating translate-x-1 transition-all duration-200 group-hover:translate-x-0 group-hover:opacity-100 group-focus-visible:translate-x-0 group-focus-visible:opacity-100"
          >
            How BriefReady Works
          </span>
        </Link>
      )}
    </div>
  );
}
