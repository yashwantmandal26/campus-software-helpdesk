# AI Usage Log

This log records how I used AI assistance while building **Campus Software Helpdesk** for the IIT Bombay – Application Software Centre (ASC) Software Developer Intern (2026–27) assignment.

---

## Entry 1 — Programming Task: Frappe Docker Setup, FastAPI API & History Sync
- **Tool:** Antigravity AI coding assistant
- **Date:** January 1, 2027
- **Representative prompt:**
  > *"Build the FastAPI backend connected to local Frappe Helpdesk in Docker with HTTP 400 validation, `Open -> In Progress -> Resolved` transitions, required resolution notes, and consistent ticket history."*
- **What I accepted, changed, and rejected:**
  - **Accepted:** The FastAPI module split (`config.py`, `validation.py`, `schemas.py`, `frappe_client.py`, `main.py`, `seed_data.py`), sending `Host: helpdesk.localhost` from the backend, mapping Pydantic errors to HTTP `400`, and the `pytest` suite using `httpx.MockTransport`.
  - **Changed:** When live Docker setup failed on `bench new-site` with `ERROR 2026` (MariaDB 11.8 client expecting TLS while `mariadb:10.8` ran without TLS), I reviewed the container logs and directed the assistant to add `/home/frappe/.my.cnf` (`ssl = 0`) to `frappe/init.sh`, switch the idempotency check to a `.helpdesk_ready` marker file (the old folder check skipped setup after a partial failure), and replace deprecated `--no-mariadb-socket` with `--mariadb-user-host-login-scope='%'`. Based on `frappe/helpdesk` source checks, we also added the missing `In Progress` status and `telephony` dependency.
  - **Rejected:** I kept the backend free of SQLite/Postgres/MongoDB, login or user accounts, email/SMS notifications, and SLA timers.
- **How I verified it:**
  - Ran `backend/.venv/Scripts/pytest.exe -v` (5/5 passed).
  - Ran end-to-end API checks against the running Docker container (`frappe 15.133.1`, `helpdesk 1.32.0`) for ticket creation, filtering, HTTP `400` validation errors, rejecting `Open -> Resolved` and backward transitions, rejecting blank resolution notes, and confirming real Frappe `Version` + `Comment` rows matched the ticket status. Deleted the temporary test ticket (`#0010`) afterward.
- **Files:**
  - `frappe/docker-compose.yml`, `frappe/init.sh`
  - `backend/app/config.py`, `backend/app/validation.py`, `backend/app/schemas.py`, `backend/app/frappe_client.py`, `backend/app/main.py`, `backend/app/seed_data.py`
  - `backend/tests/test_api.py`
- **Where my own judgment changed the outcome:**
  - I kept the project strictly within scope (no extra database, auth, SLAs, or notifications) and chose to override FastAPI's default HTTP `422` responses with HTTP `400` field errors for consistent, predictable field-level error handling. Reviewing the live MariaDB TLS error and partial-site restart loop led me to require the `ssl = 0` fix and `.helpdesk_ready` marker instead of reusing the fragile upstream `init.sh`.

---

## Entry 2 — Non-Programming Task: Documentation, Reproducibility & Git Packaging
- **Tool:** Antigravity AI coding assistant
- **Date:** January 1, 2027
- **Representative prompt:**
  > *"Audit the repository for secrets, add exact reproducible setup steps and a manual verification checklist to README.md, and prepare concise demo notes for the walkthrough."*
- **What I accepted, changed, and rejected:**
  - **Accepted:** The plain `README.md` structure and the 5-step manual verification checklist for reviewers.
  - **Changed:** After checking the official assignment `.docx` and Git warnings, I directed the assistant to record the exact running Frappe/Helpdesk/Telephony versions and commit IDs in `README.md`, add a Step 0 `git clone` command, explain write-failure history consistency and `In Progress` configuration clearly, and add `.gitattributes` (`*.sh text eol=lf`) so `frappe/init.sh` stays LF-encoded on Windows clones. *(During browser preview, I also flagged a CSS cascade bug where mobile cards appeared under the desktop table so it could be corrected before submission.)*
  - **Rejected:** I rejected keeping `backend/.env` or temporary mock scripts in the repository, rejected decorative marketing fluff/buzzwords in the docs, and after GitHub blocked the first push over my personal email (`GH007`), I had the commit amended to use my GitHub `users.noreply.github.com` address.
- **How I verified it:**
  - Checked every file path, port (`5173`, `8001`, `8000`), and command listed in `README.md` against the actual repository.
  - Ran `git check-ignore`, staged-file secret scan (no matches), and verified the tracked file list on GitHub.
  - Confirmed `npm run build` and `pytest -v` stayed green and checked the rendered dashboard in a browser with zero console errors.
- **Files:**
  - `.gitattributes`, `.gitignore`, `README.md`, `AI_USAGE.md`
- **Where my own judgment changed the outcome:**
  - Checking the assignment rubric carefully led me to add exact Frappe/Helpdesk commit IDs, write-failure consistency notes, the manual verification checklist, and the Step 0 clone instructions. Spotting Git's CRLF warning on `init.sh` and GitHub's `GH007` email privacy error prevented a broken Windows clone and kept my personal email private.
