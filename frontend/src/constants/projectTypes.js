export const PROJECT_TYPES = [
  "Web Application",
  "Mobile App",
  "SaaS Platform",
  "AI / Data Product",
  "E-commerce",
  "API / Backend Service",
  "Internal Tool",
  "UI/UX Redesign",
  "Other",
];

export const SOURCE_TYPES = [
  { value: "manual_conversation", label: "Manual Conversation" },
  { value: "meeting_notes", label: "Meeting Notes" },
  { value: "email_thread", label: "Email Thread" },
  { value: "slack_chat", label: "Slack / Chat Log" },
  { value: "discovery_call", label: "Discovery Call Notes" },
];

export const PROJECT_STATUS_META = {
  draft: {
    label: "Draft",
    classes: "bg-slate-100 text-slate-700 border-slate-200",
  },
  source_added: {
    label: "Source Saved",
    classes: "bg-brand-50 text-brand-700 border-brand-200",
  },
  in_review: {
    label: "In Review",
    classes: "bg-amber-50 text-amber-700 border-amber-200",
  },
  approved: {
    label: "Approved",
    classes: "bg-emerald-50 text-emerald-700 border-emerald-200",
  },
};

export function getSourceTypeLabel(value) {
  return (
    SOURCE_TYPES.find((item) => item.value === value)?.label ||
    value.replace(/_/g, " ")
  );
}
