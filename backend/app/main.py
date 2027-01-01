"""FastAPI middleware layer for Campus Software Helpdesk.

Architecture:
    React Frontend -> FastAPI Backend (this app) -> Frappe Helpdesk (System of Record)
"""

from __future__ import annotations

from fastapi import Depends, FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import Settings, get_settings
from .frappe_client import (
    FrappeConfigError,
    FrappeError,
    FrappeHelpdeskClient,
    FrappeNotFoundError,
    FrappeRejectedError,
    FrappeUnavailableError,
    format_status_comment,
    normalize_ticket,
)
from .schemas import (
    HealthResponse,
    MetaResponse,
    TicketCounts,
    TicketCreate,
    TicketDetail,
    TicketListResponse,
    TicketStatusUpdate,
    TicketUpdate,
)
from .validation import (
    ALLOWED_CATEGORIES,
    ALLOWED_PRIORITIES,
    ALLOWED_STATUSES,
    ALLOWED_TRANSITIONS,
    validate_status_transition,
)

app = FastAPI(
    title="Campus Software Helpdesk API",
    description=(
        "Validation and orchestration middleware connecting the React UI to "
        "Frappe Helpdesk. All tickets and history live exclusively in Frappe Helpdesk."
    ),
    version="1.0.0",
)

_settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=_settings.cors_origin_list,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
    allow_headers=["Content-Type", "Accept"],
)


def get_frappe_client(settings: Settings = Depends(get_settings)) -> FrappeHelpdeskClient:
    return FrappeHelpdeskClient(settings)


def _clean_pydantic_message(raw_message: str) -> str:
    prefix = "Value error, "
    if raw_message.startswith(prefix):
        return raw_message[len(prefix) :]
    return raw_message


@app.exception_handler(RequestValidationError)
async def handle_validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
    """Return HTTP 400 (instead of FastAPI's default 422) with clear field-level messages."""
    formatted_errors: list[dict[str, str]] = []
    for err in exc.errors():
        loc = [str(part) for part in err.get("loc", ()) if part not in ("body",)]
        field_name = ".".join(loc) if loc else "request"
        err_type = err.get("type", "")
        if err_type == "missing":
            message = f"{field_name.replace('_', ' ').capitalize()} is required."
        elif err_type == "extra_forbidden":
            if field_name == "status":
                message = "Use PATCH /api/tickets/{id}/status to change ticket status."
            else:
                message = f"Unexpected field '{field_name}'."
        elif err_type == "json_invalid":
            message = "Request body must be valid JSON."
        else:
            message = _clean_pydantic_message(str(err.get("msg", "Invalid value.")))
        formatted_errors.append({"field": field_name, "message": message})

    summary = formatted_errors[0]["message"] if formatted_errors else "Invalid request payload."
    return JSONResponse(
        status_code=400,
        content={
            "detail": summary,
            "errors": formatted_errors,
        },
    )


@app.exception_handler(FrappeConfigError)
async def handle_frappe_config(_: Request, exc: FrappeConfigError) -> JSONResponse:
    return JSONResponse(status_code=503, content={"detail": str(exc)})


@app.exception_handler(FrappeUnavailableError)
async def handle_frappe_unavailable(_: Request, exc: FrappeUnavailableError) -> JSONResponse:
    return JSONResponse(status_code=503, content={"detail": str(exc)})


@app.exception_handler(FrappeNotFoundError)
async def handle_frappe_not_found(_: Request, exc: FrappeNotFoundError) -> JSONResponse:
    return JSONResponse(status_code=404, content={"detail": str(exc)})


@app.exception_handler(FrappeRejectedError)
async def handle_frappe_rejected(_: Request, exc: FrappeRejectedError) -> JSONResponse:
    return JSONResponse(status_code=502, content={"detail": str(exc)})


@app.exception_handler(FrappeError)
async def handle_frappe_generic(_: Request, exc: FrappeError) -> JSONResponse:
    return JSONResponse(status_code=502, content={"detail": str(exc)})


def _bad_request(message: str, field: str | None = None) -> JSONResponse:
    content: dict[str, object] = {"detail": message}
    if field:
        content["errors"] = [{"field": field, "message": message}]
    return JSONResponse(status_code=400, content=content)


@app.get("/api/health", response_model=HealthResponse, tags=["system"])
async def health_check(
    settings: Settings = Depends(get_settings),
    client: FrappeHelpdeskClient = Depends(get_frappe_client),
) -> HealthResponse:
    reachable = await client.ping()
    creds_ok = settings.has_frappe_credentials
    if reachable and creds_ok:
        message = "Backend is ready and connected to Frappe Helpdesk."
        overall = "ok"
    elif reachable and not creds_ok:
        message = "Frappe Helpdesk is running, but FRAPPE_API_KEY / FRAPPE_API_SECRET are not set."
        overall = "degraded"
    else:
        message = "Frappe Helpdesk is currently unreachable. Start the Docker stack in frappe/."
        overall = "degraded"
    return HealthResponse(
        status=overall,
        backend="ok",
        frappe_reachable=reachable,
        frappe_url=settings.frappe_url,
        credentials_configured=creds_ok,
        message=message,
    )


@app.get("/api/meta", response_model=MetaResponse, tags=["meta"])
async def get_meta() -> MetaResponse:
    return MetaResponse(
        statuses=list(ALLOWED_STATUSES),
        transitions={k: list(v) for k, v in ALLOWED_TRANSITIONS.items()},
        priorities=list(ALLOWED_PRIORITIES),
        categories=list(ALLOWED_CATEGORIES),
    )


@app.get("/api/tickets", response_model=TicketListResponse, tags=["tickets"])
async def list_tickets(
    status: str | None = Query(default=None),
    priority: str | None = Query(default=None),
    category: str | None = Query(default=None),
    search: str | None = Query(default=None),
    client: FrappeHelpdeskClient = Depends(get_frappe_client),
) -> TicketListResponse | JSONResponse:
    if status and status not in ALLOWED_STATUSES:
        return _bad_request(
            f"Invalid status filter '{status}'. Allowed: {', '.join(ALLOWED_STATUSES)}.",
            field="status",
        )
    if priority and priority not in ALLOWED_PRIORITIES:
        return _bad_request(
            f"Invalid priority filter '{priority}'. Allowed: {', '.join(ALLOWED_PRIORITIES)}.",
            field="priority",
        )
    if category and category not in ALLOWED_CATEGORIES:
        return _bad_request(
            f"Invalid category filter '{category}'. Allowed: {', '.join(ALLOWED_CATEGORIES)}.",
            field="category",
        )

    raw_rows = await client.list_tickets()
    # Keep dashboard focused on the 3 assignment workflow statuses.
    all_tickets = [
        normalize_ticket(row)
        for row in raw_rows
        if str(row.get("status") or "") in ALLOWED_STATUSES
    ]

    counts = TicketCounts(
        total=len(all_tickets),
        open=sum(1 for t in all_tickets if t["status"] == "Open"),
        in_progress=sum(1 for t in all_tickets if t["status"] == "In Progress"),
        resolved=sum(1 for t in all_tickets if t["status"] == "Resolved"),
    )

    filtered = all_tickets
    if status:
        filtered = [t for t in filtered if t["status"] == status]
    if priority:
        filtered = [t for t in filtered if t["priority"] == priority]
    if category:
        filtered = [t for t in filtered if t["category"] == category]
    if search and search.strip():
        needle = search.strip().lower()
        filtered = [
            t
            for t in filtered
            if needle in t["id"].lower()
            or needle in t["subject"].lower()
            or needle in t["description"].lower()
            or needle in t["reporter_email"].lower()
            or needle in t["category"].lower()
        ]

    return TicketListResponse(tickets=filtered, counts=counts)


@app.post("/api/tickets", response_model=TicketDetail, status_code=201, tags=["tickets"])
async def create_ticket(
    payload: TicketCreate,
    client: FrappeHelpdeskClient = Depends(get_frappe_client),
) -> TicketDetail:
    created = await client.create_ticket(
        subject=payload.subject,
        description=payload.description,
        reporter_email=payload.reporter_email,
        category=payload.category,
        priority=payload.priority,
    )
    ticket_id = str(created.get("name") or "")
    detail = await client.get_ticket_detail(ticket_id)
    return TicketDetail(**detail)


@app.get("/api/tickets/{ticket_id}", response_model=TicketDetail, tags=["tickets"])
async def get_ticket(
    ticket_id: str,
    client: FrappeHelpdeskClient = Depends(get_frappe_client),
) -> TicketDetail | JSONResponse:
    cleaned_id = ticket_id.strip()
    if not cleaned_id:
        return _bad_request("Ticket ID cannot be blank.", field="ticket_id")
    detail = await client.get_ticket_detail(cleaned_id)
    return TicketDetail(**detail)


@app.patch("/api/tickets/{ticket_id}", response_model=TicketDetail, tags=["tickets"])
async def update_ticket(
    ticket_id: str,
    payload: TicketUpdate,
    client: FrappeHelpdeskClient = Depends(get_frappe_client),
) -> TicketDetail | JSONResponse:
    cleaned_id = ticket_id.strip()
    if not cleaned_id:
        return _bad_request("Ticket ID cannot be blank.", field="ticket_id")

    await client.get_ticket_raw(cleaned_id)

    frappe_fields: dict[str, str] = {}
    if payload.subject is not None:
        frappe_fields["subject"] = payload.subject
    if payload.description is not None:
        frappe_fields["description"] = payload.description
    if payload.reporter_email is not None:
        frappe_fields["raised_by"] = payload.reporter_email
    if payload.category is not None:
        frappe_fields["ticket_type"] = payload.category
    if payload.priority is not None:
        frappe_fields["priority"] = payload.priority

    await client.update_ticket(cleaned_id, frappe_fields)
    detail = await client.get_ticket_detail(cleaned_id)
    return TicketDetail(**detail)


@app.patch("/api/tickets/{ticket_id}/status", response_model=TicketDetail, tags=["tickets"])
async def transition_ticket_status(
    ticket_id: str,
    payload: TicketStatusUpdate,
    client: FrappeHelpdeskClient = Depends(get_frappe_client),
) -> TicketDetail | JSONResponse:
    cleaned_id = ticket_id.strip()
    if not cleaned_id:
        return _bad_request("Ticket ID cannot be blank.", field="ticket_id")

    current_ticket = await client.get_ticket_raw(cleaned_id)
    current_status = str(current_ticket.get("status") or "")

    try:
        target_status, cleaned_note = validate_status_transition(
            current_status=current_status,
            target_status=payload.status,
            resolution_note=payload.resolution_note,
        )
    except ValueError as exc:
        field_name = "resolution_note" if "Resolution note" in str(exc) else "status"
        return _bad_request(str(exc), field=field_name)

    update_body: dict[str, str] = {"status": target_status}
    if target_status == "Resolved" and cleaned_note:
        update_body["resolution_details"] = cleaned_note

    # Update HD Ticket first so Frappe records the Version row before adding the comment.
    await client.update_ticket(cleaned_id, update_body)

    await client.add_info_comment(
        cleaned_id,
        format_status_comment(current_status, target_status, cleaned_note),
    )

    detail = await client.get_ticket_detail(cleaned_id)
    return TicketDetail(**detail)
