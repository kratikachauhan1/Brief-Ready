import { Link } from "react-router-dom";
import { Menu, Plus } from "lucide-react";

export default function TopBar({
  title,
  subtitle,
  onOpenMenu,
  health,
  healthLoading,
}) {
  const isConnected = health?.status === "ok" && health?.database === "connected";

  return (
    <header className="sticky top-0 z-20 flex h-14 shrink-0 items-center justify-between gap-4 border-b border-zinc-200 bg-surface/95 px-4 backdrop-blur-sm sm:px-6 lg:px-8">
      <div className="flex min-w-0 items-center gap-3">
        <button
          type="button"
          onClick={onOpenMenu}
          className="rounded-md border border-zinc-200 p-1.5 text-zinc-700 hover:bg-zinc-50 lg:hidden"
          aria-label="Open navigation menu"
        >
          <Menu className="h-4 w-4" />
        </button>
        <div className="flex min-w-0 items-baseline gap-2.5">
          <h1 className="truncate text-[15px] font-semibold tracking-tight text-navy-900">
            {title}
          </h1>
          {subtitle && (
            <p className="hidden truncate text-xs text-zinc-400 md:block">
              {subtitle}
            </p>
          )}
        </div>
      </div>

      <div className="flex shrink-0 items-center gap-2.5">
        <Link
          to="/settings"
          title="View backend and database status in Settings"
          className="inline-flex items-center gap-1.5 rounded-md border border-zinc-200 bg-zinc-50 px-2.5 py-1 text-xs font-medium text-zinc-600 transition-colors hover:bg-zinc-100"
        >
          <span
            className={`h-1.5 w-1.5 rounded-full ${
              healthLoading
                ? "bg-zinc-400"
                : isConnected
                ? "bg-emerald-500"
                : "bg-rose-500"
            }`}
          />
          <span className="hidden sm:inline">
            {healthLoading ? "Checking" : isConnected ? "Local API" : "Offline"}
          </span>
        </Link>

        <Link to="/projects/new" className="btn-primary px-3 py-1.5 text-xs">
          <Plus className="h-3.5 w-3.5" />
          <span className="hidden sm:inline">New Project</span>
        </Link>
      </div>
    </header>
  );
}
