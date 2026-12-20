import { PROJECT_STATUS_META } from "../../constants/projectTypes";

export default function StatusBadge({ status }) {
  const meta = PROJECT_STATUS_META[status] || {
    label: status ? status.replace(/_/g, " ") : "Unknown",
    classes: "bg-slate-100 text-slate-700 border-slate-200",
  };

  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold capitalize ${meta.classes}`}
    >
      {meta.label}
    </span>
  );
}
