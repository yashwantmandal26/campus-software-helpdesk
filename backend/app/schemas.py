"""Pydantic request and response schemas for the Campus Software Helpdesk API."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .validation import (
    require_non_blank,
    validate_category_value,
    validate_email,
    validate_priority_value,
    validate_status_value,
)


class TicketCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    subject: str = Field(..., description="Short summary of the software issue")
    description: str = Field(..., description="Detailed problem description")
    reporter_email: str = Field(..., description="Email address of the student or faculty member")
    category: str = Field(..., description="Campus software issue category")
    priority: str = Field(default="Medium", description="Low, Medium, High, or Urgent")

    @field_validator("subject", mode="before")
    @classmethod
    def check_subject(cls, value: str | None) -> str:
        return require_non_blank(value, "Subject", max_length=140)

    @field_validator("description", mode="before")
    @classmethod
    def check_description(cls, value: str | None) -> str:
        return require_non_blank(value, "Description", max_length=5000)

    @field_validator("reporter_email", mode="before")
    @classmethod
    def check_email(cls, value: str | None) -> str:
        return validate_email(value)

    @field_validator("category", mode="before")
    @classmethod
    def check_category(cls, value: str | None) -> str:
        return validate_category_value(value)

    @field_validator("priority", mode="before")
    @classmethod
    def check_priority(cls, value: str | None) -> str:
        return validate_priority_value(value)


class TicketUpdate(BaseModel):
    """Editable ticket fields. Status changes must use PATCH /api/tickets/{id}/status."""

    model_config = ConfigDict(extra="forbid")

    subject: str | None = None
    description: str | None = None
    reporter_email: str | None = None
    category: str | None = None
    priority: str | None = None

    @field_validator("subject", mode="before")
    @classmethod
    def check_subject(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return require_non_blank(value, "Subject", max_length=140)

    @field_validator("description", mode="before")
    @classmethod
    def check_description(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return require_non_blank(value, "Description", max_length=5000)

    @field_validator("reporter_email", mode="before")
    @classmethod
    def check_email(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return validate_email(value)

    @field_validator("category", mode="before")
    @classmethod
    def check_category(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return validate_category_value(value)

    @field_validator("priority", mode="before")
    @classmethod
    def check_priority(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return validate_priority_value(value)

    @model_validator(mode="after")
    def require_at_least_one_field(self) -> "TicketUpdate":
        if not any(
            getattr(self, field) is not None
            for field in ("subject", "description", "reporter_email", "category", "priority")
        ):
            raise ValueError("Provide at least one field to update.")
        return self


class TicketStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: str = Field(..., description="Target status: In Progress or Resolved")
    resolution_note: str | None = Field(
        default=None,
        description="Required non-blank note when transitioning to Resolved",
    )

    @field_validator("status", mode="before")
    @classmethod
    def check_status(cls, value: str | None) -> str:
        return validate_status_value(value)


class HistoryEntry(BaseModel):
    event_type: str
    from_status: str | None = None
    to_status: str
    timestamp: str
    note: str | None = None
    source: str


class TicketSummary(BaseModel):
    id: str
    subject: str
    description: str
    reporter_email: str
    category: str
    priority: str
    status: str
    allowed_next_statuses: list[str]
    resolution_note: str | None = None
    resolution_date: str | None = None
    created_at: str
    updated_at: str


class TicketDetail(TicketSummary):
    history: list[HistoryEntry]


class TicketCounts(BaseModel):
    total: int
    open: int
    in_progress: int
    resolved: int


class TicketListResponse(BaseModel):
    tickets: list[TicketSummary]
    counts: TicketCounts


class MetaResponse(BaseModel):
    statuses: list[str]
    transitions: dict[str, list[str]]
    priorities: list[str]
    categories: list[str]


class HealthResponse(BaseModel):
    status: str
    backend: str
    frappe_reachable: bool
    frappe_url: str
    credentials_configured: bool
    message: str
