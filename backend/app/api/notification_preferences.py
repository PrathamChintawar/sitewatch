import html
from pathlib import Path
from typing import Annotated
from uuid import UUID

import jwt
from fastapi import APIRouter, Depends, Query, Request, Response, status
from fastapi.responses import HTMLResponse
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.api.schemas import (
    NotificationPreferencesResponse,
    NotificationPreferencesUpdate,
)
from app.core.config import settings
from app.core.database import get_db
from app.models import Check, Monitor, Notification, Snapshot, User
from app.storage.disk import DiskStorage
from app.workers.email_worker import send_sitewatch_notice

router = APIRouter(prefix="/users/me", tags=["notification-preferences"])


@router.get(
    "/notification-preferences",
    response_model=NotificationPreferencesResponse,
)
def get_notification_preferences(
    current_user: Annotated[User, Depends(get_current_user)],
) -> NotificationPreferencesResponse:
    return NotificationPreferencesResponse(
        digest_cadence=current_user.email_digest_cadence,
        email_notifications_enabled=current_user.email_notifications_enabled,
        change_alerts_enabled=current_user.change_alerts_enabled,
        status_alerts_enabled=current_user.status_alerts_enabled,
    )


@router.patch(
    "/notification-preferences",
    response_model=NotificationPreferencesResponse,
)
def update_notification_preferences(
    preferences: NotificationPreferencesUpdate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> NotificationPreferencesResponse:
    current_user.email_digest_cadence = preferences.digest_cadence
    current_user.email_notifications_enabled = preferences.email_notifications_enabled
    current_user.change_alerts_enabled = preferences.change_alerts_enabled
    current_user.status_alerts_enabled = preferences.status_alerts_enabled
    pending_notifications = db.scalars(
        select(Notification)
        .where(
            Notification.channel == "email",
            Notification.status.in_(["pending", "sending"]),
            Notification.monitor_id.in_(
                select(Monitor.id).where(Monitor.user_id == current_user.id)
            ),
        )
    ).all()
    for notification in pending_notifications:
        notification_type = notification.payload.get("type")
        disabled = not preferences.email_notifications_enabled or (
            notification_type == "change_event" and not preferences.change_alerts_enabled
        ) or (
            notification_type == "monitor_status_changed" and not preferences.status_alerts_enabled
        )
        if disabled:
            notification.status = "failed"
            notification.locked_at = None
            notification.error = "Email alert category disabled"
    db.commit()
    db.refresh(current_user)
    return NotificationPreferencesResponse(
        digest_cadence=current_user.email_digest_cadence,
        email_notifications_enabled=current_user.email_notifications_enabled,
        change_alerts_enabled=current_user.change_alerts_enabled,
        status_alerts_enabled=current_user.status_alerts_enabled,
    )


@router.get("/unsubscribe", response_class=HTMLResponse, include_in_schema=False)
def confirm_email_unsubscribe(
    token: str = Query(min_length=1, max_length=4096),
) -> HTMLResponse:
    safe_token = html.escape(token, quote=True)
    return HTMLResponse(
        "<!doctype html><html><body style='margin:0;background:#eef2f8;font-family:Arial,sans-serif;color:#172538'>"
        "<main style='max-width:720px;margin:10vh auto;padding:48px;background:#fff;border:1px solid #d8e1ef;border-radius:20px'>"
        "<p style='color:#526b91;font-size:16px;font-weight:700;letter-spacing:.12em'>SITEWATCH</p><h1 style='font-size:34px;line-height:1.2'>Unsubscribe from email alerts?</h1>"
        "<p style='font-size:18px;line-height:1.75;color:#56647a'>This will stop change digests, monitor status alerts, and monitor activity emails."
        " You can turn them back on later in account settings.</p>"
        f"<form method='post' action='/users/me/unsubscribe'><input type='hidden' name='token' value='{safe_token}'>"
        "<button style='border:0;border-radius:10px;padding:16px 24px;background:#344d72;color:#fff;font-size:16px;font-weight:700;cursor:pointer'>Unsubscribe</button></form>"
        "</main></body></html>"
    )


@router.post("/unsubscribe", response_class=HTMLResponse, include_in_schema=False)
async def unsubscribe_email_notifications(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
) -> HTMLResponse:
    form = await request.form()
    token = form.get("token")
    secret = settings.auth_secret.get_secret_value() if settings.auth_secret else ""
    message = "The unsubscribe link is invalid or has expired."
    if isinstance(token, str) and secret:
        try:
            claims = jwt.decode(
                token,
                secret,
                algorithms=["HS256"],
                options={"verify_exp": False},
            )
            if claims.get("purpose") == "email_unsubscribe":
                user_id = UUID(str(claims.get("sub", "")))
                user = db.scalar(
                    select(User).where(User.id == user_id).with_for_update()
                )
                if user is None:
                    message = "This account has already been removed."
                else:
                    user.email_notifications_enabled = False
                    db.execute(
                        update(Notification)
                        .where(
                            Notification.channel == "email",
                            Notification.status.in_(["pending", "sending"]),
                            Notification.monitor_id.in_(
                                select(Monitor.id).where(Monitor.user_id == user_id)
                            ),
                        )
                        .values(
                            status="failed",
                            locked_at=None,
                            error="Email notifications unsubscribed",
                        )
                    )
                    db.commit()
                    message = "You’re unsubscribed from Sitewatch email alerts. You can re-enable them in account settings."
        except (jwt.InvalidTokenError, ValueError):
            pass
    return HTMLResponse(
        "<!doctype html><html><body style='margin:0;background:#eef2f8;font-family:Arial,sans-serif;color:#172538'>"
        "<main style='max-width:720px;margin:10vh auto;padding:48px;background:#fff;border:1px solid #d8e1ef;border-radius:20px'>"
        "<p style='color:#526b91;font-size:16px;font-weight:700;letter-spacing:.12em'>SITEWATCH</p><h1 style='font-size:34px;line-height:1.2'>Email preferences updated</h1>"
        f"<p style='font-size:18px;line-height:1.75;color:#56647a'>{html.escape(message)}</p></main></body></html>"
    )


@router.delete("/account", status_code=status.HTTP_204_NO_CONTENT)
def delete_account(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> Response:
    account_email = current_user.email
    screenshot_keys = db.scalars(
        select(Snapshot.screenshot_key)
        .join(Check, Snapshot.check_id == Check.id)
        .join(Monitor, Check.monitor_id == Monitor.id)
        .where(Monitor.user_id == current_user.id, Snapshot.screenshot_key.is_not(None))
    ).all()
    db.delete(current_user)
    db.commit()
    storage = DiskStorage(Path(settings.snapshot_dir))
    for key in screenshot_keys:
        if key:
            storage.delete(key)
    send_sitewatch_notice(
        email=account_email,
        subject="Your Sitewatch account was deleted",
        title="Account deleted",
        intro="Your Sitewatch account and its monitors have been deleted. We’re sorry to see you go.",
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
