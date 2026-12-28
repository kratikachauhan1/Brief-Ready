import { useCallback, useEffect, useRef, useState } from "react";
import { NavLink, useLocation } from "react-router-dom";
import {
  CheckSquare,
  ChevronDown,
  Chrome,
  FolderKanban,
  Home,
  LayoutGrid,
  Menu,
  ScrollText,
  Settings,
  ShieldCheck,
  Users,
  Video,
  X,
} from "lucide-react";
import { api } from "../../api/client";
import { PROJECTS_UPDATED_EVENT } from "../../utils/events";

const PRIMARY_ITEMS = [
  { to: "/", label: "Home", icon: Home, end: true },
  { to: "/dashboard", label: "Dashboard", icon: LayoutGrid },
  { to: "/meetings", label: "Meet", icon: Video, matchPaths: ["/meet", "/meetings"] },
];

const SECONDARY_ITEMS = [
  { to: "/tasks", label: "Tasks", icon: CheckSquare },
  { to: "/clients", label: "Clients", icon: Users },
  { to: "/settings", label: "Settings", icon: Settings },
];

const BOTTOM_LINKS = [
  { to: "/terms", label: "Terms of Service", icon: ScrollText },
  { to: "/privacy", label: "Privacy Policy", icon: ShieldCheck },
];

function LabelSpan({ expanded, children, className = "" }) {
  return (
    <span
      className={`overflow-hidden whitespace-nowrap transition-[opacity,max-width,transform] duration-200 ease-[cubic-bezier(0.22,1,0.36,1)] ${
        expanded
          ? "max-w-[160px] translate-x-0 opacity-100"
          : "pointer-events-none max-w-0 -translate-x-1 opacity-0"
      } ${className}`}
    >
      {children}
    </span>
  );
}

function SidebarNavItem({
  to,
  label,
  icon: Icon,
  end,
  matchPaths,
  expanded,
  onNavigate,
}) {
  const location = useLocation();
  const customActive = matchPaths
    ? matchPaths.some((p) => location.pathname === p || location.pathname.startsWith(`${p}/`))
    : null;

  return (
    <NavLink
      to={to}
      end={end}
      title={!expanded ? label : undefined}
      onClick={onNavigate}
      className={({ isActive }) => {
        const active = customActive !== null ? customActive : isActive;
        return `group flex h-10 items-center rounded-xl px-2.5 text-[13px] font-medium transition-colors duration-150 ${
          expanded ? "gap-3 justify-start" : "gap-0 justify-center"
        } ${
          active
            ? "bg-navy-900/10 text-navy-900"
            : "text-zinc-600 hover:bg-navy-900/[0.06] hover:text-navy-900"
        }`;
      }}
    >
      {({ isActive }) => {
        const active = customActive !== null ? customActive : isActive;
        return (
          <>
            <Icon
              className={`h-[18px] w-[18px] shrink-0 transition-colors ${
                active ? "text-navy-900" : "text-zinc-500 group-hover:text-navy-900"
              }`}
              strokeWidth={active ? 2.1 : 1.75}
            />
            <LabelSpan expanded={expanded}>{label}</LabelSpan>
          </>
        );
      }}
    </NavLink>
  );
}

export default function Sidebar({
  pinned,
  onTogglePin,
  mobileOpen,
  onCloseMobile,
}) {
  const location = useLocation();
  const [hovered, setHovered] = useState(false);
  const leaveTimerRef = useRef(null);

  const [projectsOpen, setProjectsOpen] = useState(() =>
    location.pathname.startsWith("/projects/")
  );
  const [projects, setProjects] = useState([]);
  const [projectsLoading, setProjectsLoading] = useState(false);

  const loadProjects = useCallback(async () => {
    setProjectsLoading(true);
    try {
      const list = await api.listProjects();
      setProjects(Array.isArray(list) ? list : []);
    } catch {
      // Keep previous list on transient network error
    } finally {
      setProjectsLoading(false);
    }
  }, []);

  useEffect(() => {
    loadProjects();
    const handler = () => loadProjects();
    window.addEventListener(PROJECTS_UPDATED_EVENT, handler);
    return () => window.removeEventListener(PROJECTS_UPDATED_EVENT, handler);
  }, [loadProjects]);

  useEffect(() => {
    if (location.pathname.startsWith("/projects/")) {
      setProjectsOpen(true);
    }
  }, [location.pathname]);

  useEffect(() => {
    return () => {
      if (leaveTimerRef.current) clearTimeout(leaveTimerRef.current);
    };
  }, []);

  // Prevent background page scroll while mobile drawer is open
  useEffect(() => {
    if (!mobileOpen) return;
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.body.style.overflow = prevOverflow;
    };
  }, [mobileOpen]);

  const handleMouseEnter = () => {
    // Only apply hover expansion on fine-pointer desktop devices (not touchscreens)
    if (
      typeof window !== "undefined" &&
      window.matchMedia &&
      !window.matchMedia("(hover: hover) and (pointer: fine)").matches
    ) {
      return;
    }
    if (leaveTimerRef.current) {
      clearTimeout(leaveTimerRef.current);
      leaveTimerRef.current = null;
    }
    if (!pinned) {
      setHovered(true);
    }
  };

  const handleMouseLeave = () => {
    if (pinned) return;
    if (leaveTimerRef.current) clearTimeout(leaveTimerRef.current);
    leaveTimerRef.current = setTimeout(() => {
      setHovered(false);
      leaveTimerRef.current = null;
    }, 110);
  };

  const handlePinClick = () => {
    if (leaveTimerRef.current) {
      clearTimeout(leaveTimerRef.current);
      leaveTimerRef.current = null;
    }
    if (pinned) {
      // Collapsing from pinned — also clear hover so it collapses cleanly
      setHovered(false);
    }
    onTogglePin();
  };

  const isOverlayExpanded = !pinned && hovered;
  const isExpanded = pinned || hovered;
  const isProjectsIndexActive =
    location.pathname === "/projects" || location.pathname === "/projects/new";
  const isAnyProjectActive = location.pathname.startsWith("/projects");

  const renderContent = (expanded, isMobile = false) => (
    <div className="flex h-full flex-col">
      {/* Top trigger row: Hamburger icon + BriefReady wordmark */}
      <div
        className={`flex h-16 shrink-0 items-center px-3 ${
          expanded ? "justify-between" : "justify-center"
        }`}
      >
        <div className={`flex items-center overflow-hidden ${expanded ? "gap-2.5" : "gap-0"}`}>
          <button
            type="button"
            onClick={isMobile ? onCloseMobile : handlePinClick}
            title={
              isMobile
                ? "Close menu"
                : pinned
                ? "Collapse sidebar"
                : "Pin sidebar open"
            }
            aria-label={
              isMobile
                ? "Close navigation menu"
                : pinned
                ? "Collapse sidebar"
                : "Expand and pin sidebar"
            }
            aria-expanded={isMobile ? mobileOpen : isExpanded}
            className={`inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-xl transition-colors ${
              pinned && !isMobile
                ? "bg-navy-900/10 text-navy-900 hover:bg-navy-900/15"
                : "text-zinc-700 hover:bg-navy-900/[0.07] hover:text-navy-900"
            }`}
          >
            {isMobile ? (
              <X className="h-[19px] w-[19px]" strokeWidth={1.85} />
            ) : (
              <Menu className="h-[19px] w-[19px]" strokeWidth={1.85} />
            )}
          </button>

          <LabelSpan expanded={expanded}>
            <NavLink
              to="/"
              onClick={isMobile ? onCloseMobile : undefined}
              className="text-[15px] font-semibold tracking-tight text-navy-900 focus:outline-none"
            >
              BriefReady
            </NavLink>
          </LabelSpan>
        </div>
      </div>

      {/* Scrollable middle navigation */}
      <nav
        aria-label="Primary navigation"
        className="flex-1 space-y-1 overflow-y-auto overflow-x-hidden px-3 py-2"
      >
        {PRIMARY_ITEMS.map((item) => (
          <SidebarNavItem
            key={item.to}
            {...item}
            expanded={expanded}
            onNavigate={isMobile ? onCloseMobile : undefined}
          />
        ))}

        {/* Projects item with split link + expandable dropdown */}
        <div>
          <div
            className={`group flex h-10 items-center rounded-xl text-[13px] font-medium transition-colors duration-150 ${
              isProjectsIndexActive
                ? "bg-navy-900/10 text-navy-900"
                : isAnyProjectActive
                ? "bg-navy-900/[0.05] text-navy-900"
                : "text-zinc-600 hover:bg-navy-900/[0.06] hover:text-navy-900"
            }`}
          >
            <NavLink
              to="/projects"
              title={!expanded ? "Projects" : undefined}
              onClick={isMobile ? onCloseMobile : undefined}
              className={`flex h-full min-w-0 flex-1 items-center px-2.5 focus:outline-none ${
                expanded ? "justify-start gap-3" : "justify-center gap-0"
              }`}
            >
              <FolderKanban
                className={`h-[18px] w-[18px] shrink-0 transition-colors ${
                  isAnyProjectActive
                    ? "text-navy-900"
                    : "text-zinc-500 group-hover:text-navy-900"
                }`}
                strokeWidth={isAnyProjectActive ? 2.1 : 1.75}
              />
              <LabelSpan expanded={expanded}>Projects</LabelSpan>
            </NavLink>

            {expanded && (
              <button
                type="button"
                onClick={(e) => {
                  e.stopPropagation();
                  setProjectsOpen((prev) => !prev);
                }}
                aria-label={projectsOpen ? "Collapse projects list" : "Expand projects list"}
                aria-expanded={projectsOpen}
                className="mr-1 inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-lg text-zinc-500 hover:bg-navy-900/10 hover:text-navy-900"
              >
                <ChevronDown
                  className={`h-3.5 w-3.5 transition-transform duration-200 ${
                    projectsOpen ? "rotate-180" : "rotate-0"
                  }`}
                />
              </button>
            )}
          </div>

          {/* Expandable project list */}
          <div
            className={`grid transition-[grid-template-rows,opacity] duration-200 ease-[cubic-bezier(0.22,1,0.36,1)] ${
              expanded && projectsOpen
                ? "grid-rows-[1fr] opacity-100"
                : "pointer-events-none grid-rows-[0fr] opacity-0"
            }`}
          >
            <div className="overflow-hidden">
              <div className="ml-[21px] mt-1 space-y-0.5 border-l border-zinc-300/80 pl-3">
                {projectsLoading && projects.length === 0 ? (
                  <p className="px-2 py-1.5 text-[11px] text-zinc-400">Loading…</p>
                ) : projects.length === 0 ? (
                  <p className="px-2 py-1.5 text-[11px] text-zinc-400">No projects yet</p>
                ) : (
                  projects.map((proj) => (
                    <NavLink
                      key={proj.id}
                      to={`/projects/${proj.id}`}
                      onClick={isMobile ? onCloseMobile : undefined}
                      className={({ isActive }) =>
                        `flex items-center rounded-lg px-2 py-1.5 text-[12px] transition-colors ${
                          isActive
                            ? "bg-navy-900/10 font-medium text-navy-900"
                            : "text-zinc-500 hover:bg-navy-900/[0.05] hover:text-navy-900"
                        }`
                      }
                    >
                      <span className="truncate">{proj.name}</span>
                    </NavLink>
                  ))
                )}
              </div>
            </div>
          </div>
        </div>

        <div className="my-2 border-t border-zinc-200/70" />

        {SECONDARY_ITEMS.map((item) => (
          <SidebarNavItem
            key={item.to}
            {...item}
            expanded={expanded}
            onNavigate={isMobile ? onCloseMobile : undefined}
          />
        ))}
      </nav>

      {/* Bottom utility section */}
      <div className="shrink-0 space-y-1 border-t border-zinc-200/80 px-3 py-3">
        <NavLink
          to="/help/extension"
          title={!expanded ? "Get Extension" : undefined}
          onClick={isMobile ? onCloseMobile : undefined}
          className={({ isActive }) =>
            `group flex h-10 items-center rounded-xl border px-2.5 text-[12px] font-semibold tracking-wide transition-all duration-150 ${
              expanded ? "justify-start gap-2.5" : "justify-center gap-0"
            } ${
              isActive
                ? "border-navy-900/20 bg-navy-900 text-[#f8f4ec] dark:text-[#181613]"
                : "border-zinc-300/80 bg-surface-raised/80 text-navy-900 hover:border-zinc-300 hover:bg-surface-raised"
            }`
          }
        >
          <Chrome className="h-[17px] w-[17px] shrink-0" strokeWidth={1.85} />
          <LabelSpan expanded={expanded} className="uppercase tracking-[0.04em]">
            Get Extension
          </LabelSpan>
        </NavLink>

        <div className="pt-1 space-y-0.5">
          {BOTTOM_LINKS.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                title={!expanded ? item.label : undefined}
                onClick={isMobile ? onCloseMobile : undefined}
                className={({ isActive }) =>
                  `group flex h-8 items-center rounded-lg px-2.5 text-[11.5px] font-medium transition-colors ${
                    expanded ? "justify-start gap-2.5" : "justify-center gap-0"
                  } ${
                    isActive
                      ? "bg-navy-900/10 text-navy-900"
                      : "text-zinc-500 hover:bg-navy-900/[0.05] hover:text-navy-900"
                  }`
                }
              >
                <Icon className="h-3.5 w-3.5 shrink-0" strokeWidth={1.75} />
                <LabelSpan expanded={expanded}>{item.label}</LabelSpan>
              </NavLink>
            );
          })}
        </div>
      </div>
    </div>
  );

  return (
    <>
      {/* Desktop fixed rail / floating overlay / pinned panel */}
      <aside
        onMouseEnter={handleMouseEnter}
        onMouseLeave={handleMouseLeave}
        style={{ width: isExpanded ? 252 : 64 }}
        className={`fixed inset-y-0 left-0 z-40 hidden border-r bg-sidebar shadow-panel transition-[width,box-shadow,border-radius,border-color,background-color] duration-[240ms] ease-[cubic-bezier(0.22,1,0.36,1)] lg:flex lg:flex-col ${
          isOverlayExpanded
            ? "rounded-r-2xl border-zinc-300/80"
            : "rounded-none border-zinc-200/80"
        }`}
      >
        {renderContent(isExpanded, false)}
      </aside>

      {/* Mobile / tablet backdrop */}
      {mobileOpen && (
        <div
          className="fixed inset-0 z-40 bg-zinc-950/35 backdrop-blur-[1px] transition-opacity lg:hidden"
          onClick={onCloseMobile}
          aria-hidden="true"
        />
      )}

      {/* Mobile / tablet slide-in drawer */}
      <aside
        aria-hidden={!mobileOpen}
        className={`fixed inset-y-0 left-0 z-50 flex w-[min(280px,84vw)] flex-col rounded-r-2xl border-r border-zinc-200 bg-sidebar shadow-panel transition-transform duration-[240ms] ease-[cubic-bezier(0.22,1,0.36,1)] lg:hidden ${
          mobileOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        {renderContent(true, true)}
      </aside>
    </>
  );
}
