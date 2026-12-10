from __future__ import annotations

from collections.abc import Sequence
from html import escape
from typing import Any


def render_transactional_email(
    *,
    title: str,
    intro: str,
    details: Sequence[tuple[str, str]] = (),
    action_label: str | None = None,
    action_url: str | None = None,
    unsubscribe_url: str | None = None,
) -> tuple[str, str]:
    safe_title = escape(title)
    safe_intro = escape(intro)
    html_parts = [
        "<!doctype html><html><body style=\"margin:0;background:#eef2f8;font-family:Arial,Helvetica,sans-serif;color:#172538;font-size:17px\">",
        "<div style=\"padding:48px 20px\"><table role=\"presentation\" cellpadding=\"0\" cellspacing=\"0\" width=\"100%\" style=\"max-width:740px;margin:0 auto;background:#fff;border:1px solid #d8e1ef;border-radius:20px;overflow:hidden\">",
        "<tr><td style=\"padding:28px 42px;background:#0e1117;color:#b9d0f5;font-size:22px;font-weight:700;letter-spacing:-.3px\">Sitewatch</td></tr>",
        "<tr><td style=\"padding:42px 42px 16px\"><h1 style=\"margin:0 0 18px;font-size:34px;line-height:1.2;color:#172538\">" + safe_title + "</h1><p style=\"margin:0;color:#56647a;font-size:18px;line-height:1.75\">" + safe_intro + "</p></td></tr>",
    ]
    text_parts = [title, "", intro]
    if details:
        html_parts.append("<tr><td style=\"padding:24px 42px 12px\"><table role=\"presentation\" width=\"100%\" cellpadding=\"0\" cellspacing=\"0\" style=\"background:#f3f6fb;border:1px solid #e1e8f2;border-radius:14px\">")
        text_parts.extend(["", "Details:"])
        for label, value in details:
            html_parts.append(
                "<tr><td style=\"padding:15px 18px;border-bottom:1px solid #e1e8f2;color:#637089;font-size:15px\">"
                + escape(label)
                + "</td><td style=\"padding:15px 18px;border-bottom:1px solid #e1e8f2;text-align:right;color:#172538;font-size:15px;font-weight:600;word-break:break-word\">"
                + escape(value)
                + "</td></tr>"
            )
            text_parts.append(f"- {label}: {value}")
        html_parts.append("</table></td></tr>")
    if action_label and action_url:
        html_parts.append(
            "<tr><td style=\"padding:28px 42px 38px\"><a href=\""
            + escape(action_url, quote=True)
            + "\" style=\"display:inline-block;padding:16px 24px;border-radius:10px;background:#344d72;color:#fff;text-decoration:none;font-size:16px;font-weight:700\">"
            + escape(action_label)
            + "</a></td></tr>"
        )
        text_parts.extend(["", f"{action_label}: {action_url}"])
    footer = "You’re receiving this because of activity on your Sitewatch account."
    if unsubscribe_url:
        footer += (
            " <a href=\""
            + escape(unsubscribe_url, quote=True)
            + "\" style=\"color:#526b91\">Unsubscribe from email alerts</a>."
        )
        text_parts.extend(["", f"Unsubscribe from email alerts: {unsubscribe_url}"])
    html_parts.append("<tr><td style=\"padding:24px 42px;border-top:1px solid #e6ebf3;color:#758198;font-size:14px;line-height:1.7\">" + footer + "</td></tr></table></div></body></html>")
    return "".join(html_parts), "\n".join(text_parts)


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


def render_digest(
    entries: Sequence[dict[str, Any]],
    *,
    unsubscribe_url: str | None = None,
) -> tuple[str, str]:
    status_entries = [entry for entry in entries if entry.get("type") == "status"]
    change_entries = [entry for entry in entries if entry.get("type") == "change"]
    html_parts = [
        "<!doctype html><html><body style=\"margin:0;background:#eef2f8;font-family:Arial,Helvetica,sans-serif;color:#172538;font-size:17px\"><div style=\"padding:48px 20px\"><table role=\"presentation\" cellpadding=\"0\" cellspacing=\"0\" width=\"100%\" style=\"max-width:740px;margin:0 auto;background:#fff;border:1px solid #d8e1ef;border-radius:20px;overflow:hidden\"><tr><td style=\"padding:28px 42px;background:#0e1117;color:#b9d0f5;font-size:22px;font-weight:700;letter-spacing:-.3px\">Sitewatch</td></tr><tr><td style=\"padding:38px 42px\">",
        "<h1 style=\"margin:0 0 24px;font-size:34px;line-height:1.2;color:#172538\">Your Sitewatch updates</h1>",
    ]
    text_parts = ["Sitewatch digest"]

    if status_entries:
        html_parts.append('<h2 style="color:#172538;font-size:24px">Monitor status alerts</h2><ul style="color:#172538;font-size:16px;line-height:1.8">')
        text_parts.extend(["", "Monitor status alerts"])
        for entry in status_entries:
            status = str(entry.get("new_status", "unknown"))
            monitor_url = str(entry.get("monitor_url", ""))
            reason = str(entry.get("reason", ""))
            html_parts.append(
                "<li><strong>Monitor "
                f"{escape(status)}:</strong> "
                f'<a style="color:#526b91" href="{escape(monitor_url, quote=True)}">'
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
                '<hr style="border:0;border-top:1px solid #d8e1ef;margin:32px 0">',
                f"<h2 style=\"color:#172538;font-size:24px\">Changes: <a style=\"color:#526b91\" href=\"{escape(monitor_url, quote=True)}\">"
                f"{escape(monitor_url)}</a></h2>",
            ]
        )
        text_parts.extend(["", f"Changes: {monitor_url}"])
        if typed_changes:
            html_parts.append('<h3 style="color:#172538;font-size:19px">Typed changes</h3><ul style="color:#172538;font-size:16px;line-height:1.8">')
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
            '<details style="color:#172538;font-size:15px"><summary style="color:#526b91;cursor:pointer">'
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
            f'<p style="font-size:16px"><a style="color:#526b91" href="{escape(diff_url, quote=True)}">View full diff</a></p>'
        )
        text_parts.append(f"Full diff: {diff_url}")

    if unsubscribe_url:
        html_parts.append(
            "<p style=\"margin-top:34px;padding-top:20px;border-top:1px solid #e6ebf3;color:#758198;font-size:14px;line-height:1.7\">"
            "Manage your email alerts: <a style=\"color:#526b91\" href=\""
            + escape(unsubscribe_url, quote=True)
            + "\" style=\"color:#526b91\">unsubscribe</a>.</p>"
        )
        text_parts.extend(["", f"Unsubscribe from email alerts: {unsubscribe_url}"])
    html_parts.extend(["</td></tr></table></div></body></html>"])
    return "\n".join(html_parts), "\n".join(text_parts)
