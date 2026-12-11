from collections.abc import Awaitable, Callable
from urllib.parse import urlsplit

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse

from app.api.auth import router as auth_router
from app.api.change_events import router as change_events_router
from app.api.history import router as history_router
from app.api.masks import router as masks_router
from app.api.monitors import router as monitors_router
from app.api.notification_preferences import router as notification_preferences_router
from app.api.profile import router as profile_router
from app.api.rules import router as rules_router
from app.core.config import settings

app = FastAPI(title="Sitewatch API")


@app.middleware("http")
async def set_security_headers(
    request: Request,
    call_next: Callable[[Request], Awaitable[Response]],
) -> Response:
    response: Response
    origin = request.headers.get("origin")
    if request.method not in {"GET", "HEAD", "OPTIONS"} and origin:
        allowed_origins = {
            f"{urlsplit(str(value)).scheme}://{urlsplit(str(value)).netloc}"
            for value in (settings.app_base_url, settings.api_base_url)
            if value
        }
        allowed_origins.add(f"{request.url.scheme}://{request.url.netloc}")
        if origin.rstrip("/") not in allowed_origins:
            response = JSONResponse(
                status_code=403,
                content={"detail": "Cross-origin request rejected."},
            )
        else:
            response = await call_next(request)
    else:
        response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["Content-Security-Policy"] = (
        "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; "
        "form-action 'self'; object-src 'none'"
    )
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    if settings.app_env == "production":
        response.headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains"
    return response
app.include_router(auth_router)
app.include_router(monitors_router)
app.include_router(masks_router)
app.include_router(rules_router)
app.include_router(history_router)
app.include_router(change_events_router)
app.include_router(notification_preferences_router)
app.include_router(profile_router)
