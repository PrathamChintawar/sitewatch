from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_UUID_DEFAULT = sa.text("gen_random_uuid()")
_NOW_DEFAULT = sa.text("now()")


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=_UUID_DEFAULT,
            nullable=False,
        ),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=_NOW_DEFAULT,
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_users"),
        sa.UniqueConstraint("email", name="uq_users_email"),
    )
    op.create_table(
        "monitors",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=_UUID_DEFAULT,
            nullable=False,
        ),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("url", sa.Text(), nullable=False),
        sa.Column("css_selector", sa.Text(), nullable=True),
        sa.Column(
            "frequency_seconds",
            sa.Integer(),
            server_default=sa.text("3600"),
            nullable=False,
        ),
        sa.Column(
            "use_js",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.String(length=16),
            server_default=sa.text("'active'"),
            nullable=False,
        ),
        sa.Column(
            "next_check_at",
            sa.DateTime(timezone=True),
            server_default=_NOW_DEFAULT,
            nullable=False,
        ),
        sa.Column("last_checked_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "frequency_seconds >= 60",
            name="ck_monitors_frequency_seconds_min",
        ),
        sa.CheckConstraint(
            "status IN ('active', 'paused')",
            name="ck_monitors_status",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_monitors_user_id_users",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_monitors"),
    )
    op.create_index("ix_monitors_next_check_at", "monitors", ["next_check_at"])
    op.create_index("ix_monitors_user_id", "monitors", ["user_id"])

    op.create_table(
        "masks",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=_UUID_DEFAULT,
            nullable=False,
        ),
        sa.Column("monitor_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("selector", sa.Text(), nullable=True),
        sa.Column("dom_path", sa.Text(), nullable=True),
        sa.Column("source", sa.String(length=8), nullable=False),
        sa.Column(
            "active",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column(
            "reason",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "(selector IS NOT NULL AND dom_path IS NULL AND length(trim(selector)) > 0) "
            "OR (selector IS NULL AND dom_path IS NOT NULL "
            "AND length(trim(dom_path)) > 0)",
            name="ck_masks_selector_or_dom_path",
        ),
        sa.CheckConstraint(
            "source IN ('auto', 'user')",
            name="ck_masks_source",
        ),
        sa.ForeignKeyConstraint(
            ["monitor_id"],
            ["monitors.id"],
            name="fk_masks_monitor_id_monitors",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_masks"),
    )
    op.create_index("ix_masks_monitor_id", "masks", ["monitor_id"])

    op.create_table(
        "rules",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=_UUID_DEFAULT,
            nullable=False,
        ),
        sa.Column("monitor_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("type", sa.String(length=16), nullable=False),
        sa.Column("config", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.CheckConstraint(
            "type IN ('trigger', 'ignore')",
            name="ck_rules_type",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(config) = 'object'",
            name="ck_rules_config_object",
        ),
        sa.ForeignKeyConstraint(
            ["monitor_id"],
            ["monitors.id"],
            name="fk_rules_monitor_id_monitors",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_rules"),
    )
    op.create_index("ix_rules_monitor_id", "rules", ["monitor_id"])

    op.create_table(
        "checks",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=_UUID_DEFAULT,
            nullable=False,
        ),
        sa.Column("monitor_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            server_default=_NOW_DEFAULT,
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.String(length=16),
            server_default=sa.text("'running'"),
            nullable=False,
        ),
        sa.Column("content_hash", sa.String(length=64), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.CheckConstraint(
            "status IN ('running', 'succeeded', 'failed')",
            name="ck_checks_status",
        ),
        sa.ForeignKeyConstraint(
            ["monitor_id"],
            ["monitors.id"],
            name="fk_checks_monitor_id_monitors",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_checks"),
    )
    op.create_index(
        "ix_checks_monitor_id_started_at",
        "checks",
        ["monitor_id", "started_at"],
    )

    op.create_table(
        "snapshots",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=_UUID_DEFAULT,
            nullable=False,
        ),
        sa.Column("check_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("content", sa.LargeBinary(), nullable=False),
        sa.Column("screenshot_key", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(
            ["check_id"],
            ["checks.id"],
            name="fk_snapshots_check_id_checks",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_snapshots"),
        sa.UniqueConstraint("check_id", name="uq_snapshots_check_id"),
    )

    op.create_table(
        "change_events",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=_UUID_DEFAULT,
            nullable=False,
        ),
        sa.Column("monitor_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("check_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "report",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column(
            "typed_changes",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column("user_feedback", sa.Text(), nullable=True),
        sa.CheckConstraint(
            "jsonb_typeof(report) = 'object'",
            name="ck_change_events_report_object",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(typed_changes) = 'array'",
            name="ck_change_events_typed_changes_array",
        ),
        sa.ForeignKeyConstraint(
            ["check_id"],
            ["checks.id"],
            name="fk_change_events_check_id_checks",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["monitor_id"],
            ["monitors.id"],
            name="fk_change_events_monitor_id_monitors",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_change_events"),
        sa.UniqueConstraint("check_id", name="uq_change_events_check_id"),
    )
    op.create_index(
        "ix_change_events_monitor_id",
        "change_events",
        ["monitor_id"],
    )

    op.create_table(
        "notifications",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=_UUID_DEFAULT,
            nullable=False,
        ),
        sa.Column(
            "change_event_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column("channel", sa.String(length=32), nullable=False),
        sa.Column(
            "status",
            sa.String(length=16),
            server_default=sa.text("'pending'"),
            nullable=False,
        ),
        sa.Column(
            "payload",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=_NOW_DEFAULT,
            nullable=False,
        ),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.CheckConstraint(
            "length(trim(channel)) > 0",
            name="ck_notifications_channel_nonempty",
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'sent', 'failed')",
            name="ck_notifications_status",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(payload) = 'object'",
            name="ck_notifications_payload_object",
        ),
        sa.ForeignKeyConstraint(
            ["change_event_id"],
            ["change_events.id"],
            name="fk_notifications_change_event_id_change_events",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_notifications"),
    )
    op.create_index(
        "ix_notifications_change_event_id",
        "notifications",
        ["change_event_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_notifications_change_event_id", table_name="notifications")
    op.drop_table("notifications")
    op.drop_index("ix_change_events_monitor_id", table_name="change_events")
    op.drop_table("change_events")
    op.drop_table("snapshots")
    op.drop_index("ix_checks_monitor_id_started_at", table_name="checks")
    op.drop_table("checks")
    op.drop_index("ix_rules_monitor_id", table_name="rules")
    op.drop_table("rules")
    op.drop_index("ix_masks_monitor_id", table_name="masks")
    op.drop_table("masks")
    op.drop_index("ix_monitors_user_id", table_name="monitors")
    op.drop_index("ix_monitors_next_check_at", table_name="monitors")
    op.drop_table("monitors")
    op.drop_table("users")
