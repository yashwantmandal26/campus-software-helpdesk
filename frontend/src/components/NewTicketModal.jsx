import { useEffect, useState } from "react";
import { X, AlertCircle, Loader2 } from "lucide-react";
import { createTicket } from "../api";

export function NewTicketModal({ isOpen, meta, onClose, onCreated }) {
  const [form, setForm] = useState({
    subject: "",
    reporter_email: "",
    category: meta.categories[0] || "Software Installation",
    priority: "Medium",
    description: "",
  });
  const [submitting, setSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState("");
  const [fieldErrors, setFieldErrors] = useState({});

  useEffect(() => {
    if (!isOpen) return;
    setForm({
      subject: "",
      reporter_email: "",
      category: meta.categories[0] || "Software Installation",
      priority: "Medium",
      description: "",
    });
    setErrorMessage("");
    setFieldErrors({});
  }, [isOpen, meta.categories]);

  useEffect(() => {
    if (!isOpen) return;
    const onKeyDown = (event) => {
      if (event.key === "Escape" && !submitting) {
        onClose();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [isOpen, submitting, onClose]);

  if (!isOpen) return null;

  const updateField = (key, value) => {
    setForm((prev) => ({ ...prev, [key]: value }));
    if (fieldErrors[key]) {
      setFieldErrors((prev) => {
        const next = { ...prev };
        delete next[key];
        return next;
      });
    }
    if (errorMessage) setErrorMessage("");
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setSubmitting(true);
    setErrorMessage("");
    setFieldErrors({});

    try {
      const created = await createTicket(form);
      onCreated(created);
    } catch (err) {
      setErrorMessage(err.message || "Could not create ticket.");
      setFieldErrors(err.fieldErrors || {});
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div
      className="modal-backdrop"
      role="dialog"
      aria-modal="true"
      aria-labelledby="new-ticket-title"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget && !submitting) onClose();
      }}
    >
      <div className="modal-panel">
        <div className="modal-header">
          <div>
            <h2 id="new-ticket-title">New Ticket</h2>
            <p className="muted-sm">New tickets always start in Open status.</p>
          </div>
          <button
            type="button"
            className="icon-btn"
            onClick={onClose}
            disabled={submitting}
            aria-label="Close modal"
          >
            <X size={18} />
          </button>
        </div>

        {/* noValidate lets FastAPI enforce all rules and show real HTTP 400 inline errors */}
        <form onSubmit={handleSubmit} noValidate className="modal-body">
          {errorMessage && Object.keys(fieldErrors).length === 0 && (
            <div className="alert-error" role="alert">
              <AlertCircle size={16} />
              <span>{errorMessage}</span>
            </div>
          )}

          <div className="field-group">
            <label htmlFor="ticket-subject">
              Subject <span className="req-mark">*</span>
            </label>
            <input
              id="ticket-subject"
              type="text"
              placeholder="e.g., MATLAB license error -96 in CC Lab 2"
              value={form.subject}
              onChange={(e) => updateField("subject", e.target.value)}
              className={fieldErrors.subject ? "input-invalid" : ""}
              maxLength={140}
              autoFocus
            />
            {fieldErrors.subject && (
              <p className="field-error" role="alert">
                {fieldErrors.subject}
              </p>
            )}
          </div>

          <div className="field-group">
            <label htmlFor="ticket-email">
              Reporter Email <span className="req-mark">*</span>
            </label>
            <input
              id="ticket-email"
              type="email"
              placeholder="student@iitb.ac.in"
              value={form.reporter_email}
              onChange={(e) => updateField("reporter_email", e.target.value)}
              className={fieldErrors.reporter_email ? "input-invalid" : ""}
            />
            {fieldErrors.reporter_email && (
              <p className="field-error" role="alert">
                {fieldErrors.reporter_email}
              </p>
            )}
          </div>

          <div className="field-row">
            <div className="field-group">
              <label htmlFor="ticket-category">
                Category <span className="req-mark">*</span>
              </label>
              <select
                id="ticket-category"
                value={form.category}
                onChange={(e) => updateField("category", e.target.value)}
                className={fieldErrors.category ? "input-invalid" : ""}
              >
                {meta.categories.map((cat) => (
                  <option key={cat} value={cat}>
                    {cat}
                  </option>
                ))}
              </select>
              {fieldErrors.category && (
                <p className="field-error" role="alert">
                  {fieldErrors.category}
                </p>
              )}
            </div>

            <div className="field-group">
              <label htmlFor="ticket-priority">
                Priority <span className="req-mark">*</span>
              </label>
              <select
                id="ticket-priority"
                value={form.priority}
                onChange={(e) => updateField("priority", e.target.value)}
                className={fieldErrors.priority ? "input-invalid" : ""}
              >
                {meta.priorities.map((prio) => (
                  <option key={prio} value={prio}>
                    {prio}
                  </option>
                ))}
              </select>
              {fieldErrors.priority && (
                <p className="field-error" role="alert">
                  {fieldErrors.priority}
                </p>
              )}
            </div>
          </div>

          <div className="field-group">
            <label htmlFor="ticket-description">
              Description <span className="req-mark">*</span>
            </label>
            <textarea
              id="ticket-description"
              rows={4}
              placeholder="Include lab/room, software version, error message, and steps to reproduce."
              value={form.description}
              onChange={(e) => updateField("description", e.target.value)}
              className={fieldErrors.description ? "input-invalid" : ""}
            />
            {fieldErrors.description && (
              <p className="field-error" role="alert">
                {fieldErrors.description}
              </p>
            )}
          </div>

          <div className="modal-footer">
            <button
              type="button"
              className="btn btn-secondary"
              onClick={onClose}
              disabled={submitting}
            >
              Cancel
            </button>
            <button type="submit" className="btn btn-primary" disabled={submitting}>
              {submitting && <Loader2 size={15} className="spin" />}
              {submitting ? "Submitting..." : "Create Ticket"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
