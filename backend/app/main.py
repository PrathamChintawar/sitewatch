from fastapi import FastAPI

from app.api.auth import router as auth_router
from app.api.change_events import router as change_events_router
from app.api.history import router as history_router
from app.api.masks import router as masks_router
from app.api.monitors import router as monitors_router
from app.api.notification_preferences import router as notification_preferences_router
from app.api.profile import router as profile_router
from app.api.rules import router as rules_router

app = FastAPI(title="Sitewatch API")
app.include_router(auth_router)
app.include_router(monitors_router)
app.include_router(masks_router)
app.include_router(rules_router)
app.include_router(history_router)
app.include_router(change_events_router)
app.include_router(notification_preferences_router)
app.include_router(profile_router)
