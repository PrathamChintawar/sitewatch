from sqlalchemy import CheckConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import configure_mappers

from app.models import (
    Base,
    ChangeEvent,
    Check,
    DomainRateLimit,
    EmailDailyQuota,
    Job,
    Mask,
    Monitor,
    Notification,
    Rule,
    Snapshot,
    User,
)


def test_all_models_register_and_relationships_configure() -> None:
    configure_mappers()

    assert set(Base.metadata.tables) == {
        "users",
        "monitors",
        "masks",
        "rules",
        "checks",
        "snapshots",
        "change_events",
        "notifications",
        "jobs",
        "domain_rate_limits",
        "email_daily_quotas",
    }
    assert Monitor.user.property.mapper.class_ is User
    assert Monitor.masks.property.mapper.class_ is Mask
    assert Monitor.rules.property.mapper.class_ is Rule
    assert Monitor.checks.property.mapper.class_ is Check
    assert Monitor.jobs.property.mapper.class_ is Job
    assert Monitor.notifications.property.mapper.class_ is Notification
    assert Check.snapshot.property.mapper.class_ is Snapshot
    assert ChangeEvent.notifications.property.mapper.class_ is Notification
    assert DomainRateLimit.__tablename__ == "domain_rate_limits"
    assert EmailDailyQuota.__tablename__ == "email_daily_quotas"


def test_requested_database_indexes_are_present() -> None:
    monitor_indexes = {index.name for index in Monitor.__table__.indexes}
    check_indexes = {index.name for index in Check.__table__.indexes}
    job_indexes = {index.name for index in Job.__table__.indexes}
    notification_indexes = {
        index.name for index in Notification.__table__.indexes
    }

    assert "ix_monitors_next_check_at" in monitor_indexes
    assert "ix_checks_monitor_id_started_at" in check_indexes
    assert "ix_jobs_queue_status_run_at" in job_indexes
    assert "ix_jobs_locked_at" in job_indexes
    assert "ix_notifications_email_delivery" in notification_indexes
    assert next(
        index
        for index in Check.__table__.indexes
        if index.name == "ix_checks_monitor_id_started_at"
    ).columns.keys() == ["monitor_id", "started_at"]


def test_json_columns_and_mask_constraints_match_the_contract() -> None:
    assert isinstance(Rule.__table__.c.config.type, JSONB)
    assert isinstance(ChangeEvent.__table__.c.report.type, JSONB)
    assert isinstance(ChangeEvent.__table__.c.typed_changes.type, JSONB)
    assert isinstance(Notification.__table__.c.payload.type, JSONB)

    mask_checks = {
        constraint.name: constraint
        for constraint in Mask.__table__.constraints
        if isinstance(constraint, CheckConstraint)
    }
    assert "ck_masks_selector_or_dom_path" in mask_checks
    assert "ck_masks_source" in mask_checks
