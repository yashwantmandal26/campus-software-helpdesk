"""Async REST client for Frappe Helpdesk (the sole System of Record)."""

from __future__ import annotations

import json
import re
from typing import Any
from urllib.parse import quote

import httpx

from .config import Settings
from .validation import (
    ALLOWED_CATEGORIES,
    ALLOWED_PRIORITIES,
    ALLOWED_TRANSITIONS,
    strip_html,
)

STATUS_COMMENT_PREFIX = "[Status Transition]"
STATUS_COMMENT_PATTERN = re.compile(
    r"^\[Status Transition\]\s*(?P<from_status>[^|]+?)\s*->\s*(?P<to_status>[^|]+?)"
    r"(?:\s*\|\s*(?:Note|Resolution):\s*(?P<note>.*))?$",
    re.DOTALL,
)

TICKET_FIELDS = [
    "name",
    "subject",
    "description",
    "raised_by",
    "status",
    "priority",
    "ticket_type",
    "resolution_details",
    "resolution_date",
    "creation",
    "modified",
]


class FrappeError(Exception):
    """Base exception for Frappe Helpdesk integration errors."""


class FrappeConfigError(FrappeError):
    """Raised when Frappe API credentials are missing or not configured."""


class FrappeUnavailableError(FrappeError):
    """Raised when the Frappe Helpdesk service cannot be reached."""


class FrappeNotFoundError(FrappeError):
    """Raised when a requested Frappe resource does not exist."""


class FrappeRejectedError(FrappeError):
    """Raised when Frappe rejects a request (4xx/5xx)."""


def _extract_frappe_message(response: httpx.Response) -> str:
    """Pull a concise human-readable error message from a Frappe JSON response."""
    try:
        payload = response.json()
    except ValueError:
        return f"Frappe returned HTTP {response.status_code}."

    if isinstance(payload, dict):
        if payload.get("_server_messages"):
            try:
                messages = json.loads(payload["_server_messages"])
                if isinstance(messages, list) and messages:
                    first = json.loads(messages[0]) if isinstance(messages[0], str) else messages[0]
                    if isinstance(first, dict) and first.get("message"):
                        return strip_html(str(first["message"]))
            except (ValueError, TypeError):
                pass
        if payload.get("exception"):
            return strip_html(str(payload["exception"]).split(":", 1)[-1].strip())
        if payload.get("message"):
            return strip_html(str(payload["message"]))
    return f"Frappe returned HTTP {response.status_code}."


def format_status_comment(from_status: str, to_status: str, note: str | None = None) -> str:
    base = f"{STATUS_COMMENT_PREFIX} {from_status} -> {to_status}"
    if note:
        label = "Resolution" if to_status == "Resolved" else "Note"
        return f"{base} | {label}: {note}"
    return base


def _parse_status_comment(raw_content: str) -> dict[str, str | None] | None:
    text = strip_html(raw_content)
    match = STATUS_COMMENT_PATTERN.match(text)
    if not match:
        return None
    note = match.group("note").strip() if match.group("note") else None
    return {
        "from_status": match.group("from_status").strip(),
        "to_status": match.group("to_status").strip(),
        "note": note or None,
    }


def build_ticket_history(
    ticket: dict[str, Any],
    versions: list[dict[str, Any]],
    comments: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Build a chronological, deduplicated history timeline guaranteed to match ticket.status."""
    reporter = str(ticket.get("raised_by") or "unknown")
    created_at = str(ticket.get("creation") or ticket.get("modified") or "")
    current_status = str(ticket.get("status") or "Open")
    resolution_text = strip_html(ticket.get("resolution_details")) or None

    entries: list[dict[str, Any]] = [
        {
            "event_type": "created",
            "from_status": None,
            "to_status": "Open",
            "timestamp": created_at,
            "note": f"Ticket reported by {reporter}",
            "source": "frappe_ticket",
        }
    ]

    # Parse structured transition comments to attach notes without duplicating Version rows.
    parsed_comments: list[dict[str, Any]] = []
    for comment in sorted(comments, key=lambda c: str(c.get("creation") or "")):
        parsed = _parse_status_comment(str(comment.get("content") or ""))
        if parsed:
            parsed_comments.append(
                {
                    **parsed,
                    "timestamp": str(comment.get("creation") or ""),
                    "used": False,
                }
            )

    def consume_matching_comment(from_status: str | None, to_status: str) -> str | None:
        for item in parsed_comments:
            if item["used"]:
                continue
            if item["to_status"] == to_status and (
                from_status is None or item["from_status"] == from_status
            ):
                item["used"] = True
                return item["note"]
        return None

    # Frappe writes Version diffs automatically when track_changes = 1.
    for version in sorted(versions, key=lambda v: str(v.get("creation") or "")):
        raw_data = version.get("data")
        if not raw_data:
            continue
        try:
            data = json.loads(raw_data) if isinstance(raw_data, str) else raw_data
        except (ValueError, TypeError):
            continue
        changed_fields = data.get("changed") if isinstance(data, dict) else None
        if not isinstance(changed_fields, list):
            continue
        for change in changed_fields:
            if (
                isinstance(change, list)
                and len(change) >= 3
                and change[0] == "status"
                and str(change[1]) != str(change[2])
            ):
                from_status = str(change[1])
                to_status = str(change[2])
                note = consume_matching_comment(from_status, to_status)
                if to_status == "Resolved" and not note:
                    note = resolution_text
                entries.append(
                    {
                        "event_type": "status_change",
                        "from_status": from_status,
                        "to_status": to_status,
                        "timestamp": str(version.get("creation") or ""),
                        "note": note,
                        "source": "frappe_version",
                    }
                )

    # Fallback for structured comments that do not have a matching Version row.
    for item in parsed_comments:
        if item["used"]:
            continue
        note = item["note"]
        if item["to_status"] == "Resolved" and not note:
            note = resolution_text
        entries.append(
            {
                "event_type": "status_change",
                "from_status": item["from_status"],
                "to_status": item["to_status"],
                "timestamp": item["timestamp"],
                "note": note,
                "source": "frappe_comment",
            }
        )

    # Keep creation event first and sort subsequent transitions chronologically.
    entries = [entries[0], *sorted(entries[1:], key=lambda e: str(e.get("timestamp") or ""))]

    # Guard: ensure the final timeline status matches the live ticket status.
    if entries[-1]["to_status"] != current_status:
        entries.append(
            {
                "event_type": "status_change",
                "from_status": entries[-1]["to_status"],
                "to_status": current_status,
                "timestamp": str(ticket.get("modified") or created_at),
                "note": resolution_text if current_status == "Resolved" else "Status synced from Frappe Helpdesk.",
                "source": "frappe_sync",
            }
        )

    return entries


def normalize_ticket(raw: dict[str, Any]) -> dict[str, Any]:
    """Map a Frappe HD Ticket record into our clean API response shape."""
    status = str(raw.get("status") or "Open")
    resolution_note = strip_html(raw.get("resolution_details")) or None
    return {
        "id": str(raw.get("name") or ""),
        "subject": str(raw.get("subject") or ""),
        "description": strip_html(raw.get("description")),
        "reporter_email": str(raw.get("raised_by") or ""),
        "category": str(raw.get("ticket_type") or "Other"),
        "priority": str(raw.get("priority") or "Medium"),
        "status": status,
        "allowed_next_statuses": list(ALLOWED_TRANSITIONS.get(status, [])),
        "resolution_note": resolution_note,
        "resolution_date": str(raw["resolution_date"]) if raw.get("resolution_date") else None,
        "created_at": str(raw.get("creation") or ""),
        "updated_at": str(raw.get("modified") or ""),
    }


class FrappeHelpdeskClient:
    """Thin HTTP client wrapping Frappe's REST resource API."""

    def __init__(self, settings: Settings, transport: httpx.AsyncBaseTransport | None = None):
        self.settings = settings
        self.base_url = settings.frappe_url.rstrip("/")
        self.transport = transport

    def _headers(self, *, authenticated: bool = True) -> dict[str, str]:
        headers = {
            "Accept": "application/json",
            "Content-Type": "application/json",
            "Host": self.settings.frappe_site_host,
        }
        if authenticated:
            if not self.settings.has_frappe_credentials:
                raise FrappeConfigError(
                    "Frappe API credentials are not configured in backend/.env. "
                    "Set FRAPPE_API_KEY and FRAPPE_API_SECRET."
                )
            headers["Authorization"] = (
                f"token {self.settings.frappe_api_key.strip()}:{self.settings.frappe_api_secret.strip()}"
            )
        return headers

    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
        authenticated: bool = True,
    ) -> dict[str, Any]:
        url = f"{self.base_url}{path}"
        headers = self._headers(authenticated=authenticated)
        try:
            async with httpx.AsyncClient(
                timeout=self.settings.frappe_timeout_seconds,
                transport=self.transport,
            ) as client:
                response = await client.request(
                    method,
                    url,
                    headers=headers,
                    params=params,
                    json=json_body,
                )
        except httpx.RequestError as exc:
            raise FrappeUnavailableError(
                f"Cannot reach Frappe Helpdesk at {self.base_url}. "
                "Make sure the Docker containers are running."
            ) from exc

        if response.status_code == 404:
            raise FrappeNotFoundError("Ticket not found in Frappe Helpdesk.")
        if response.status_code in (401, 403):
            raise FrappeRejectedError(
                "Frappe Helpdesk rejected API credentials (HTTP "
                f"{response.status_code}). Check FRAPPE_API_KEY and FRAPPE_API_SECRET in backend/.env."
            )
        if response.status_code >= 400:
            raise FrappeRejectedError(_extract_frappe_message(response))

        try:
            payload = response.json()
        except ValueError as exc:
            raise FrappeRejectedError("Frappe Helpdesk returned an invalid JSON response.") from exc

        if not isinstance(payload, dict):
            return {"data": payload}
        return payload

    async def ping(self) -> bool:
        """Return True if Frappe responds to its public ping endpoint."""
        try:
            await self._request("GET", "/api/method/ping", authenticated=False)
            return True
        except FrappeError:
            return False

    async def ensure_reference_data(self) -> None:
        """Ensure 'In Progress' status, priorities, and campus categories exist in Frappe."""
        # Frappe Helpdesk only ships Open/Replied/Resolved/Closed, so add In Progress explicitly.
        try:
            await self._request("GET", "/api/resource/HD%20Ticket%20Status/In%20Progress")
        except FrappeNotFoundError:
            await self._request(
                "POST",
                "/api/resource/HD%20Ticket%20Status",
                json_body={
                    "label_agent": "In Progress",
                    "label_customer": "In Progress",
                    "color": "Blue",
                    "enabled": 1,
                    "category": "Open",
                    "order": 2,
                },
            )

        for priority in ALLOWED_PRIORITIES:
            encoded = quote(priority, safe="")
            try:
                await self._request("GET", f"/api/resource/HD%20Ticket%20Priority/{encoded}")
            except FrappeNotFoundError:
                await self._request(
                    "POST",
                    "/api/resource/HD%20Ticket%20Priority",
                    json_body={"name": priority},
                )

        for category in ALLOWED_CATEGORIES:
            encoded = quote(category, safe="")
            try:
                await self._request("GET", f"/api/resource/HD%20Ticket%20Type/{encoded}")
            except FrappeNotFoundError:
                await self._request(
                    "POST",
                    "/api/resource/HD%20Ticket%20Type",
                    json_body={"name": category, "is_enabled": 1},
                )

    async def list_tickets(self) -> list[dict[str, Any]]:
        payload = await self._request(
            "GET",
            "/api/resource/HD%20Ticket",
            params={
                "fields": json.dumps(TICKET_FIELDS),
                "order_by": "modified desc",
                "limit_page_length": 500,
            },
        )
        rows = payload.get("data")
        return rows if isinstance(rows, list) else []

    async def get_ticket_raw(self, ticket_id: str) -> dict[str, Any]:
        encoded = quote(ticket_id, safe="")
        payload = await self._request("GET", f"/api/resource/HD%20Ticket/{encoded}")
        data = payload.get("data")
        if not isinstance(data, dict):
            raise FrappeNotFoundError("Ticket not found in Frappe Helpdesk.")
        return data

    async def get_ticket_versions(self, ticket_id: str) -> list[dict[str, Any]]:
        payload = await self._request(
            "GET",
            "/api/resource/Version",
            params={
                "fields": json.dumps(["name", "data", "creation", "owner"]),
                "filters": json.dumps(
                    [["ref_doctype", "=", "HD Ticket"], ["docname", "=", ticket_id]]
                ),
                "order_by": "creation asc",
                "limit_page_length": 200,
            },
        )
        rows = payload.get("data")
        return rows if isinstance(rows, list) else []

    async def get_ticket_comments(self, ticket_id: str) -> list[dict[str, Any]]:
        payload = await self._request(
            "GET",
            "/api/resource/Comment",
            params={
                "fields": json.dumps(["name", "content", "comment_type", "creation", "owner"]),
                "filters": json.dumps(
                    [
                        ["reference_doctype", "=", "HD Ticket"],
                        ["reference_name", "=", ticket_id],
                        ["comment_type", "=", "Info"],
                    ]
                ),
                "order_by": "creation asc",
                "limit_page_length": 200,
            },
        )
        rows = payload.get("data")
        return rows if isinstance(rows, list) else []

    async def add_info_comment(self, ticket_id: str, content: str) -> dict[str, Any]:
        payload = await self._request(
            "POST",
            "/api/resource/Comment",
            json_body={
                "comment_type": "Info",
                "reference_doctype": "HD Ticket",
                "reference_name": ticket_id,
                "content": content,
            },
        )
        return payload.get("data") if isinstance(payload.get("data"), dict) else {}

    async def create_ticket(
        self,
        *,
        subject: str,
        description: str,
        reporter_email: str,
        category: str,
        priority: str,
    ) -> dict[str, Any]:
        payload = await self._request(
            "POST",
            "/api/resource/HD%20Ticket",
            json_body={
                "subject": subject,
                "description": description,
                "raised_by": reporter_email,
                "ticket_type": category,
                "priority": priority,
                "status": "Open",
            },
        )
        data = payload.get("data")
        if not isinstance(data, dict):
            raise FrappeRejectedError("Frappe did not return the created ticket.")
        return data

    async def update_ticket(self, ticket_id: str, fields: dict[str, Any]) -> dict[str, Any]:
        encoded = quote(ticket_id, safe="")
        payload = await self._request(
            "PUT",
            f"/api/resource/HD%20Ticket/{encoded}",
            json_body=fields,
        )
        data = payload.get("data")
        if not isinstance(data, dict):
            raise FrappeRejectedError("Frappe did not return the updated ticket.")
        return data

    async def get_ticket_detail(self, ticket_id: str) -> dict[str, Any]:
        raw = await self.get_ticket_raw(ticket_id)
        versions = await self.get_ticket_versions(ticket_id)
        comments = await self.get_ticket_comments(ticket_id)
        normalized = normalize_ticket(raw)
        normalized["history"] = build_ticket_history(raw, versions, comments)
        return normalized
