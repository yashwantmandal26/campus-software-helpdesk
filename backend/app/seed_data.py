"""Bootstrap Frappe reference data and seed realistic campus software tickets.

Usage:
    python -m app.seed_data --setup-only   # Create 'In Progress' status, priorities, categories
    python -m app.seed_data                # Run setup + insert sample tickets (idempotent)
"""

from __future__ import annotations

import argparse
import asyncio
import sys

from .config import get_settings
from .frappe_client import (
    FrappeError,
    FrappeHelpdeskClient,
    format_status_comment,
)

SAMPLE_TICKETS = [
    {
        "subject": "MATLAB R2025b floating license checkout failed (-96)",
        "description": (
            "Students in CC Lab 2 (Workstations 12 to 18) get FlexLM error -96 when "
            "launching MATLAB R2025b. Issue started after the morning lab reboot."
        ),
        "reporter_email": "arjun.mehta@iitb.ac.in",
        "category": "License / Activation",
        "priority": "High",
        "target_status": "Open",
    },
    {
        "subject": "Campus Cisco AnyConnect VPN crashes on Windows 11 after login",
        "description": (
            "After entering LDAP credentials and approving 2FA, AnyConnect closes "
            "with 'VPN service terminated unexpectedly' on Windows 11 24H2."
        ),
        "reporter_email": "priya.nair@iitb.ac.in",
        "category": "VPN / Network",
        "priority": "High",
        "target_status": "In Progress",
        "progress_note": "Reproduced on Windows 11 test laptop; testing updated AnyConnect 4.10 MR8 installer.",
    },
    {
        "subject": "Request to install QGIS 3.38 on Civil Dept GIS Lab PCs",
        "description": (
            "Please install QGIS 3.38 LTR along with GRASS plugins on all 25 PCs in "
            "the Civil Engineering GIS Lab before next week's CE-304 practical."
        ),
        "reporter_email": "prof.deshmukh@iitb.ac.in",
        "category": "Software Installation",
        "priority": "Medium",
        "target_status": "Open",
    },
    {
        "subject": "ANSYS Workbench license expired on Mechanical CAD Lab server",
        "description": (
            "ANSYS Fluent shows 'License for fluent expires in 0 days' on CAD Lab "
            "terminals M-01 to M-15, blocking final-year BTech simulations."
        ),
        "reporter_email": "rohan.kulkarni@iitb.ac.in",
        "category": "License / Activation",
        "priority": "Urgent",
        "target_status": "In Progress",
        "progress_note": "Contacted license server admin; updated .lic file received and staged for restart.",
    },
    {
        "subject": "Python venv pip install fails behind campus proxy on Lab PC 07",
        "description": (
            "Running `pip install numpy pandas` inside CS-101 Lab PC 07 times out "
            "with SSLError because the system certificate bundle is outdated."
        ),
        "reporter_email": "sneha.iyer@iitb.ac.in",
        "category": "Lab PC Issue",
        "priority": "Medium",
        "target_status": "Resolved",
        "progress_note": "Checked proxy environment variables and CA certificate store on Lab PC 07.",
        "resolution_note": (
            "Updated Windows root CA bundle, configured pip.ini with the campus proxy "
            "URL, and verified `pip install numpy` succeeds cleanly."
        ),
    },
    {
        "subject": "Overleaf / TeX Live compiler missing IEEEtran.cls on Hostel 4 terminal",
        "description": (
            "Local TeXstudio on Hostel 4 study room PC fails to compile IEEE journal "
            "template citing missing `IEEEtran.cls` and `algorithm2e.sty`."
        ),
        "reporter_email": "kabir.sharma@iitb.ac.in",
        "category": "Software Installation",
        "priority": "Low",
        "target_status": "Resolved",
        "progress_note": "Verified installed MiKTeX package list on the study room workstation.",
        "resolution_note": (
            "Installed `IEEEtran` and `algorithm2e` via TeX Live Manager and ran "
            "`mktexlsr`. Tested sample conference paper compilation."
        ),
    },
    {
        "subject": "VS Code Remote-SSH freezes when connecting to HPC login node",
        "description": (
            "After entering password, VS Code hangs on 'Setting up SSH Host: Downloading "
            "VS Code Server' and disconnects after 60 seconds."
        ),
        "reporter_email": "ananya.verma@iitb.ac.in",
        "category": "Crash / Bug",
        "priority": "Medium",
        "target_status": "Open",
    },
    {
        "subject": "SolidWorks 2025 graphic viewport flickering on dual-monitor lab PCs",
        "description": (
            "Zooming or rotating 3D assemblies causes black frames on Design Lab PC-04 "
            "and PC-09 since the latest Windows display driver update."
        ),
        "reporter_email": "vikram.joshi@iitb.ac.in",
        "category": "Lab PC Issue",
        "priority": "High",
        "target_status": "In Progress",
        "progress_note": "Verified issue is caused by NVIDIA driver 560.xx; rolling back to certified Quadro driver.",
    },
]


async def run_seed(setup_only: bool) -> int:
    settings = get_settings()
    client = FrappeHelpdeskClient(settings)

    print(f"[seed] Checking Frappe Helpdesk at {settings.frappe_url} (Host: {settings.frappe_site_host})...")
    if not await client.ping():
        print("[seed] ERROR: Frappe Helpdesk is not reachable. Start Docker in frappe/ first.")
        return 1
    if not settings.has_frappe_credentials:
        print("[seed] ERROR: Set FRAPPE_API_KEY and FRAPPE_API_SECRET in backend/.env first.")
        return 1

    print("[seed] Ensuring 'In Progress' status, priorities, and campus categories exist...")
    await client.ensure_reference_data()
    if setup_only:
        print("[seed] Reference data setup complete.")
        return 0

    existing = await client.list_tickets()
    existing_subjects = {str(row.get("subject") or "").strip().lower() for row in existing}

    created_count = 0
    skipped_count = 0

    for item in SAMPLE_TICKETS:
        if item["subject"].strip().lower() in existing_subjects:
            skipped_count += 1
            print(f"[seed] SKIP (exists): {item['subject']}")
            continue

        created = await client.create_ticket(
            subject=item["subject"],
            description=item["description"],
            reporter_email=item["reporter_email"],
            category=item["category"],
            priority=item["priority"],
        )
        ticket_id = str(created["name"])

        if item["target_status"] in ("In Progress", "Resolved"):
            await client.update_ticket(ticket_id, {"status": "In Progress"})
            await client.add_info_comment(
                ticket_id,
                format_status_comment("Open", "In Progress", item.get("progress_note")),
            )

        if item["target_status"] == "Resolved":
            resolution_note = str(item["resolution_note"])
            await client.update_ticket(
                ticket_id,
                {"status": "Resolved", "resolution_details": resolution_note},
            )
            await client.add_info_comment(
                ticket_id,
                format_status_comment("In Progress", "Resolved", resolution_note),
            )

        created_count += 1
        print(f"[seed] CREATED {ticket_id} [{item['target_status']}]: {item['subject']}")

    print(f"[seed] Done. Created: {created_count}, Skipped: {skipped_count}.")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed Frappe Helpdesk with campus software tickets.")
    parser.add_argument(
        "--setup-only",
        action="store_true",
        help="Only create required HD Ticket Status, Priority, and Type reference records.",
    )
    args = parser.parse_args()
    try:
        code = asyncio.run(run_seed(setup_only=args.setup_only))
    except FrappeError as exc:
        print(f"[seed] ERROR: {exc}")
        code = 1
    sys.exit(code)


if __name__ == "__main__":
    main()
