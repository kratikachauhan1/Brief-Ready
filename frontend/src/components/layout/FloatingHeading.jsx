import { Menu } from "lucide-react";

export default function FloatingHeading({ title, subtitle, onOpenMobileMenu }) {
  return (
    <div className="flex items-start gap-2.5">
      {/* Mobile / tablet sidebar trigger */}
      <button
        type="button"
        onClick={onOpenMobileMenu}
        aria-label="Open navigation menu"
        className="floating-pill inline-flex h-10 w-10 shrink-0 items-center justify-center text-zinc-700 hover:bg-surface-raised hover:text-navy-900 lg:hidden"
      >
        <Menu className="h-[18px] w-[18px]" />
      </button>

      {/* Lightweight, fit-content floating heading pill */}
      <div className="floating-pill w-fit max-w-full px-4 py-2">
        <h1 className="text-[15px] font-semibold leading-tight tracking-tight text-navy-900">
          {title}
        </h1>
        {subtitle && (
          <p className="mt-0.5 text-[11.5px] leading-snug text-zinc-500">
            {subtitle}
          </p>
        )}
      </div>
    </div>
  );
}
