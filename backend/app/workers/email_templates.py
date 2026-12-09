from __future__ import annotations

from collections.abc import Sequence
from html import escape
from typing import Any


def _text(value: object | None) -> str:
    return "—" if value is None else str(value)


def _minor_change_text(change: dict[str, Any]) -> str:
    operation = str(change.get("operation", "changed")).capitalize()
    kind = str(change.get("kind", "content")).replace("_", " ")
    before = change.get("before")
    after = change.get("after")
    if operation == "Added":
        return f"Added {kind}: {_text(after)}"
    if operation == "Removed":
        return f"Removed {kind}: {_text(before)}"
    return f"Changed {kind}: {_text(before)} → {_text(after)}"


def render_digest(entries: Sequence[dict[str, Any]]) -> tuple[str, str]:
    status_entries = [entry for entry in entries if entry.get("type") == "status"]
    change_entries = [entry for entry in entries if entry.get("type") == "change"]
    html_parts = [
        "<!doctype html><html><body>",
        "<h1>Sitewatch digest</h1>",
    ]
    text_parts = ["Sitewatch digest"]

    if status_entries:
        html_parts.append("<h2>Monitor status alerts</h2><ul>")
        text_parts.extend(["", "Monitor status alerts"])
        for entry in status_entries:
            status = str(entry.get("new_status", "unknown"))
            monitor_url = str(entry.get("monitor_url", ""))
            reason = str(entry.get("reason", ""))
            html_parts.append(
                "<li><strong>Monitor "
                f"{escape(status)}:</strong> "
                f'<a href="{escape(monitor_url, quote=True)}">'
                f"{escape(monitor_url)}</a>"
                f"<br>{escape(reason)}</li>"
            )
            text_parts.append(
                f"- Monitor {status}: {monitor_url}\n  Reason: {reason}"
            )
        html_parts.append("</ul>")

    for entry in change_entries:
        monitor_url = str(entry.get("monitor_url", ""))
        typed_changes = entry.get("typed_changes", [])
        if not isinstance(typed_changes, list):
            typed_changes = []
        minor_changes = entry.get("minor_changes", [])
        if not isinstance(minor_changes, list):
            minor_changes = []
        diff_url = str(entry.get("full_diff_url", ""))

        html_parts.extend(
            [
                "<hr>",
                f"<h2>Changes: <a href=\"{escape(monitor_url, quote=True)}\">"
                f"{escape(monitor_url)}</a></h2>",
            ]
        )
        text_parts.extend(["", f"Changes: {monitor_url}"])
        if typed_changes:
            html_parts.append("<h3>Typed changes</h3><ul>")
            text_parts.append("Typed changes")
            for change in typed_changes:
                if not isinstance(change, dict):
                    continue
                change_type = str(change.get("type", "change")).replace("_", " ")
                before = _text(change.get("before"))
                after = _text(change.get("after"))
                currency = change.get("currency")
                suffix = f" ({currency})" if currency else ""
                html_parts.append(
                    "<li><strong>"
                    f"{escape(change_type.capitalize())}:</strong> "
                    f"{escape(before)} → {escape(after)}"
                    f"{escape(suffix)}</li>"
                )
                text_parts.append(
                    f"- {change_type.capitalize()}: {before} → {after}{suffix}"
                )
            html_parts.append("</ul>")
        else:
            html_parts.append("<p>No typed changes detected.</p>")
            text_parts.append("No typed changes detected.")

        html_parts.append(
            "<details><summary>"
            f"{len(minor_changes)} minor changes</summary><ul>"
        )
        text_parts.append(f"{len(minor_changes)} minor changes")
        for change in minor_changes:
            if not isinstance(change, dict):
                continue
            detail = _minor_change_text(change)
            html_parts.append(f"<li>{escape(detail)}</li>")
            text_parts.append(f"- {detail}")
        html_parts.append("</ul></details>")

        html_parts.append(
            f'<p><a href="{escape(diff_url, quote=True)}">View full diff</a></p>'
        )
        text_parts.append(f"Full diff: {diff_url}")

    html_parts.extend(["</body></html>"])
    return "\n".join(html_parts), "\n".join(text_parts)
