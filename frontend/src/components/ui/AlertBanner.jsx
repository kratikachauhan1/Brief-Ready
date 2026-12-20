import { AlertCircle, CheckCircle2, Info, X } from "lucide-react";

const STYLES = {
  success: {
    container: "border-emerald-200 bg-emerald-50 text-emerald-800",
    icon: CheckCircle2,
  },
  error: {
    container: "border-rose-200 bg-rose-50 text-rose-800",
    icon: AlertCircle,
  },
  info: {
    container: "border-brand-200 bg-brand-50 text-brand-800",
    icon: Info,
  },
};

export default function AlertBanner({
  variant = "info",
  title,
  message,
  onDismiss,
}) {
  const { container, icon: Icon } = STYLES[variant] || STYLES.info;

  return (
    <div
      className={`flex items-start gap-3 rounded-xl border px-4 py-3 text-sm ${container}`}
      role={variant === "error" ? "alert" : "status"}
    >
      <Icon className="mt-0.5 h-4 w-4 shrink-0" />
      <div className="min-w-0 flex-1">
        {title && <p className="font-semibold">{title}</p>}
        {message && <p className={title ? "mt-0.5 text-xs opacity-90" : ""}>{message}</p>}
      </div>
      {onDismiss && (
        <button
          type="button"
          onClick={onDismiss}
          className="rounded-md p-0.5 opacity-70 transition-opacity hover:opacity-100"
          aria-label="Dismiss notification"
        >
          <X className="h-4 w-4" />
        </button>
      )}
    </div>
  );
}
