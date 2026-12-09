from uuid import UUID

from sqlalchemy import Select, delete, exists, select, update
from sqlalchemy.sql.dml import Delete, Update
from sqlalchemy.sql.elements import ColumnElement
from sqlalchemy.sql.selectable import Exists

from app.models import ChangeEvent, Check, Mask, Monitor, Rule


def monitors_for_user(user_id: UUID) -> Select[tuple[Monitor]]:
    return select(Monitor).where(Monitor.user_id == user_id)


def monitor_for_user(user_id: UUID, monitor_id: UUID) -> Select[tuple[Monitor]]:
    return select(Monitor).where(
        Monitor.id == monitor_id,
        Monitor.user_id == user_id,
    )


def masks_for_user(
    user_id: UUID,
    monitor_id: UUID | None = None,
) -> Select[tuple[Mask]]:
    statement = (
        select(Mask)
        .join(Monitor, Mask.monitor_id == Monitor.id)
        .where(Monitor.user_id == user_id)
    )
    if monitor_id is not None:
        statement = statement.where(Mask.monitor_id == monitor_id)
    return statement


def mask_for_user(
    user_id: UUID,
    monitor_id: UUID,
    mask_id: UUID,
) -> Select[tuple[Mask]]:
    return masks_for_user(user_id, monitor_id).where(Mask.id == mask_id)


def rules_for_user(
    user_id: UUID,
    monitor_id: UUID | None = None,
) -> Select[tuple[Rule]]:
    statement = (
        select(Rule)
        .join(Monitor, Rule.monitor_id == Monitor.id)
        .where(Monitor.user_id == user_id)
    )
    if monitor_id is not None:
        statement = statement.where(Rule.monitor_id == monitor_id)
    return statement


def rule_for_user(
    user_id: UUID,
    monitor_id: UUID,
    rule_id: UUID,
) -> Select[tuple[Rule]]:
    return rules_for_user(user_id, monitor_id).where(Rule.id == rule_id)


def checks_for_user(
    user_id: UUID,
    monitor_id: UUID,
) -> Select[tuple[Check]]:
    return (
        select(Check)
        .join(Monitor, Check.monitor_id == Monitor.id)
        .where(
            Monitor.user_id == user_id,
            Monitor.id == monitor_id,
        )
    )


def change_events_for_user(
    user_id: UUID,
    monitor_id: UUID | None = None,
) -> Select[tuple[ChangeEvent]]:
    statement = (
        select(ChangeEvent)
        .join(Monitor, ChangeEvent.monitor_id == Monitor.id)
        .where(Monitor.user_id == user_id)
    )
    if monitor_id is not None:
        statement = statement.where(ChangeEvent.monitor_id == monitor_id)
    return statement


def change_event_for_user(
    user_id: UUID,
    event_id: UUID,
    *,
    for_update: bool = False,
) -> Select[tuple[ChangeEvent]]:
    statement = change_events_for_user(user_id).where(ChangeEvent.id == event_id)
    return statement.with_for_update(of=ChangeEvent) if for_update else statement


def _owned_monitor(
    monitor_id: ColumnElement[UUID],
    user_id: UUID,
) -> Exists:
    return exists(
        select(Monitor.id).where(
            Monitor.id == monitor_id,
            Monitor.user_id == user_id,
        )
    )


def update_mask_for_user(
    user_id: UUID,
    monitor_id: UUID,
    mask_id: UUID,
    values: dict[str, object],
) -> Update:
    return (
        update(Mask)
        .where(
            Mask.id == mask_id,
            Mask.monitor_id == monitor_id,
            Mask.source == "user",
            _owned_monitor(Mask.monitor_id, user_id),
        )
        .values(**values)
    )


def delete_mask_for_user(
    user_id: UUID,
    monitor_id: UUID,
    mask_id: UUID,
) -> Delete:
    return delete(Mask).where(
        Mask.id == mask_id,
        Mask.monitor_id == monitor_id,
        Mask.source == "user",
        _owned_monitor(Mask.monitor_id, user_id),
    )


def update_rule_for_user(
    user_id: UUID,
    monitor_id: UUID,
    rule_id: UUID,
    values: dict[str, object],
) -> Update:
    return (
        update(Rule)
        .where(
            Rule.id == rule_id,
            Rule.monitor_id == monitor_id,
            Rule.type == "trigger",
            _owned_monitor(Rule.monitor_id, user_id),
        )
        .values(**values)
    )


def delete_rule_for_user(
    user_id: UUID,
    monitor_id: UUID,
    rule_id: UUID,
) -> Delete:
    return delete(Rule).where(
        Rule.id == rule_id,
        Rule.monitor_id == monitor_id,
        _owned_monitor(Rule.monitor_id, user_id),
    )


def update_change_event_feedback_for_user(
    user_id: UUID,
    event_id: UUID,
    monitor_id: UUID,
) -> Update:
    return (
        update(ChangeEvent)
        .where(
            ChangeEvent.id == event_id,
            ChangeEvent.monitor_id == monitor_id,
            _owned_monitor(ChangeEvent.monitor_id, user_id),
        )
        .values(user_feedback="not_relevant")
    )
