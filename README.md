# Sitewatch

A web page monitoring app that checks selected pages on a schedule, compares each check with the previous snapshot, and shows meaningful text and screenshot changes in a dashboard.

## Features (Current Implementation)

### Core Features

- FastAPI backend with PostgreSQL persistence and Alembic migrations.
- Next.js App Router frontend built with TypeScript, Tailwind CSS, and shared shadcn/ui components.
- Email/password accounts and Google sign-in through Auth.js.
- Scheduled checks handled by a PostgreSQL job queue, scheduler, HTTP worker, and Playwright browser worker.
- Page preview, configurable check frequency, optional CSS selector focus, and alert trigger rules.
- Baseline snapshots, extracted typed values, text diffs with word-level highlighting, and previous/current screenshot comparison.
- Automatic masks shown to users and editable user-created masks.
- Monitor list with status, last-check information, edit, pause/resume, run-now, and delete actions.
- Profile settings for name, profile photo, password, theme, notification preferences, and account deletion.
- SMTP email for account, monitor, and change notifications. Alert emails include unsubscribe links.
- Typed TypeScript API client generated from FastAPI's OpenAPI schema.

## Tech Stack

| Component | Technology |
| --- | --- |
| Frontend | Next.js App Router, React, TypeScript, Tailwind CSS |
| UI | shadcn/ui component patterns, Lucide icons |
| Authentication | Auth.js, email/password, Google OAuth |
| Backend | FastAPI, Python 3.12+, Pydantic |
| Monitoring | HTTP fetcher, Playwright, Chromium |
| Database and queue | PostgreSQL, SQLAlchemy, Alembic |
| Email | SMTP, HTML templates, plain-text fallbacks |
| API types | OpenAPI schema generated with `openapi-typescript` |

## Quick Start

### Prerequisites

- Python 3.12 or newer
- [uv](https://docs.astral.sh/uv/)
- PostgreSQL
- Node.js 20.9 or newer and npm
- Chromium, installed through Playwright
- Google OAuth credentials for Google sign-in (optional)
- SMTP credentials for email delivery (optional)

### Installation

Clone the repository, then run the setup commands from its root directory. Replace `<repo-url>` with the repository's clone URL:

```powershell
git clone <repo-url>
cd sitewatch
```

The following commands use PowerShell. Create a PostgreSQL database called `sitewatch` first:

```sql
CREATE DATABASE sitewatch;
```

#### 1. Configure and start the backend

```powershell
cd backend
Copy-Item .env.example .env
```

Edit `backend/.env` and set `DATABASE_URL` to your PostgreSQL connection string. Create a long random backend `AUTH_SECRET` with:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Install dependencies, install Chromium, migrate the database, and start the API and workers:

```powershell
uv sync
uv run playwright install chromium
uv run alembic upgrade head
uv run python -m app.dev
```

The API is available at `http://localhost:8001`; its interactive docs are at `http://localhost:8001/docs`. The development supervisor also starts the scheduler and HTTP/browser workers. Leave the backend terminal open for scheduled monitoring. It starts the email worker when SMTP is configured.

#### 2. Configure and start the frontend

Open a second terminal from the repository root:

```powershell
cd frontend
Copy-Item .env.example .env.local
```

Set `SITEWATCH_API_URL=http://localhost:8001`, and configure the frontend Auth.js `AUTH_SECRET`, `AUTH_GOOGLE_ID`, and `AUTH_GOOGLE_SECRET`. The frontend Auth.js secret must be separate from the backend API-token signing secret.

For Google sign-in, add this authorized redirect URI to your Google OAuth client:

```text
http://localhost:3001/api/auth/callback/google
```

Use the same Google client ID for frontend `AUTH_GOOGLE_ID` and backend `GOOGLE_CLIENT_ID`. Email/password sign-in works without Google credentials.

Install packages and run Next.js:

```powershell
npm ci
npm run dev
```

Open `http://localhost:3001`.

> This repository has no Docker Compose configuration; PostgreSQL must be provided separately. To run without email delivery, clear `SMTP_HOST` and `SMTP_FROM_EMAIL` in `backend/.env`.

## API Endpoints

Protected endpoints require a Sitewatch API bearer token. Request and response schemas are available at `http://localhost:8001/docs`.

| Purpose | Endpoints |
| --- | --- |
| Authentication | `POST /auth/signup`, `POST /auth/login`, `POST /auth/google` |
| Password reset | `POST /auth/password-reset/request`, `POST /auth/password-reset/confirm` |
| Page preview | `POST /monitors/preview` |
| Monitors | `GET/POST /monitors`, `GET/PATCH/DELETE /monitors/{monitor_id}` |
| Monitor controls | `PATCH /monitors/{monitor_id}/status`, `POST /monitors/{monitor_id}/check-now` |
| History | `GET /monitors/{monitor_id}/checks`, `GET /monitors/{monitor_id}/change-events` |
| Screenshots | `GET /monitors/{monitor_id}/screenshot`, `GET /monitors/{monitor_id}/checks/{check_id}/screenshot?version=previous\|current` |
| Masks and rules | `/monitors/{monitor_id}/masks/*`, `/monitors/{monitor_id}/rules/*` |
| Change feedback | `POST /change-events/{event_id}/not-relevant` |
| Profile | `/users/me/profile`, `/users/me/profile/theme`, `/users/me/avatar`, `/users/me/password` |
| Email preferences | `/users/me/notification-preferences` |

List endpoints support `limit` and `offset` pagination. Resource routes verify that the signed-in user owns the monitor. Automatic masks are read-only; user masks can be updated or deleted.

## Project Structure

```text
sitewatch/
|-- backend/
|   |-- app/
|   |   |-- api/              # FastAPI routes, schemas, authentication, ownership
|   |   |-- core/             # Settings, database, password utilities
|   |   |-- engine/           # Fetch, extract, mask, normalize, and diff pages
|   |   |-- models/           # SQLAlchemy entities
|   |   |-- storage/          # Screenshot and snapshot file storage
|   |   |-- workers/          # Scheduler, HTTP/browser workers, email worker
|   |   `-- dev.py            # Local API and worker supervisor
|   |-- migrations/           # Alembic migrations
|   |-- tests/                # Backend tests
|   |-- eval/                 # Offline change-detection evaluation
|   `-- check.py              # Standalone URL checker
|-- frontend/
|   |-- src/app/              # Public and protected pages, API routes
|   |-- src/components/       # Shared interface components
|   |-- src/lib/api/          # API client and generated OpenAPI types
|   `-- scripts/              # API type-generation script
|-- .gitignore
`-- README.md
```

## Usage Examples

### 1. Check a URL from the backend CLI

Run from `backend/`:

```powershell
uv run python check.py https://example.com
uv run python check.py https://example.com --selector "main"
uv run python check.py https://example.com --js
uv run python check.py https://example.com --learn
```

The first CLI check saves a baseline. Later runs report whether the page changed. CLI snapshots are stored under `backend/snapshots/`, separate from API-created monitors.

### 2. List monitors through the API

After creating an account, this PowerShell example signs in and lists the first 25 monitors:

```powershell
$login = Invoke-RestMethod -Method Post -Uri "http://localhost:8001/auth/login" `
  -ContentType "application/json" `
  -Body (@{ email = "you@example.com"; password = "your-password" } | ConvertTo-Json)

$headers = @{ Authorization = "Bearer $($login.access_token)" }
Invoke-RestMethod -Method Get -Uri "http://localhost:8001/monitors?limit=25&offset=0" -Headers $headers
```

### 3. Start monitoring in the web app

1. Sign in at `http://localhost:3001`.
2. Open **Add monitor**, enter a URL, and take a page preview.
3. Choose the check frequency and any optional selector or trigger rules.
4. Start monitoring. Sitewatch queues the initial check; the first successful check becomes the baseline.
5. Open a monitor's history to review text changes and compare screenshots.

## Development

### Generate the typed API client

After changing backend routes or schemas, install backend dependencies and run this from `frontend/`:

```powershell
npm run generate:api
```

The script imports FastAPI's OpenAPI schema and updates `frontend/src/lib/api/schema.d.ts`. The API client implementation is in `frontend/src/lib/api/client.ts`.

### Lint and type-check the frontend

Run from `frontend/`:

```powershell
npm run lint
npm run typecheck
```

### Run backend tests

Run from `backend/`:

```powershell
uv run pytest
```

The PostgreSQL queue integration test requires `SITEWATCH_TEST_DATABASE_URL` to point to a dedicated test database, separate from the development database. The offline change-detection evaluator can be run with:

```powershell
uv run python -m eval.run_eval
```

### Backend workers

`uv run python -m app.dev` starts all local services together. You can also start individual processes from `backend/`:

```powershell
uv run python -m app.workers.scheduler
uv run python -m app.workers.http_worker
uv run python -m app.workers.browser_worker
uv run python -m app.workers.email_worker
```

The scheduler and matching worker must stay running for scheduled checks. Jobs retry transient failures with bounded exponential backoff; repeated failures can mark a monitor broken, while access denial, rate limiting, or CAPTCHA detection can mark it blocked. Email uses SMTP; port 587 typically uses STARTTLS, and port 465 uses SSL. Do not enable both modes at once.

See [`backend/README.md`](backend/README.md) for deeper worker operations, SMTP configuration, test-database setup, and evaluation fixture details.

## Environment Variables

Keep `.env` and `.env.local` private; do not commit populated environment files.

### Backend (`backend/.env`)

| Variable | Purpose |
| --- | --- |
| `DATABASE_URL` | PostgreSQL connection string; required. |
| `AUTH_SECRET` | Signs backend API bearer tokens. |
| `AUTH_ISSUER`, `AUTH_AUDIENCE` | API-token issuer and audience. |
| `GOOGLE_CLIENT_ID` | Validates Google ID tokens. |
| `AUTH_TOKEN_TTL_SECONDS` | API token lifetime; defaults to 3600 seconds (1 hour). |
| `SNAPSHOT_DIR` | Screenshot directory; defaults to `./snapshots` relative to `backend/`. |
| `APP_BASE_URL` | Frontend URL used in email links; local value is `http://localhost:3001`. |
| `API_BASE_URL` | API URL; local value is `http://localhost:8001`. |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_FROM_EMAIL` | SMTP server, port, and sender address. |
| `SMTP_USERNAME`, `SMTP_PASSWORD` | Set together if SMTP authentication is required. |
| `SMTP_STARTTLS`, `SMTP_USE_SSL` | Select STARTTLS or SSL for the SMTP connection. |
| `BROWSER_WORKER_CONCURRENCY` | Parallel browser worker count; defaults to 2. |
| `JOB_MAX_ATTEMPTS` | Maximum attempts per job; defaults to 5. |

### Frontend (`frontend/.env.local`)

| Variable | Purpose |
| --- | --- |
| `AUTH_SECRET` | Auth.js session encryption secret; use a separate value from the backend. |
| `AUTH_GOOGLE_ID`, `AUTH_GOOGLE_SECRET` | Google OAuth client credentials. |
| `SITEWATCH_API_URL` | FastAPI origin; local value is `http://localhost:8001`. |

## Architecture

### Monitoring flow

```text
User
  |
  v
Next.js frontend (localhost:3001) -- Auth.js session
  |
  | Server-side bearer request
  v
FastAPI API (localhost:8001) <------> PostgreSQL
  |                                      ^
  | Check now                            | Due checks
  v                                      |
PostgreSQL job queue <------------- Scheduler
  |                     |
  v                     v
HTTP worker         Playwright browser worker
  |                     |
  +------ Fetch monitored page ------+
                    |
                    v
          Extract and normalize content
                    |
                    v
           Apply selectors and masks
                    |
                    v
        Compare with previous snapshot
             /                 \
      Unchanged               Changed
          |                       |
          v                       v
      Save check          Store diff and typed changes
                                  |
                                  v
                         Optional SMTP notification
```

### Change detection steps

1. The scheduler identifies an active monitor that is due, or the user requests **Check now**.
2. PostgreSQL queues a job for the HTTP or browser worker.
3. The worker fetches the page; browser checks render it with Playwright.
4. Sitewatch extracts text and typed values, applies selectors and masks, then normalizes the content.
5. The engine compares the result with the previous successful snapshot and stores a change event when meaningful content changed.
6. Snapshot text is stored in PostgreSQL; screenshots are stored under `SNAPSHOT_DIR`. Alert emails are queued according to notification preferences.

## Contributing

1. Create a branch for your change.
2. Keep changes focused and update documentation when behavior or setup changes.
3. Regenerate the typed API schema when backend API routes or response models change.
4. Run the relevant frontend checks or backend tests before opening a pull request.

## License

No license file is currently included in this repository.

## Disclaimer

Sitewatch reports page changes; it does not guarantee that every change will be detected. Only monitor pages you are authorized to access. Sites may restrict automated requests, and Sitewatch records those responses instead of bypassing them.
