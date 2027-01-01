import { statusSlug, prioritySlug } from "../utils";

export function StatusBadge({ status }) {
  const slug = statusSlug(status);
  return (
    <span className={`status-badge status-${slug}`}>
      <span className={`status-dot dot-${slug}`} aria-hidden="true" />
      {status}
    </span>
  );
}

export function PriorityLabel({ priority }) {
  const slug = prioritySlug(priority);
  return (
    <span className={`priority-label priority-${slug}`}>
      <span className="priority-bar" aria-hidden="true" />
      {priority}
    </span>
  );
}
