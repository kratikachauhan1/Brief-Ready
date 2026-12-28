import { Snowflake } from "lucide-react";

export default function SnowToggle({ enabled, onToggle }) {
  const label = enabled ? "Disable snowfall" : "Enable snowfall";

  return (
    <button
      type="button"
      onClick={onToggle}
      aria-label={label}
      aria-pressed={enabled}
      className={`floating-pill group relative inline-flex h-10 w-10 items-center justify-center transition-all duration-200 hover:-translate-y-0.5 hover:border-zinc-300 hover:bg-surface-raised hover:shadow-card-hover focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-400/40 ${
        enabled
          ? "border-brand-300/80 bg-surface-raised text-brand-700"
          : "text-zinc-600 hover:text-navy-900"
      }`}
    >
      <Snowflake
        className={`h-[17px] w-[17px] transition-transform duration-500 ${
          enabled ? "rotate-90 text-brand-600" : "rotate-0"
        }`}
        strokeWidth={enabled ? 2 : 1.75}
      />
      <span
        role="tooltip"
        className="pointer-events-none absolute right-0 top-12 z-40 whitespace-nowrap rounded-lg border border-zinc-200 bg-surface-raised px-2.5 py-1.5 text-[11.5px] font-medium text-navy-900 opacity-0 shadow-floating -translate-y-1 transition-all duration-200 group-hover:translate-y-0 group-hover:opacity-100 group-focus-visible:translate-y-0 group-focus-visible:opacity-100"
      >
        {label}
      </span>
    </button>
  );
}
