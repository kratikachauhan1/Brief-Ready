import { Menu } from "lucide-react";

export default function FloatingHeading({ title, onOpenMobileMenu }) {
  return (
    <div className="flex items-center gap-2.5">
      {/* Mobile / tablet drawer trigger */}
      <button
        type="button"
        onClick={onOpenMobileMenu}
        aria-label="Open navigation menu"
        className="floating-pill inline-flex h-10 w-10 shrink-0 items-center justify-center text-zinc-700 hover:bg-surface-raised hover:text-navy-900 lg:hidden"
      >
        <Menu className="h-[18px] w-[18px]" />
      </button>

      {/* Lightweight, heading-only floating pill */}
      <div className="floating-pill w-fit max-w-full px-3.5 py-2 sm:px-4">
        <h1 className="truncate text-[13px] font-semibold uppercase tracking-[0.06em] leading-none text-navy-900">
          {title}
        </h1>
      </div>
    </div>
  );
}
