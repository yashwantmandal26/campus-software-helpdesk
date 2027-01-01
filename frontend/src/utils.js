export const FALLBACK_META = {
  statuses: ["Open", "In Progress", "Resolved"],
  transitions: {
    Open: ["In Progress"],
    "In Progress": ["Resolved"],
    Resolved: [],
  },
  priorities: ["Low", "Medium", "High", "Urgent"],
  categories: [
    "Software Installation",
    "License / Activation",
    "VPN / Network",
    "Lab PC Issue",
    "Crash / Bug",
    "Other",
  ],
};

export function statusSlug(status) {
  if (status === "In Progress") return "in-progress";
  if (status === "Resolved") return "resolved";
  return "open";
}

export function prioritySlug(priority) {
  return String(priority || "medium").toLowerCase();
}

function parseFrappeDate(value) {
  if (!value) return null;
  // Frappe timestamps look like "2027-01-01 10:15:02.123456" (no T / timezone)
  const normalized = value.includes("T") ? value : value.replace(" ", "T");
  const date = new Date(normalized);
  return Number.isNaN(date.getTime()) ? null : date;
}

export function formatShortDate(value) {
  const date = parseFrappeDate(value);
  if (!date) return value || "—";
  return new Intl.DateTimeFormat("en-IN", {
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  }).format(date);
}

export function formatFullDate(value) {
  const date = parseFrappeDate(value);
  if (!date) return value || "—";
  return new Intl.DateTimeFormat("en-IN", {
    day: "numeric",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(date);
}

export function sourceLabel(source) {
  if (source === "frappe_ticket") return "Created";
  if (source === "frappe_version") return "Frappe History";
  if (source === "frappe_comment") return "Transition Log";
  return "Synced";
}
