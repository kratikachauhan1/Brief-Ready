export const PROJECT_TYPES = [
  "Web Application",
  "Mobile App",
  "SaaS Platform",
  "AI / Data Product",
  "E-commerce",
  "API / Backend Service",
  "Internal Tool",
  "UI/UX Redesign",
  "Branding & Design",
  "Digital Marketing",
  "Video Production",
  "Other",
];

export const SOURCE_TYPES = [
  { value: "manual_conversation", label: "Manual Conversation" },
  { value: "meeting_notes", label: "Meeting Notes" },
  { value: "email_thread", label: "Email Thread" },
  { value: "slack_chat", label: "Slack / Chat Log" },
  { value: "discovery_call", label: "Discovery Call Notes" },
];

export const SOURCE_TYPE_LABELS = {
  ...Object.fromEntries(SOURCE_TYPES.map((item) => [item.value, item.label])),
  google_meet: "Google Meet Transcript",
  manual_transcript: "Imported Transcript",
  audio_recording: "Audio Recording",
  whatsapp_chat: "WhatsApp Conversation",
};

export const PROJECT_STATUSES = [
  "planning",
  "not_started",
  "in_progress",
  "on_hold",
  "waiting_for_client",
  "in_review",
  "completed",
  "cancelled",
];

export const PROJECT_STATUS_META = {
  planning: {
    label: "Planning",
    classes: "bg-slate-100 text-slate-700 border-slate-200",
  },
  not_started: {
    label: "Not Started",
    classes: "bg-slate-100 text-slate-600 border-slate-200",
  },
  in_progress: {
    label: "In Progress",
    classes: "bg-brand-50 text-brand-700 border-brand-200",
  },
  on_hold: {
    label: "On Hold",
    classes: "bg-slate-200 text-slate-700 border-slate-300",
  },
  waiting_for_client: {
    label: "Waiting for Client",
    classes: "bg-amber-50 text-amber-800 border-amber-200",
  },
  in_review: {
    label: "In Review",
    classes: "bg-indigo-50 text-indigo-700 border-indigo-200",
  },
  completed: {
    label: "Completed",
    classes: "bg-emerald-50 text-emerald-700 border-emerald-200",
  },
  cancelled: {
    label: "Cancelled",
    classes: "bg-rose-50 text-rose-700 border-rose-200",
  },
  // Legacy brief statuses
  draft: {
    label: "Draft",
    classes: "bg-slate-100 text-slate-700 border-slate-200",
  },
  source_added: {
    label: "Source Saved",
    classes: "bg-brand-50 text-brand-700 border-brand-200",
  },
  approved: {
    label: "Approved",
    classes: "bg-emerald-50 text-emerald-700 border-emerald-200",
  },
};

export const PRIORITIES = ["low", "medium", "high", "urgent"];

export const PRIORITY_META = {
  low: { label: "Low", classes: "bg-slate-100 text-slate-600 border-slate-200" },
  medium: { label: "Medium", classes: "bg-sky-50 text-sky-700 border-sky-200" },
  high: { label: "High", classes: "bg-amber-50 text-amber-700 border-amber-200" },
  urgent: { label: "Urgent", classes: "bg-rose-50 text-rose-700 border-rose-200" },
};

export const TASK_STATUSES = [
  "not_started",
  "in_progress",
  "waiting_for_client",
  "in_review",
  "completed",
];

export const TASK_STATUS_META = {
  not_started: {
    label: "Not Started",
    classes: "bg-slate-100 text-slate-700 border-slate-200",
    headerBorder: "border-slate-300",
  },
  in_progress: {
    label: "In Progress",
    classes: "bg-brand-50 text-brand-700 border-brand-200",
    headerBorder: "border-brand-500",
  },
  waiting_for_client: {
    label: "Waiting for Client",
    classes: "bg-amber-50 text-amber-800 border-amber-200",
    headerBorder: "border-amber-500",
  },
  in_review: {
    label: "In Review",
    classes: "bg-indigo-50 text-indigo-700 border-indigo-200",
    headerBorder: "border-indigo-500",
  },
  completed: {
    label: "Completed",
    classes: "bg-emerald-50 text-emerald-700 border-emerald-200",
    headerBorder: "border-emerald-500",
  },
};

export const MILESTONE_STATUSES = [
  "not_started",
  "in_progress",
  "completed",
  "delayed",
];

export const MILESTONE_STATUS_META = {
  not_started: { label: "Not Started", classes: "bg-slate-100 text-slate-700 border-slate-200" },
  in_progress: { label: "In Progress", classes: "bg-brand-50 text-brand-700 border-brand-200" },
  completed: { label: "Completed", classes: "bg-emerald-50 text-emerald-700 border-emerald-200" },
  delayed: { label: "Delayed", classes: "bg-rose-50 text-rose-700 border-rose-200" },
};

export const FEEDBACK_STATUSES = [
  "new_feedback",
  "under_review",
  "changes_required",
  "waiting_for_client",
  "approved",
  "resolved",
];

export const FEEDBACK_STATUS_META = {
  new_feedback: { label: "New Feedback", classes: "bg-sky-50 text-sky-700 border-sky-200" },
  under_review: { label: "Under Review", classes: "bg-indigo-50 text-indigo-700 border-indigo-200" },
  changes_required: { label: "Changes Required", classes: "bg-rose-50 text-rose-700 border-rose-200" },
  waiting_for_client: { label: "Waiting for Client", classes: "bg-amber-50 text-amber-800 border-amber-200" },
  approved: { label: "Approved", classes: "bg-emerald-50 text-emerald-700 border-emerald-200" },
  resolved: { label: "Resolved", classes: "bg-slate-100 text-slate-700 border-slate-200" },
};

export const LINK_TYPES = [
  { value: "document", label: "Document" },
  { value: "design", label: "Design / Figma" },
  { value: "repo", label: "Repository" },
  { value: "reference", label: "Reference" },
  { value: "other", label: "Other" },
];

export const LINK_TYPE_LABELS = Object.fromEntries(
  LINK_TYPES.map((t) => [t.value, t.label])
);

export const REQUIREMENT_STATUS_META = {
  STATED: {
    label: "STATED",
    classes: "bg-emerald-50 text-emerald-700 border-emerald-200",
  },
  UNCLEAR: {
    label: "UNCLEAR",
    classes: "bg-amber-50 text-amber-700 border-amber-200",
  },
  MISSING: {
    label: "MISSING",
    classes: "bg-slate-100 text-slate-700 border-slate-300",
  },
  CONFLICT: {
    label: "CONFLICT",
    classes: "bg-rose-50 text-rose-700 border-rose-200",
  },
};

export const ACTOR_TYPE_LABELS = {
  client_request: "Client Request",
  developer_commitment: "Developer Commitment",
  shared_constraint: "Shared Constraint",
  unspecified: "Checklist Gap",
};

export const POLARITY_LABELS = {
  requirement: "Requirement",
  exclusion: "Explicit Exclusion",
  negation: "Negation",
  correction: "Later Correction",
};

export function getSourceTypeLabel(value) {
  return SOURCE_TYPE_LABELS[value] || value.replace(/_/g, " ");
}
