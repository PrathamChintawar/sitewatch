# Sitewatch backend

## Check a URL

Run the change-monitor CLI from this directory:

```cmd
uv run python check.py https://example.com
uv run python check.py https://example.com --selector "main"
uv run python check.py https://example.com --js
uv run python check.py https://example.com --learn
```

The first run saves a baseline. Later runs print `no change` or a change report
with typed values. Snapshots are stored under
`snapshots/<sha256-of-exact-input-url>/snapshot.json.gz`; masks are stored
alongside them in `masks.json`. The mask file is a JSON list using the
`selector`, `dom_path`, `source`, `active`, and `reason` fields. User masks can
be added there with `source` set to `user`.

## Evaluate pipeline quality

From this directory, run the offline evaluation against
`fixtures/pairs/<name>/before.html`, `after.html`, and `expected.json`:

```cmd
uv run python -m eval.run_eval
uv run python -m eval.run_eval --pairs-dir path\to\pairs
```

The runner compares the pipeline with a full-page text baseline and exits
nonzero when the junk-reduction or miss-rate threshold fails. Its
`inject_change(source_path, output_path, change_type, text)` helper writes an
escaped paragraph to a separate HTML output file.

Each pair's `expected.json` uses `real_change` and `change_type`:

```json
{"real_change": false, "change_type": null}
{"real_change": true, "change_type": "price"}
```

Positive `change_type` values are `price`, `stock`, and `new_paragraph`.
Include both positive and negative pairs so both rates can be evaluated. The
runner requires at least 70% junk-alert reduction from the baseline and a
pipeline miss rate no greater than 5%.

## Database migrations

Apply the current Alembic revision from this directory:

```cmd
uv run alembic upgrade head
uv run alembic current
```

Alembic reads the database URL from the configured application settings.
Inspect the target database before applying migrations; upgrades are additive.

## PostgreSQL queue tests

`SITEWATCH_TEST_DATABASE_URL` in `.env` must point to a dedicated test database,
separate from the application database. The PostgreSQL tests create and remove
temporary schemas, so the configured user needs schema-creation permissions.
Run them from this directory with:

```cmd
uv run --env-file .env pytest tests/test_jobs_postgres.py
```

## Google authentication

The frontend uses Auth.js Google sign-in. After Google authenticates the user,
the frontend sends Google's ID token to `POST /auth/google`. The API verifies
the token with Google's token-info endpoint, checks the configured Google
client ID and verified email, associates the stable Google subject with the
email-keyed Sitewatch user, and returns a short-lived Sitewatch API bearer
token. Apply the Google-auth migration before using this endpoint.

Configure `AUTH_SECRET`, `AUTH_ISSUER`, `AUTH_AUDIENCE`, and `GOOGLE_CLIENT_ID`
in the backend environment. `AUTH_TOKEN_TTL_SECONDS` defaults to 3600 and is
limited to one day. Authenticated API calls require an HS256 token containing
`sub` (the UUID in `users.id`), `exp`, `iss`, and `aud`. Auth.js's default
encrypted session token is not accepted as an API bearer token. Do not commit
secrets.

The API is exposed by `app.main:app` and provides owner-scoped monitor routes:
`GET/POST /monitors`, `GET/PATCH /monitors/{monitor_id}`, and
`PATCH /monitors/{monitor_id}/status`. The status action accepts `active` or
`paused`; resuming schedules the next check immediately. Monitor deletion is
not exposed because deleting a monitor cascades to its history.

Monitor-owned masks and rules use nested routes:

- `/monitors/{monitor_id}/masks` and `/monitors/{monitor_id}/masks/{mask_id}`
- `/monitors/{monitor_id}/rules` and `/monitors/{monitor_id}/rules/{rule_id}`

Auto-generated masks are read-only. Trigger rules use the existing typed trigger
configuration; ignore rules can be listed or deleted and are created by marking
a change event not relevant. `POST /change-events/{event_id}/not-relevant` records
feedback and creates an audit-only ignore rule; repeated requests are
idempotent. `POST /monitors/{monitor_id}/check-now` enqueues an immediate job
for an active monitor and returns 202 with the job status. The `http` and
`browser` queues are processed by their respective workers; paused, blocked,
and broken monitors return 409. The scheduler owns the next scheduled time,
including jitter.

Run the scheduler from `backend` to enqueue due active monitors:

```cmd
uv run python -m app.workers.scheduler
```

For local development, start the scheduler, HTTP worker, browser worker, and
API together with one command:

```cmd
uv run python -m app.dev
```

Keep this process running while you expect interval checks. Without the
scheduler and the matching queue worker, the API can accept monitors but will
not perform scheduled checks. The email worker is also started when its SMTP
settings are present.

Run the workers from `backend` (or use the Windows `.cmd` scripts under
`scripts`). The browser worker starts two isolated Playwright worker processes
by default; configure limits in `.env`. Transient failures retry up to five
attempts with exponential backoff; repeated terminal failure marks a monitor
broken, while 403/429 and detected CAPTCHA pages mark it blocked. Reactivate
blocked/broken monitors through the status endpoint. Domain navigation requests
are rate-limited across workers through PostgreSQL.

Worker settings in `.env` include `BROWSER_WORKER_CONCURRENCY`,
`BROWSER_RESTART_AFTER_CHECKS`, `WORKER_JOB_TIMEOUT_SECONDS`,
`JOB_MAX_ATTEMPTS`, `JOB_RETRY_BASE_SECONDS`, `JOB_RETRY_MAX_SECONDS`, and
`DOMAIN_MIN_DELAY_SECONDS`. The PostgreSQL worker-controls migration must be
applied before starting these workers.

```cmd
scripts\run_http_worker.cmd
scripts\run_browser_worker.cmd
```

## Email digests

Email delivery uses SMTP through Python's standard library. Set `SMTP_HOST`,
`SMTP_PORT`, `SMTP_FROM_EMAIL`, `APP_BASE_URL`, and `API_BASE_URL` in the backend environment.
For port 587, use `SMTP_STARTTLS=true` and `SMTP_USE_SSL=false`; for port 465,
use `SMTP_USE_SSL=true` and `SMTP_STARTTLS=false`. Set `SMTP_USERNAME` and
`SMTP_PASSWORD` together when the server requires authentication; authenticated
SMTP connections require SSL or STARTTLS. Keep the password secret and never
commit it. Welcome, account, monitor, and digest messages use the same styled
HTML email layout and include a plain-text fallback. Monitor and digest alerts
include an unsubscribe link; it disables future alert emails and offers a
confirmation page before changing preferences. Account lifecycle messages stay
enabled so users receive confirmation of signup and account deletion.

Users can choose hourly or daily digests and enable or pause alert emails through
the authenticated `GET/PATCH /users/me/notification-preferences` endpoints;
hourly digests and alerts are enabled by default.
Digests use fixed UTC windows. Change reports place typed changes first, include
minor untyped blocks in a collapsed HTML section, and link to
`APP_BASE_URL/changes/{event_id}`. Blocked/broken monitor alerts appear at the
top of the digest. The worker caps outbound attempts at five per user per UTC
day; notifications beyond the cap remain queued for the next eligible digest.
Transient SMTP failures use bounded exponential retries.

Apply all database migrations before starting the email worker, then run:

```cmd
scripts\run_email_worker.cmd
```

Email delivery requires a reachable SMTP server; the worker logs and retries
temporary connection or server failures.

Check and event history is available at
`GET /monitors/{monitor_id}/checks` and
`GET /monitors/{monitor_id}/change-events`. List routes accept `limit` (default
50, maximum 100) and `offset` (default 0), and return `items`, `total`, `limit`,
and `offset`.
