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

## FastAPI authentication

The API expects a bearer token explicitly issued by the external Auth.js
configuration as an HS256-signed JWT. Auth.js's default encrypted session token
is not accepted. The token must contain `sub` (the UUID in `users.id`), `exp`,
`iss`, and `aud` claims. Configure `AUTH_SECRET`, `AUTH_ISSUER`, and
`AUTH_AUDIENCE` in the runtime environment; authentication fails closed if any
setting is missing. Do not commit the signing secret.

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
idempotent. `POST /monitors/{monitor_id}/check-now` schedules an active monitor
by running a subprocess and waiting for completion. It returns the completed
check status, content hash, and any check error; ordinary site-check failures
are recorded as failed checks. Worker failures return 500, and paused monitors
return 409. Each completed attempt advances the monitor's next scheduled time.

Check and event history is available at
`GET /monitors/{monitor_id}/checks` and
`GET /monitors/{monitor_id}/change-events`. List routes accept `limit` (default
50, maximum 100) and `offset` (default 0), and return `items`, `total`, `limit`,
and `offset`.