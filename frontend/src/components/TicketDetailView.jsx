import { useEffect, useState } from "react";
import {
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  AlertCircle,
  Pencil,
  Loader2,
  Clock,
  Mail,
  Tag,
} from "lucide-react";
import { transitionTicketStatus, updateTicket } from "../api";
import { formatFullDate, sourceLabel, statusSlug } from "../utils";
import { PriorityLabel, StatusBadge } from "./StatusBadge";

const WORKFLOW_STEPS = ["Open", "In Progress", "Resolved"];

export function TicketDetailView({ ticket, meta, onBack, onUpdated, onNotify }) {
  const [editing, setEditing] = useState(false);
  const [editForm, setEditForm] = useState({
    subject: ticket.subject,
    description: ticket.description,
    reporter_email: ticket.reporter_email,
    category: ticket.category,
    priority: ticket.priority,
  });
  const [editSaving, setEditSaving] = useState(false);
  const [editError, setEditError] = useState("");
  const [editFieldErrors, setEditFieldErrors] = useState({});

  const [resolutionNote, setResolutionNote] = useState("");
  const [statusSaving, setStatusSaving] = useState(false);
  const [statusError, setStatusError] = useState("");

  useEffect(() => {
    setEditForm({
      subject: ticket.subject,
      description: ticket.description,
      reporter_email: ticket.reporter_email,
      category: ticket.category,
      priority: ticket.priority,
    });
    setEditing(false);
    setEditError("");
    setEditFieldErrors({});
    setStatusError("");
    setResolutionNote("");
  }, [ticket.id, ticket.updated_at, ticket.status]);

  const currentStepIndex = WORKFLOW_STEPS.indexOf(ticket.status);
  const nextStatus = ticket.allowed_next_statuses?.[0] || null;

  const handleSaveEdit = async (event) => {
    event.preventDefault();
    setEditSaving(true);
    setEditError("");
    setEditFieldErrors({});
    try {
      const updated = await updateTicket(ticket.id, editForm);
      onUpdated(updated);
      setEditing(false);
      onNotify("Ticket details updated.");
    } catch (err) {
      setEditError(err.message || "Could not update ticket.");
      setEditFieldErrors(err.fieldErrors || {});
    } finally {
      setEditSaving(false);
    }
  };

  const handleStatusChange = async (targetStatus) => {
    setStatusSaving(true);
    setStatusError("");
    try {
      const note = targetStatus === "Resolved" ? resolutionNote : null;
      const updated = await transitionTicketStatus(ticket.id, targetStatus, note);
      onUpdated(updated);
      setResolutionNote("");
      onNotify(`Ticket #${ticket.id} moved to ${targetStatus}.`);
    } catch (err) {
      setStatusError(err.message || "Status update failed.");
    } finally {
      setStatusSaving(false);
    }
  };

  return (
    <div className="detail-page">
      <div className="detail-topbar">
        <button type="button" className="btn btn-ghost" onClick={onBack}>
          <ArrowLeft size={16} />
          Back to tickets
        </button>
        {!editing && (
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => setEditing(true)}
          >
            <Pencil size={14} />
            Edit details
          </button>
        )}
      </div>

      <div className="detail-grid">
        <div className="detail-main">
          <div className="panel">
            <div className="detail-heading">
              <div className="detail-id-row">
                <span className="ticket-id mono">#{ticket.id}</span>
                <StatusBadge status={ticket.status} />
                <PriorityLabel priority={ticket.priority} />
              </div>

              {!editing ? (
                <>
                  <h1 className="detail-title">{ticket.subject}</h1>
                  <p className="detail-description">{ticket.description}</p>
                </>
              ) : (
                <form onSubmit={handleSaveEdit} noValidate className="edit-form">
                  {editError && Object.keys(editFieldErrors).length === 0 && (
                    <div className="alert-error" role="alert">
                      <AlertCircle size={16} />
                      <span>{editError}</span>
                    </div>
                  )}

                  <div className="field-group">
                    <label htmlFor="edit-subject">Subject</label>
                    <input
                      id="edit-subject"
                      type="text"
                      value={editForm.subject}
                      onChange={(e) => setEditForm((p) => ({ ...p, subject: e.target.value }))}
                      className={editFieldErrors.subject ? "input-invalid" : ""}
                    />
                    {editFieldErrors.subject && (
                      <p className="field-error">{editFieldErrors.subject}</p>
                    )}
                  </div>

                  <div className="field-row">
                    <div className="field-group">
                      <label htmlFor="edit-email">Reporter Email</label>
                      <input
                        id="edit-email"
                        type="email"
                        value={editForm.reporter_email}
                        onChange={(e) =>
                          setEditForm((p) => ({ ...p, reporter_email: e.target.value }))
                        }
                        className={editFieldErrors.reporter_email ? "input-invalid" : ""}
                      />
                      {editFieldErrors.reporter_email && (
                        <p className="field-error">{editFieldErrors.reporter_email}</p>
                      )}
                    </div>
                    <div className="field-group">
                      <label htmlFor="edit-category">Category</label>
                      <select
                        id="edit-category"
                        value={editForm.category}
                        onChange={(e) => setEditForm((p) => ({ ...p, category: e.target.value }))}
                      >
                        {meta.categories.map((cat) => (
                          <option key={cat} value={cat}>
                            {cat}
                          </option>
                        ))}
                      </select>
                    </div>
                    <div className="field-group">
                      <label htmlFor="edit-priority">Priority</label>
                      <select
                        id="edit-priority"
                        value={editForm.priority}
                        onChange={(e) => setEditForm((p) => ({ ...p, priority: e.target.value }))}
                      >
                        {meta.priorities.map((prio) => (
                          <option key={prio} value={prio}>
                            {prio}
                          </option>
                        ))}
                      </select>
                    </div>
                  </div>

                  <div className="field-group">
                    <label htmlFor="edit-description">Description</label>
                    <textarea
                      id="edit-description"
                      rows={4}
                      value={editForm.description}
                      onChange={(e) =>
                        setEditForm((p) => ({ ...p, description: e.target.value }))
                      }
                      className={editFieldErrors.description ? "input-invalid" : ""}
                    />
                    {editFieldErrors.description && (
                      <p className="field-error">{editFieldErrors.description}</p>
                    )}
                  </div>

                  <div className="edit-actions">
                    <button
                      type="button"
                      className="btn btn-secondary"
                      onClick={() => {
                        setEditing(false);
                        setEditError("");
                        setEditFieldErrors({});
                      }}
                      disabled={editSaving}
                    >
                      Cancel
                    </button>
                    <button type="submit" className="btn btn-primary" disabled={editSaving}>
                      {editSaving && <Loader2 size={14} className="spin" />}
                      Save changes
                    </button>
                  </div>
                </form>
              )}
            </div>
          </div>

          <div className="panel workflow-panel">
            <div className="panel-header">
              <h2>Status Workflow</h2>
              <span className="muted-sm">Open → In Progress → Resolved</span>
            </div>

            <div className="stepper" aria-label="Ticket workflow progress">
              {WORKFLOW_STEPS.map((step, index) => {
                const state =
                  index < currentStepIndex
                    ? "done"
                    : index === currentStepIndex
                      ? "current"
                      : "upcoming";
                return (
                  <div key={step} className={`step-item step-${state}`}>
                    <span className="step-circle" aria-hidden="true">
                      {state === "done" ? <CheckCircle2 size={14} /> : index + 1}
                    </span>
                    <span className="step-label">{step}</span>
                    {index < WORKFLOW_STEPS.length - 1 && (
                      <span className="step-connector" aria-hidden="true" />
                    )}
                  </div>
                );
              })}
            </div>

            {statusError && (
              <div className="alert-error" role="alert">
                <AlertCircle size={16} />
                <span>{statusError}</span>
              </div>
            )}

            {ticket.status === "Open" && nextStatus === "In Progress" && (
              <div className="workflow-action">
                <p className="muted-sm">
                  Start investigation to move this ticket to <strong>In Progress</strong>. Direct
                  transition to Resolved is blocked by the API.
                </p>
                <button
                  type="button"
                  className="btn btn-primary"
                  onClick={() => handleStatusChange("In Progress")}
                  disabled={statusSaving}
                >
                  {statusSaving ? <Loader2 size={15} className="spin" /> : <ArrowRight size={15} />}
                  {statusSaving ? "Updating..." : "Move to In Progress"}
                </button>
              </div>
            )}

            {ticket.status === "In Progress" && nextStatus === "Resolved" && (
              <div className="workflow-action-col">
                <div className="field-group">
                  <label htmlFor="resolution-note">
                    Resolution Note <span className="req-mark">*</span>
                  </label>
                  <textarea
                    id="resolution-note"
                    rows={3}
                    placeholder="Describe what fixed the issue and how it was verified."
                    value={resolutionNote}
                    onChange={(e) => {
                      setResolutionNote(e.target.value);
                      if (statusError) setStatusError("");
                    }}
                    className={statusError ? "input-invalid" : ""}
                  />
                </div>
                <div className="workflow-submit-row">
                  <span className="muted-sm">Required to close this ticket.</span>
                  <button
                    type="button"
                    className="btn btn-resolve"
                    onClick={() => handleStatusChange("Resolved")}
                    disabled={statusSaving}
                  >
                    {statusSaving ? (
                      <Loader2 size={15} className="spin" />
                    ) : (
                      <CheckCircle2 size={15} />
                    )}
                    {statusSaving ? "Resolving..." : "Mark as Resolved"}
                  </button>
                </div>
              </div>
            )}

            {ticket.status === "Resolved" && (
              <div className="resolved-box">
                <div className="resolved-box-title">
                  <CheckCircle2 size={16} />
                  <span>Resolved{ticket.resolution_date ? ` · ${formatFullDate(ticket.resolution_date)}` : ""}</span>
                </div>
                <p>{ticket.resolution_note || "No resolution note recorded."}</p>
              </div>
            )}
          </div>
        </div>

        <aside className="detail-sidebar">
          <div className="panel">
            <div className="panel-header">
              <h2>Details</h2>
            </div>
            <dl className="meta-list">
              <div>
                <dt>
                  <Mail size={13} /> Reporter
                </dt>
                <dd className="break-all">{ticket.reporter_email}</dd>
              </div>
              <div>
                <dt>
                  <Tag size={13} /> Category
                </dt>
                <dd>{ticket.category}</dd>
              </div>
              <div>
                <dt>
                  <Clock size={13} /> Created
                </dt>
                <dd>{formatFullDate(ticket.created_at)}</dd>
              </div>
              <div>
                <dt>
                  <Clock size={13} /> Updated
                </dt>
                <dd>{formatFullDate(ticket.updated_at)}</dd>
              </div>
            </dl>
          </div>

          <div className="panel">
            <div className="panel-header">
              <h2>Status History</h2>
              <span className="count-pill">{ticket.history?.length || 0}</span>
            </div>
            <ol className="timeline">
              {(ticket.history || []).map((entry, idx) => {
                const slug = statusSlug(entry.to_status);
                const isLatest = idx === ticket.history.length - 1;
                return (
                  <li key={`${entry.event_type}-${entry.timestamp}-${idx}`} className="timeline-item">
                    <span
                      className={`timeline-dot dot-${slug} ${isLatest ? "timeline-dot-latest" : ""}`}
                      aria-hidden="true"
                    />
                    <div className="timeline-content">
                      <div className="timeline-head">
                        <span className="timeline-title">
                          {entry.event_type === "created"
                            ? "Ticket created as Open"
                            : `${entry.from_status} → ${entry.to_status}`}
                        </span>
                        <span className="timeline-source">{sourceLabel(entry.source)}</span>
                      </div>
                      <time className="timeline-time">{formatFullDate(entry.timestamp)}</time>
                      {entry.note && <p className="timeline-note">{entry.note}</p>}
                    </div>
                  </li>
                );
              })}
            </ol>
          </div>
        </aside>
      </div>
    </div>
  );
}
