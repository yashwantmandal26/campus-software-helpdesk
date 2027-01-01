"""Core domain constants and validation rules for Campus Software Helpdesk."""

from __future__ import annotations

import html
import re
from typing import Literal

TicketStatus = Literal["Open", "In Progress", "Resolved"]
TicketPriority = Literal["Low", "Medium", "High", "Urgent"]

ALLOWED_STATUSES: tuple[str, ...] = ("Open", "In Progress", "Resolved")
ALLOWED_PRIORITIES: tuple[str, ...] = ("Low", "Medium", "High", "Urgent")
ALLOWED_CATEGORIES: tuple[str, ...] = (
    "Software Installation",
    "License / Activation",
    "VPN / Network",
    "Lab PC Issue",
    "Crash / Bug",
    "Other",
)

# Strict linear state machine: Open -> In Progress -> Resolved
ALLOWED_TRANSITIONS: dict[str, list[str]] = {
    "Open": ["In Progress"],
    "In Progress": ["Resolved"],
    "Resolved": [],
}

EMAIL_PATTERN = re.compile(
    r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
    r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+$"
)

HTML_TAG_PATTERN = re.compile(r"<[^>]+>")
BLOCK_BREAK_PATTERN = re.compile(r"</?(?:p|div|br|li|tr|h[1-6])\b[^>]*>", re.IGNORECASE)


def require_non_blank(value: str | None, field_label: str, *, max_length: int | None = None) -> str:
    """Trim a string and ensure it is present and non-blank."""
    if value is None or not isinstance(value, str):
        raise ValueError(f"{field_label} is required.")
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{field_label} cannot be blank.")
    if max_length is not None and len(cleaned) > max_length:
        raise ValueError(f"{field_label} must be {max_length} characters or fewer.")
    return cleaned


def validate_email(value: str | None) -> str:
    """Validate reporter email format strictly without DNS calls."""
    cleaned = require_non_blank(value, "Reporter email", max_length=140)
    if " " in cleaned or ".." in cleaned or not EMAIL_PATTERN.match(cleaned):
        raise ValueError("Reporter email must be a valid email address (e.g., student@iitb.ac.in).")
    local, domain = cleaned.rsplit("@", 1)
    if local.startswith(".") or local.endswith(".") or len(domain.rsplit(".", 1)[-1]) < 2:
        raise ValueError("Reporter email must be a valid email address (e.g., student@iitb.ac.in).")
    return cleaned.lower()


def validate_status_value(value: str | None) -> str:
    cleaned = require_non_blank(value, "Status")
    if cleaned not in ALLOWED_STATUSES:
        allowed = ", ".join(ALLOWED_STATUSES)
        raise ValueError(f"Invalid status '{cleaned}'. Allowed values: {allowed}.")
    return cleaned


def validate_priority_value(value: str | None) -> str:
    cleaned = require_non_blank(value, "Priority")
    if cleaned not in ALLOWED_PRIORITIES:
        allowed = ", ".join(ALLOWED_PRIORITIES)
        raise ValueError(f"Invalid priority '{cleaned}'. Allowed values: {allowed}.")
    return cleaned


def validate_category_value(value: str | None) -> str:
    cleaned = require_non_blank(value, "Category")
    if cleaned not in ALLOWED_CATEGORIES:
        allowed = ", ".join(ALLOWED_CATEGORIES)
        raise ValueError(f"Invalid category '{cleaned}'. Allowed values: {allowed}.")
    return cleaned


def validate_status_transition(
    current_status: str,
    target_status: str,
    resolution_note: str | None,
) -> tuple[str, str | None]:
    """Enforce Open -> In Progress -> Resolved and require resolution_note for Resolved.

    Returns (validated_target_status, cleaned_resolution_note).
    Raises ValueError with a human-readable HTTP 400 message on any invalid transition.
    """
    next_status = validate_status_value(target_status)

    if current_status not in ALLOWED_TRANSITIONS:
        raise ValueError(
            f"Ticket currently has unsupported status '{current_status}' in Frappe Helpdesk."
        )

    if current_status == next_status:
        raise ValueError(f"Ticket is already in '{current_status}' status.")

    allowed_next = ALLOWED_TRANSITIONS[current_status]
    if next_status not in allowed_next:
        if current_status == "Open" and next_status == "Resolved":
            raise ValueError(
                "Invalid status transition: cannot skip directly from 'Open' to 'Resolved'. "
                "Move the ticket to 'In Progress' first."
            )
        if current_status == "Resolved":
            raise ValueError(
                f"Invalid status transition: cannot move a 'Resolved' ticket back to '{next_status}'."
            )
        raise ValueError(
            f"Invalid status transition: cannot move from '{current_status}' to '{next_status}'. "
            f"Allowed next status: {', '.join(allowed_next) or 'none'}."
        )

    cleaned_note: str | None = None
    if next_status == "Resolved":
        if resolution_note is None or not resolution_note.strip():
            raise ValueError(
                "Resolution note is required when moving a ticket to 'Resolved'."
            )
        cleaned_note = resolution_note.strip()
        if len(cleaned_note) > 4000:
            raise ValueError("Resolution note must be 4000 characters or fewer.")
    elif resolution_note is not None and resolution_note.strip():
        cleaned_note = resolution_note.strip()
        if len(cleaned_note) > 1000:
            raise ValueError("Transition note must be 1000 characters or fewer.")

    return next_status, cleaned_note


def strip_html(value: str | None) -> str:
    """Convert Frappe Text Editor HTML fragments into clean plain text."""
    if not value:
        return ""
    with_breaks = BLOCK_BREAK_PATTERN.sub("\n", value)
    without_tags = HTML_TAG_PATTERN.sub("", with_breaks)
    unescaped = html.unescape(without_tags)
    lines = [line.strip() for line in unescaped.splitlines()]
    compact = "\n".join(line for line in lines if line)
    return compact.strip()
