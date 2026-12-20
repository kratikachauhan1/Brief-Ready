export default function StatCard({
  label,
  value,
  hint,
  icon: Icon,
  accent = "purple",
  loading = false,
}) {
  const accentStyles = {
    navy: "bg-navy-900/5 text-navy-900 border-navy-900/10",
    purple: "bg-brand-50 text-brand-700 border-brand-100",
    amber: "bg-amber-50 text-amber-700 border-amber-100",
    rose: "bg-rose-50 text-rose-700 border-rose-100",
  };

  return (
    <div className="surface-card p-5 transition-shadow hover:shadow-card-hover">
      <div className="flex items-start justify-between gap-4">
        <div className="min-w-0">
          <p className="text-sm font-medium text-slate-500">{label}</p>
          <p className="mt-2 text-3xl font-bold tracking-tight text-navy-900">
            {loading ? "—" : value}
          </p>
        </div>
        <div
          className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border ${
            accentStyles[accent] || accentStyles.purple
          }`}
        >
          <Icon className="h-5 w-5" />
        </div>
      </div>
      {hint && <p className="mt-3 text-xs text-slate-500">{hint}</p>}
    </div>
  );
}
