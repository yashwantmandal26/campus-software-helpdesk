# Campus Software Helpdesk

Internal campus ticket tracker built for the **IIT Bombay – Application Software Centre (ASC) Software Developer Intern (2026–27)** assignment.

Students and faculty report software issues (MATLAB license errors, VPN crashes, lab PC problems, installation requests), and IT staff move them through a fixed status workflow.

![Campus Software Helpdesk Dashboard](docs/dashboard.png)

---

## Architecture (3-Layer Flow)

```text
React JS Frontend (localhost:5173)
        |  HTTP JSON (/api/*) via Vite dev proxy
        v
Python FastAPI Backend (localhost:8001)
  - Validates inputs and returns HTTP 400 on bad data
  - Enforces status flow: Open -> In Progress -> Resolved
  - Requires a non-blank resolution note before resolving
  - Builds ticket history from Frappe logs
        |  REST API + Host: helpdesk.localhost + Token Auth (server-to-server)
        v
Frappe Helpdesk in Docker (localhost:8000)
  - MariaDB 10.8 + Redis + Frappe v15 Helpdesk (`HD Ticket`, `Version`, `Comment`)
  - Only data store (no SQLite, Postgres, or MongoDB)
```

The browser never talks to Frappe Helpdesk directly. Every read, write, edit, and status change goes through FastAPI.

### Ports
| Service | Port | Role |
|---|---|---|
| React (Vite) | `5173` | Web UI (proxies `/api` to FastAPI) |
| FastAPI | `8001` | Validation and API layer (docs at `/docs`) |
| Frappe Helpdesk | `8000` | System of Record in Docker |

---

## Tested Versions & Commit IDs

Captured from the running Docker environment on January 1, 2027:

| Component | Version | Branch / Tag | Git Commit ID |
|---|---|---|---|
| Frappe Framework | `15.133.1` | `version-15` | `ca31a75b8167ebee39522e189c6e44015534a615` |
| Frappe Helpdesk | `1.32.0` | `main` | `0503116a499ed38fcf290c3f270753f1fdd0c6ad` |
| Telephony (required app) | `0.0.1` | `develop` | `ce3eed5283b4145c4d9fd9e79f3fc24aff0a5896` |
| Bench CLI | `5.32.0` | — | — |
| Python (Frappe container) | `3.14.11` | `frappe/bench:latest` | — |
| MariaDB | `10.8.8-MariaDB` | `mariadb:10.8` | — |
| Redis | `8.12.2` | `redis:alpine` | — |

---

## Repository Layout

```text
campus-software-helpdesk/
├── .gitattributes             # Keeps *.sh files LF-encoded on Windows clones
├── .gitignore                 # Excludes .env, node_modules, .venv, __pycache__, dist
├── backend/
│   ├── .env.example
│   ├── requirements.txt
│   ├── app/
│   │   ├── config.py          # Env settings
│   │   ├── validation.py      # Non-blank, email, and status transition rules
│   │   ├── schemas.py         # Pydantic request/response models
│   │   ├── frappe_client.py   # Async httpx client and history builder
│   │   ├── main.py            # FastAPI routes and HTTP 400 error handler
│   │   └── seed_data.py       # Reference setup and sample tickets
│   └── tests/
│       └── test_api.py        # pytest suite (mocked Frappe REST store)
├── frontend/
│   ├── index.html
│   ├── package.json
│   ├── vite.config.js         # Proxies /api -> http://127.0.0.1:8001
│   └── src/
│       ├── api.js             # Fetch wrapper for FastAPI only
│       ├── utils.js           # Date formatting and status helpers
│       ├── styles.css         # Styles and CSS variables
│       ├── App.jsx            # Dashboard, filters, search, and modal state
│       └── components/
│           ├── StatusBadge.jsx
│           ├── NewTicketModal.jsx
│           └── TicketDetailView.jsx
├── frappe/
│   ├── docker-compose.yml     # MariaDB, Redis, and Frappe Bench services
│   └── init.sh                # First-boot Frappe v15 + Helpdesk setup
├── docs/
│   └── dashboard.png          # Desktop dashboard screenshot
├── AI_USAGE.md                # AI usage log (2 entries)
└── README.md
```

---

## Local Setup (Windows 11)

### Prerequisites
- Git
- Hardware virtualization (Intel VT-x / AMD-V) enabled in BIOS/UEFI
- WSL 2 (`wsl --install --no-distribution` in Administrator PowerShell, then reboot once)
- Docker Desktop running with the WSL 2 backend
- Python 3.12+
- Node.js 20+ and `npm`

### 0. Clone the Repository

```powershell
git clone https://github.com/yashwantmandal26/campus-software-helpdesk.git
cd campus-software-helpdesk
```

### 1. Start Frappe Helpdesk (Docker)

```powershell
cd frappe
docker compose up -d
```

First boot takes several minutes while Bench installs Frappe v15, `telephony`, and `helpdesk`. Follow progress with:

```powershell
docker compose logs -f frappe
```

Later restarts reuse the `bench-data` and `mariadb-data` volumes and skip setup once `.helpdesk_ready` exists.

> **MariaDB TLS note:** `frappe/bench:latest` bundles MariaDB client `11.8.x`, which requires TLS by default, while `mariadb:10.8` runs without TLS on the private Docker network. `frappe/init.sh` writes `/home/frappe/.my.cnf` with `ssl = 0` so `bench new-site` connects without errors.

Open Frappe Desk at `http://helpdesk.localhost:8000/app` (`Administrator` / `admin`).

### 2. Configure Private Frappe API Access & Start FastAPI

API keys stay strictly in the gitignored `backend/.env` file. The browser never receives them.

1. In Frappe Desk, open **User List → Administrator**.
2. Expand **API Access** and click **Generate Keys**.
3. Copy the **API Key** and **API Secret** (shown once).

```powershell
cd ..\backend
Copy-Item .env.example .env
```

Fill in `backend/.env` (only `.env.example` is committed to Git):
```env
FRAPPE_URL=http://127.0.0.1:8000
FRAPPE_SITE_HOST=helpdesk.localhost
FRAPPE_API_KEY=<your_api_key>
FRAPPE_API_SECRET=<your_api_secret>
```

FastAPI sends `Host: helpdesk.localhost` and `Authorization: token <key>:<secret>` on every call to `http://127.0.0.1:8000`, so you do not need to edit the Windows `hosts` file.

Install dependencies, create reference data + 8 sample tickets (idempotent), and start the server on port `8001`:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m app.seed_data
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8001
```

*(Pass `--setup-only` to `app.seed_data` to create reference records without sample tickets.)*

Check `http://127.0.0.1:8001/api/health` — it should return `"status": "ok"` and `"frappe_reachable": true`.

### 3. Start React Frontend

In a second terminal:
```powershell
cd frontend
npm install
npm run dev
```

Open `http://127.0.0.1:5173`.

---

## Configuring `In Progress` in Frappe

Frappe Helpdesk ships with four default `HD Ticket Status` records: `Open`, `Replied`, `Resolved`, and `Closed`. **`In Progress` is not included by default.**

`backend/app/seed_data.py` (`ensure_reference_data()`) creates it idempotently over the Frappe REST API:
- DocType: `HD Ticket Status`
- `label_agent` / `label_customer`: `"In Progress"`
- `color`: `"Blue"`, `enabled`: `1`, `category`: `"Open"`, `order`: `2`

It also creates the 6 campus software categories as `HD Ticket Type` records (`Software Installation`, `License / Activation`, `VPN / Network`, `Lab PC Issue`, `Crash / Bug`, `Other`).

---

## API Endpoints & Validation

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/health` | FastAPI + Frappe connectivity status |
| `GET` | `/api/meta` | Allowed statuses, transitions, priorities, categories |
| `GET` | `/api/tickets` | List tickets (`status`, `priority`, `category`, `search`) + counts |
| `POST` | `/api/tickets` | Create ticket (always starts as `Open`) |
| `GET` | `/api/tickets/{id}` | Ticket detail and status history |
| `PATCH` | `/api/tickets/{id}` | Edit details (rejects `status` field) |
| `PATCH` | `/api/tickets/{id}/status` | Transition status (`Open` → `In Progress` → `Resolved`) |

All validation errors return **HTTP 400** (FastAPI's default `422` is overridden) with `detail` and field-level `errors`:
- Required fields (`subject`, `description`, `reporter_email`, `category`, `priority`) must be present and non-blank.
- `reporter_email` must be a valid email address.
- Skipping `Open` → `Resolved`, repeating the current status, moving backward, or passing `status` to `PATCH /api/tickets/{id}` is rejected.
- Moving to `Resolved` requires a non-blank `resolution_note`.

### Status & History Consistency on Write Failures
1. **Before writing:** FastAPI fetches the current ticket from Frappe and validates the transition and note. If validation fails (`400`), nothing is written.
2. **Write order:** FastAPI updates `HD Ticket` first (`PUT /api/resource/HD Ticket/{id}`). If Frappe rejects the call or is unreachable (`502`/`503`), no `Comment` is created and the ticket keeps its old status.
3. **Frappe Version log:** `HD Ticket` has `track_changes: 1`, so Frappe saves a `Version` diff inside the same save transaction as the status update. Even if the follow-up `Info` `Comment` call fails, `build_ticket_history()` still picks up the transition from `Version` (and `resolution_details` on the ticket).
4. **Sync guard:** When assembling `history`, FastAPI combines the creation event, chronological `Version` diffs, and transition `Comment` notes without duplicates. If the last history status differs from the live ticket status (for example after a manual edit in Frappe Desk), it appends a `frappe_sync` entry so the timeline matches.

---

## Manual Verification Checklist

1. **Create a ticket and check validation:**
   - At `http://127.0.0.1:5173`, click **New Ticket**, submit empty, and confirm HTTP `400` inline errors appear for Subject, Reporter Email, and Description.
   - Enter `bad-email` and submit — confirm the HTTP `400` email error.
   - Submit valid details — confirm the new ticket starts in `Open` with 1 timeline entry (`Ticket created as Open`).
2. **Filter and search:**
   - Click the status count tabs (`All`, `Open`, `In Progress`, `Resolved`) above the search bar and confirm counts and rows match.
   - Filter by category (e.g., `License / Activation`), priority, and search text (e.g., `MATLAB`).
3. **Complete `Open` → `In Progress` → `Resolved`:**
   - On an `Open` ticket, click **Move to In Progress** and confirm the badge updates.
   - On an `In Progress` ticket, enter a non-blank resolution note and click **Mark as Resolved** — confirm the green Resolved box shows the note.
4. **Check persisted history and timestamps:**
   - Refresh the page and reopen the resolved ticket — confirm all 3 entries (`Open`, `Open → In Progress`, `In Progress → Resolved`) with timestamps persist.
   - Open the same ticket in Frappe Desk (`http://helpdesk.localhost:8000/app/hd-ticket`) and confirm status, `resolution_details`, and activity logs match.
5. **Confirm invalid transitions and blank notes are rejected:**
   - In `http://127.0.0.1:8001/docs` (or `curl`), call `PATCH /api/tickets/{open_id}/status` with `{"status": "Resolved", "resolution_note": "skip"}` and confirm HTTP `400`.
   - On an `In Progress` ticket in the UI, click **Mark as Resolved** with a blank note and confirm the HTTP `400` inline error.

---

## Automated Checks

```powershell
cd backend
.\.venv\Scripts\pytest.exe -v

cd ..\frontend
npm run build
```

---

## Out of Scope
- No login, user accounts, or auth UI
- No email, SMS, or push notifications (`mute_emails 1` is set in Frappe)
- No SLA timers or escalation rules
- No public or cloud deployment (local only)
- No separate database (PostgreSQL / MongoDB / SQLite)
