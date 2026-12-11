from datetime import datetime
from decimal import Decimal
from typing import Any, Generic, Literal, TypeVar
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.engine.triggers import Trigger

T = TypeVar("T")


class PageResponse(BaseModel, Generic[T]):
    items: list[T]
    total: int
    limit: int
    offset: int


class MonitorCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    url: str = Field(min_length=1)
    css_selector: str | None = None
    frequency_seconds: int = Field(default=3600, ge=60)
    use_js: bool = False


class MonitorPreviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    url: str = Field(min_length=1, max_length=2048)
    use_js: bool = False


class MonitorPreviewResponse(BaseModel):
    image_data_url: str
    final_url: str
    status: int | None


class MonitorUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    url: str | None = Field(default=None, min_length=1)
    css_selector: str | None = None
    frequency_seconds: int | None = Field(default=None, ge=60)
    use_js: bool | None = None

    @model_validator(mode="before")
    @classmethod
    def reject_null_non_nullable_fields(cls, value: object) -> object:
        if isinstance(value, dict):
            for field in ("url", "frequency_seconds", "use_js"):
                if field in value and value[field] is None:
                    raise ValueError(f"{field} may not be null")
        return value


class MonitorStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["active", "paused"]


class MonitorResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    url: str
    css_selector: str | None
    frequency_seconds: int
    use_js: bool
    status: str
    next_check_at: datetime
    last_checked_at: datetime | None


class JobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    monitor_id: UUID
    queue: Literal["http", "browser"]
    status: Literal["queued", "running", "succeeded", "failed"]
    run_at: datetime
    attempts: int
    locked_at: datetime | None
    error: str | None


class MaskCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    selector: str | None = None
    dom_path: str | None = None
    active: bool = True
    reason: str = ""

    @model_validator(mode="after")
    def require_one_location(self) -> "MaskCreate":
        selector_is_valid = bool(self.selector and self.selector.strip())
        path_is_valid = bool(self.dom_path and self.dom_path.strip())
        if selector_is_valid == path_is_valid:
            raise ValueError("Provide exactly one non-empty selector or dom_path")
        return self


class MaskUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    selector: str | None = None
    dom_path: str | None = None
    active: bool | None = None
    reason: str | None = None

    @model_validator(mode="before")
    @classmethod
    def validate_patch_fields(cls, value: object) -> object:
        if not isinstance(value, dict):
            return value
        location_fields = {"selector", "dom_path"} & value.keys()
        if len(location_fields) > 1:
            raise ValueError("Provide only one location field per update")
        for field in location_fields:
            item = value[field]
            if not isinstance(item, str) or not item.strip():
                raise ValueError(f"{field} must be a non-empty string")
        for field in ("active", "reason"):
            if field in value and value[field] is None:
                raise ValueError(f"{field} may not be null")
        return value


class MaskResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    monitor_id: UUID
    selector: str | None
    dom_path: str | None
    source: str
    active: bool
    reason: str


class MaskRegionResponse(BaseModel):
    dom_path: str
    selector: str | None = None
    left: float = Field(ge=0, le=1)
    top: float = Field(ge=0, le=1)
    width: float = Field(gt=0, le=1)
    height: float = Field(gt=0, le=1)


class ScreenshotMetadataResponse(BaseModel):
    available: bool
    captured_at: datetime | None
    regions: list[MaskRegionResponse]


class TriggerConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal[
        "keyword_appears",
        "keyword_disappears",
        "numeric_threshold",
        "regex_match",
    ]
    keyword: str | None = None
    pattern: str | None = None
    operator: Literal["<", ">"] | None = None
    threshold: Decimal | None = None
    value_type: Literal["price", "number"] | None = None
    currency: str | None = None

    @model_validator(mode="after")
    def validate_trigger_config(self) -> "TriggerConfig":
        try:
            Trigger(**self.model_dump(exclude_none=True))
        except (TypeError, ValueError) as exc:
            raise ValueError(str(exc)) from exc
        return self


class RuleCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["trigger"] = "trigger"
    config: TriggerConfig


class RuleUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    config: TriggerConfig


class RuleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    monitor_id: UUID
    type: str
    config: dict[str, Any]


class CheckResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    monitor_id: UUID
    started_at: datetime
    status: str
    content_hash: str | None


class ChangeEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    monitor_id: UUID
    check_id: UUID
    report: dict[str, Any]
    typed_changes: list[dict[str, Any]]
    user_feedback: str | None


class NotRelevantResponse(BaseModel):
    change_event: ChangeEventResponse
    rule: RuleResponse


class UserProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str | None
    email: str
    created_at: datetime
    avatar_url: str | None = None
    theme_preference: Literal["light", "dark", "system"] = "system"


class UserProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=100)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        name = value.strip()
        if not name:
            raise ValueError("Enter your name")
        return name


class UserThemePreferenceUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    theme_preference: Literal["light", "dark", "system"]


class AvatarUpload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content_type: Literal["image/jpeg", "image/png", "image/gif", "image/webp"]
    data: str = Field(min_length=1, max_length=1_333_336)


class NotificationPreferencesUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    digest_cadence: Literal["hourly", "daily"]
    email_notifications_enabled: bool
    change_alerts_enabled: bool = True
    status_alerts_enabled: bool = True


class NotificationPreferencesResponse(BaseModel):
    digest_cadence: Literal["hourly", "daily"]
    email_notifications_enabled: bool
    change_alerts_enabled: bool
    status_alerts_enabled: bool
