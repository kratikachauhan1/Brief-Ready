export default function StatCard({ label, value, hint, loading = false }) {
  return (
    <div className="surface-card p-4 sm:p-5">
      <p className="text-xs font-medium text-zinc-500">{label}</p>
      <p className="mt-1.5 text-2xl font-semibold tracking-tight tabular-nums text-navy-900">
        {loading ? "—" : value}
      </p>
      {hint && <p className="mt-1 text-[11.5px] text-zinc-400">{hint}</p>}
    </div>
  );
}
