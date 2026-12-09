from uuid import uuid4

from sqlalchemy.dialects import postgresql

from app.api.ownership import (
    change_events_for_user,
    delete_mask_for_user,
    delete_rule_for_user,
    masks_for_user,
    monitor_for_user,
    monitors_for_user,
    rules_for_user,
    update_change_event_feedback_for_user,
    update_mask_for_user,
    update_rule_for_user,
)


def test_monitor_selectors_filter_by_user() -> None:
    user_id = uuid4()
    monitor_id = uuid4()

    list_sql = str(
        monitors_for_user(user_id).compile(dialect=postgresql.dialect())
    )
    item_sql = str(
        monitor_for_user(user_id, monitor_id).compile(
            dialect=postgresql.dialect()
        )
    )

    assert "monitors.user_id =" in list_sql
    assert "monitors.user_id =" in item_sql
    assert "monitors.id =" in item_sql


def test_child_resource_selectors_join_through_owned_monitor() -> None:
    statements = (
        masks_for_user(uuid4()),
        rules_for_user(uuid4()),
        change_events_for_user(uuid4()),
    )

    for statement in statements:
        sql = str(statement.compile(dialect=postgresql.dialect()))
        assert "JOIN monitors" in sql
        assert "monitors.user_id =" in sql


def test_child_updates_and_deletes_keep_the_owner_predicate() -> None:
    user_id = uuid4()
    monitor_id = uuid4()
    mask_id = uuid4()
    rule_id = uuid4()
    event_id = uuid4()
    statements = (
        update_mask_for_user(user_id, monitor_id, mask_id, {"active": False}),
        delete_mask_for_user(user_id, monitor_id, mask_id),
        update_rule_for_user(
            user_id,
            monitor_id,
            rule_id,
            {"config": {"type": "keyword_appears", "keyword": "sale"}},
        ),
        delete_rule_for_user(user_id, monitor_id, rule_id),
        update_change_event_feedback_for_user(user_id, event_id, monitor_id),
    )

    for statement in statements:
        sql = str(statement.compile(dialect=postgresql.dialect()))
        assert "monitors.user_id" in sql
