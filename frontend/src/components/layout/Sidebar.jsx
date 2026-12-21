import { NavLink } from "react-router-dom";
import {
  CalendarClock,
  CheckSquare,
  FileText,
  FolderKanban,
  HelpCircle,
  LayoutGrid,
  MessageSquareText,
  Settings,
  Users,
  Video,
  X,
} from "lucide-react";

const WORKSPACE_ITEMS = [
  { to: "/overview", label: "Overview", icon: LayoutGrid, end: true },
  { to: "/clients", label: "Clients", icon: Users },
  { to: "/projects", label: "Projects", icon: FolderKanban },
  { to: "/tasks", label: "Tasks", icon: CheckSquare },
  { to: "/meetings", label: "Meetings", icon: CalendarClock },
];

const TOOL_ITEMS = [
  { to: "/conversations/new", label: "Transcript Input", icon: MessageSquareText },
  { to: "/integrations/google-meet", label: "Google Meet", icon: Video },
];

const FOOTER_ITEMS = [
  { to: "/help/extension", label: "Extension Setup", icon: HelpCircle },
  { to: "/settings", label: "Settings", icon: Settings },
];

function NavItem({ to, label, icon: Icon, end, onClose }) {
  return (
    <NavLink
      to={to}
      end={end}
      onClick={onClose}
      className={({ isActive }) =>
        `group flex items-center gap-2.5 rounded-md px-2.5 py-1.5 text-[13px] font-medium transition-colors ${
          isActive
            ? "bg-zinc-200/70 text-navy-900"
            : "text-zinc-600 hover:bg-zinc-100 hover:text-navy-900"
        }`
      }
    >
      {({ isActive }) => (
        <>
          <Icon
            className={`h-4 w-4 shrink-0 ${
              isActive ? "text-navy-900" : "text-zinc-400 group-hover:text-zinc-600"
            }`}
          />
          <span className="truncate">{label}</span>
        </>
      )}
    </NavLink>
  );
}

export default function Sidebar({ open, onClose }) {
  return (
    <>
      {open && (
        <div
          className="fixed inset-0 z-30 bg-zinc-900/25 lg:hidden"
          onClick={onClose}
          aria-hidden="true"
        />
      )}

      <aside
        className={`fixed inset-y-0 left-0 z-40 flex w-56 flex-col border-r border-zinc-200 bg-sidebar transition-transform duration-200 ease-out lg:static lg:translate-x-0 ${
          open ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="flex h-14 items-center justify-between border-b border-zinc-200/80 px-4">
          <NavLink
            to="/"
            onClick={onClose}
            title="Go to BriefReady Home Page"
            className="flex items-center gap-2 focus:outline-none"
          >
            <div className="flex h-6 w-6 items-center justify-center rounded-md bg-navy-900 text-[#f4f5f7]">
              <FileText className="h-3.5 w-3.5" />
            </div>
            <span className="text-[14px] font-semibold tracking-tight text-navy-900">
              BriefReady
            </span>
          </NavLink>

          <button
            type="button"
            onClick={onClose}
            className="rounded-md p-1 text-zinc-400 hover:bg-zinc-100 hover:text-zinc-700 lg:hidden"
            aria-label="Close navigation menu"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <nav className="flex-1 space-y-5 overflow-y-auto px-2.5 py-4">
          <div>
            <p className="mb-1.5 px-2.5 text-[11px] font-medium uppercase tracking-wider text-zinc-400">
              Workspace
            </p>
            <div className="space-y-0.5">
              {WORKSPACE_ITEMS.map((item) => (
                <NavItem key={item.to} {...item} onClose={onClose} />
              ))}
            </div>
          </div>

          <div>
            <p className="mb-1.5 px-2.5 text-[11px] font-medium uppercase tracking-wider text-zinc-400">
              Capture
            </p>
            <div className="space-y-0.5">
              {TOOL_ITEMS.map((item) => (
                <NavItem key={item.to} {...item} onClose={onClose} />
              ))}
            </div>
          </div>
        </nav>

        <div className="border-t border-zinc-200/80 px-2.5 py-3 space-y-0.5">
          {FOOTER_ITEMS.map((item) => (
            <NavItem key={item.to} {...item} onClose={onClose} />
          ))}
        </div>
      </aside>
    </>
  );
}
