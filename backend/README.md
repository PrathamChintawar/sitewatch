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