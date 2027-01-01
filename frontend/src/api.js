// All requests go strictly through the Python FastAPI backend.
// Never call Frappe Helpdesk directly from the browser.
const API_BASE = (import.meta.env.VITE_API_BASE_URL || "/api").replace(/\/$/, "");

export class ApiError extends Error {
  constructor(message, status, fieldErrors = {}) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.fieldErrors = fieldErrors;
  }
}

async function request(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: {
      Accept: "application/json",
      ...(options.body ? { "Content-Type": "application/json" } : {}),
      ...options.headers,
    },
    ...options,
  });

  let payload = null;
  try {
    payload = await response.json();
  } catch {
    payload = null;
  }

  if (!response.ok) {
    const fieldErrors = {};
    if (payload && Array.isArray(payload.errors)) {
      for (const item of payload.errors) {
        if (item && item.field && item.message && !fieldErrors[item.field]) {
          fieldErrors[item.field] = item.message;
        }
      }
    }
    const message =
      (payload && typeof payload.detail === "string" && payload.detail) ||
      `Request failed with status ${response.status}.`;
    throw new ApiError(message, response.status, fieldErrors);
  }

  return payload;
}

export function getHealth() {
  return request("/health");
}

export function getMeta() {
  return request("/meta");
}

export function listTickets(filters = {}) {
  const params = new URLSearchParams();
  if (filters.status) params.set("status", filters.status);
  if (filters.priority) params.set("priority", filters.priority);
  if (filters.category) params.set("category", filters.category);
  if (filters.search && filters.search.trim()) params.set("search", filters.search.trim());
  const qs = params.toString();
  return request(qs ? `/tickets?${qs}` : "/tickets");
}

export function getTicket(ticketId) {
  return request(`/tickets/${encodeURIComponent(ticketId)}`);
}

export function createTicket(data) {
  return request("/tickets", {
    method: "POST",
    body: JSON.stringify(data),
  });
}

export function updateTicket(ticketId, data) {
  return request(`/tickets/${encodeURIComponent(ticketId)}`, {
    method: "PATCH",
    body: JSON.stringify(data),
  });
}

export function transitionTicketStatus(ticketId, status, resolutionNote = null) {
  const body = { status };
  if (resolutionNote !== null) {
    body.resolution_note = resolutionNote;
  }
  return request(`/tickets/${encodeURIComponent(ticketId)}/status`, {
    method: "PATCH",
    body: JSON.stringify(body),
  });
}
