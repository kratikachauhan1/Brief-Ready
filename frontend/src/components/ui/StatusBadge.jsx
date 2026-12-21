import { PROJECT_STATUS_META } from "../../constants/projectTypes";

export default function StatusBadge({ status }) {
  const meta = PROJECT_STATUS_META[status] || {
    label: status ? status.replace(/_/g, " ") : "Unknown",
    classes: "bg-zinc-100 text-zinc-700 border-zinc-200",
  };

  return (
    <span
      className={`inline-flex items-center rounded-md border px-2 py-0.5 text-[11px] font-medium capitalize ${meta.classes}`}
    >
      {meta.label}
    </span>
  );
}
