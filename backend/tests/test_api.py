"""Automated tests for FastAPI validation, strict state transitions, and Frappe history sync.

Uses an in-memory httpx.MockTransport simulating Frappe Helpdesk's REST API
(including automatic Version tracking on track_changes=1) so the middleware
contract can be verified deterministically without needing Docker running.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from urllib.parse import unquote

import httpx
from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.frappe_client import FrappeHelpdeskClient
from app.main import app, get_frappe_client


class FakeFrappeStore:
    """Minimal in-memory simulation of Frappe Helpdesk REST endpoints."""

    def __init__(self) -> None:
        self.tickets: dict[str, dict] = {}
        self.versions: list[dict] = []
        self.comments: list[dict] = []
        self._ticket_seq = 0
        self._version_seq = 0
        self._comment_seq = 0
        self._clock_step = 0

    def _next_ts(self) -> str:
        self._clock_step += 1
        return f"2027-01-01 10:00:{self._clock_step:02d}.000000"

    def handle(self, request: httpx.Request) -> httpx.Response:
        assert request.headers.get("Host") == "helpdesk.localhost"
        path = unquote(request.url.path)

        if path == "/api/method/ping":
            return httpx.Response(200, json={"message": "pong"})

        assert request.headers.get("Authorization") == "token test_key:test_secret"

        if path == "/api/resource/HD Ticket" and request.method == "GET":
            return httpx.Response(200, json={"data": list(self.tickets.values())})

        if path == "/api/resource/HD Ticket" and request.method == "POST":
            body = json.loads(request.content.decode())
            self._ticket_seq += 1
            name = f"{self._ticket_seq:04d}"
            ts = self._next_ts()
            record = {
                "name": name,
                "subject": body["subject"],
                "description": body.get("description", ""),
                "raised_by": body.get("raised_by", ""),
                "ticket_type": body.get("ticket_type", "Other"),
                "priority": body.get("priority", "Medium"),
                "status": body.get("status", "Open"),
                "resolution_details": body.get("resolution_details"),
                "resolution_date": None,
                "creation": ts,
                "modified": ts,
            }
            self.tickets[name] = record
            return httpx.Response(200, json={"data": record})

        if path.startswith("/api/resource/HD Ticket/") and request.method == "GET":
            ticket_id = path.rsplit("/", 1)[-1]
            if ticket_id not in self.tickets:
                return httpx.Response(404, json={"message": "Not found"})
            return httpx.Response(200, json={"data": self.tickets[ticket_id]})

        if path.startswith("/api/resource/HD Ticket/") and request.method == "PUT":
            ticket_id = path.rsplit("/", 1)[-1]
            if ticket_id not in self.tickets:
                return httpx.Response(404, json={"message": "Not found"})
            body = json.loads(request.content.decode())
            record = self.tickets[ticket_id]
            changed = []
            for key, value in body.items():
                old_value = record.get(key)
                if old_value != value:
                    changed.append([key, old_value, value])
                    record[key] = value
            ts = self._next_ts()
            record["modified"] = ts
            if record.get("status") == "Resolved" and not record.get("resolution_date"):
                record["resolution_date"] = datetime.now(timezone.utc).isoformat()
            if changed:
                self._version_seq += 1
                self.versions.append(
                    {
                        "name": f"VER-{self._version_seq:04d}",
                        "ref_doctype": "HD Ticket",
                        "docname": ticket_id,
                        "data": json.dumps({"changed": changed}),
                        "creation": ts,
                        "owner": "Administrator",
                    }
                )
            return httpx.Response(200, json={"data": record})

        if path == "/api/resource/Version" and request.method == "GET":
            filters = json.loads(request.url.params.get("filters", "[]"))
            docname = next((f[2] for f in filters if f[0] == "docname"), None)
            rows = [v for v in self.versions if v["docname"] == docname]
            return httpx.Response(200, json={"data": rows})

        if path == "/api/resource/Comment" and request.method == "GET":
            filters = json.loads(request.url.params.get("filters", "[]"))
            ref_name = next((f[2] for f in filters if f[0] == "reference_name"), None)
            rows = [c for c in self.comments if c["reference_name"] == ref_name]
            return httpx.Response(200, json={"data": rows})

        if path == "/api/resource/Comment" and request.method == "POST":
            body = json.loads(request.content.decode())
            self._comment_seq += 1
            record = {
                "name": f"CMT-{self._comment_seq:04d}",
                "content": body["content"],
                "comment_type": body["comment_type"],
                "reference_doctype": body["reference_doctype"],
                "reference_name": body["reference_name"],
                "creation": self._next_ts(),
                "owner": "Administrator",
            }
            self.comments.append(record)
            return httpx.Response(200, json={"data": record})

        return httpx.Response(404, json={"message": f"Unhandled fake route: {request.method} {path}"})


def make_test_client() -> tuple[TestClient, FakeFrappeStore]:
    store = FakeFrappeStore()
    settings = Settings(
        frappe_url="http://127.0.0.1:8000",
        frappe_site_host="helpdesk.localhost",
        frappe_api_key="test_key",
        frappe_api_secret="test_secret",
    )
    transport = httpx.MockTransport(store.handle)
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_frappe_client] = lambda: FrappeHelpdeskClient(
        settings, transport=transport
    )
    return TestClient(app), store


VALID_PAYLOAD = {
    "subject": "MATLAB license error -96 in CC Lab 2",
    "description": "Students cannot launch MATLAB after lab reboot.",
    "reporter_email": "student@iitb.ac.in",
    "category": "License / Activation",
    "priority": "High",
}


def test_health_and_meta() -> None:
    client, _ = make_test_client()
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"
    assert health.json()["frappe_reachable"] is True

    meta = client.get("/api/meta")
    assert meta.status_code == 200
    assert meta.json()["statuses"] == ["Open", "In Progress", "Resolved"]
    assert meta.json()["transitions"] == {
        "Open": ["In Progress"],
        "In Progress": ["Resolved"],
        "Resolved": [],
    }


def test_validation_returns_http_400_for_blank_missing_and_bad_email() -> None:
    client, _ = make_test_client()

    r1 = client.post("/api/tickets", json={**VALID_PAYLOAD, "subject": "   "})
    assert r1.status_code == 400
    assert "blank" in r1.json()["detail"].lower()

    missing = {k: v for k, v in VALID_PAYLOAD.items() if k != "description"}
    r2 = client.post("/api/tickets", json=missing)
    assert r2.status_code == 400
    assert "required" in r2.json()["detail"].lower()

    for bad_email in ("plainaddress", "a@b", "a@.com", "a@b..com", "a b@iitb.ac.in"):
        res = client.post("/api/tickets", json={**VALID_PAYLOAD, "reporter_email": bad_email})
        assert res.status_code == 400, f"Expected 400 for {bad_email}"
        assert "valid email" in res.json()["detail"].lower()


def test_strict_status_workflow_and_history_consistency() -> None:
    client, store = make_test_client()

    # Create -> always starts Open
    created = client.post("/api/tickets", json=VALID_PAYLOAD)
    assert created.status_code == 201
    ticket = created.json()
    tid = ticket["id"]
    assert ticket["status"] == "Open"
    assert ticket["allowed_next_statuses"] == ["In Progress"]
    assert [e["to_status"] for e in ticket["history"]] == ["Open"]

    # Skip Open -> Resolved must fail with HTTP 400
    skip = client.patch(
        f"/api/tickets/{tid}/status",
        json={"status": "Resolved", "resolution_note": "Trying to skip"},
    )
    assert skip.status_code == 400
    assert "cannot skip directly" in skip.json()["detail"].lower()

    # Same status Open -> Open must fail with HTTP 400
    same = client.patch(f"/api/tickets/{tid}/status", json={"status": "Open"})
    assert same.status_code == 400

    # Status change via general PATCH must fail with HTTP 400
    bypass = client.patch(f"/api/tickets/{tid}", json={"status": "In Progress"})
    assert bypass.status_code == 400

    # Valid Open -> In Progress
    prog = client.patch(f"/api/tickets/{tid}/status", json={"status": "In Progress"})
    assert prog.status_code == 200
    assert prog.json()["status"] == "In Progress"
    assert [e["to_status"] for e in prog.json()["history"]] == ["Open", "In Progress"]

    # Backward In Progress -> Open must fail with HTTP 400
    back = client.patch(f"/api/tickets/{tid}/status", json={"status": "Open"})
    assert back.status_code == 400

    # Resolve without note or blank note must fail with HTTP 400
    no_note = client.patch(f"/api/tickets/{tid}/status", json={"status": "Resolved"})
    assert no_note.status_code == 400
    assert "resolution note is required" in no_note.json()["detail"].lower()

    blank_note = client.patch(
        f"/api/tickets/{tid}/status",
        json={"status": "Resolved", "resolution_note": "   "},
    )
    assert blank_note.status_code == 400
    assert "resolution note is required" in blank_note.json()["detail"].lower()

    # Valid In Progress -> Resolved with note
    res = client.patch(
        f"/api/tickets/{tid}/status",
        json={"status": "Resolved", "resolution_note": "Restarted FlexLM daemon and verified checkout."},
    )
    assert res.status_code == 200
    resolved = res.json()
    assert resolved["status"] == "Resolved"
    assert resolved["allowed_next_statuses"] == []
    assert resolved["resolution_note"] == "Restarted FlexLM daemon and verified checkout."
    assert [e["to_status"] for e in resolved["history"]] == ["Open", "In Progress", "Resolved"]
    assert resolved["history"][-1]["note"] == "Restarted FlexLM daemon and verified checkout."
    assert resolved["history"][-1]["to_status"] == resolved["status"]

    # Resolved -> In Progress / Open must fail with HTTP 400
    for target in ("Open", "In Progress"):
        reopen = client.patch(f"/api/tickets/{tid}/status", json={"status": target})
        assert reopen.status_code == 400

    # Confirm Frappe store recorded both Version diffs and Info comments cleanly
    assert len(store.versions) == 2
    assert len(store.comments) == 2


def test_list_filters_and_update_fields() -> None:
    client, _ = make_test_client()
    t1 = client.post("/api/tickets", json=VALID_PAYLOAD).json()
    client.post(
        "/api/tickets",
        json={
            "subject": "VPN crash on Windows",
            "description": "AnyConnect terminates after 2FA.",
            "reporter_email": "faculty@iitb.ac.in",
            "category": "VPN / Network",
            "priority": "Medium",
        },
    )
    client.patch(f"/api/tickets/{t1['id']}/status", json={"status": "In Progress"})

    r_prog = client.get("/api/tickets", params={"status": "In Progress"})
    assert r_prog.status_code == 200
    data = r_prog.json()
    assert len(data["tickets"]) == 1
    assert data["counts"] == {"total": 2, "open": 1, "in_progress": 1, "resolved": 0}

    r_search = client.get("/api/tickets", params={"search": "anyconnect"})
    assert r_search.status_code == 200
    assert len(r_search.json()["tickets"]) == 1

    r_bad = client.get("/api/tickets", params={"status": "Closed"})
    assert r_bad.status_code == 400

    upd = client.patch(f"/api/tickets/{t1['id']}", json={"priority": "Urgent"})
    assert upd.status_code == 200
    assert upd.json()["priority"] == "Urgent"

    empty_upd = client.patch(f"/api/tickets/{t1['id']}", json={})
    assert empty_upd.status_code == 400


def test_missing_ticket_returns_404_and_html_is_stripped() -> None:
    client, store = make_test_client()
    assert client.get("/api/tickets/9999").status_code == 404

    created = client.post("/api/tickets", json=VALID_PAYLOAD).json()
    store.tickets[created["id"]]["description"] = "<div class='ql-editor'><p>Line 1</p><p>Line 2</p></div>"
    fetched = client.get(f"/api/tickets/{created['id']}").json()
    assert fetched["description"] == "Line 1\nLine 2"
