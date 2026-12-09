from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0003_worker_controls"
down_revision: Union[str, None] = "0002_jobs_queue"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_constraint("ck_monitors_status", "monitors", type_="check")
    op.create_check_constraint(
        "ck_monitors_status",
        "monitors",
        "status IN ('active', 'blocked', 'broken', 'paused')",
    )

    op.add_column(
        "checks",
        sa.Column("job_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_foreign_key(
        "fk_checks_job_id_jobs",
        "checks",
        "jobs",
        ["job_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_checks_job_id", "checks", ["job_id"])

    op.add_column(
        "notifications",
        sa.Column("monitor_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_foreign_key(
        "fk_notifications_monitor_id_monitors",
        "notifications",
        "monitors",
        ["monitor_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.execute(
        sa.text(
            "UPDATE notifications AS notification "
            "SET monitor_id = change_event.monitor_id "
            "FROM change_events AS change_event "
            "WHERE notification.change_event_id = change_event.id"
        )
    )
    op.alter_column("notifications", "monitor_id", nullable=False)
    op.alter_column("notifications", "change_event_id", nullable=True)
    op.create_index(
        "ix_notifications_monitor_id",
        "notifications",
        ["monitor_id"],
    )

    op.create_table(
        "domain_rate_limits",
        sa.Column("hostname", sa.String(length=253), nullable=False),
        sa.Column(
            "next_allowed_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("hostname", name="pk_domain_rate_limits"),
    )


def downgrade() -> None:
    op.drop_table("domain_rate_limits")

    op.drop_index("ix_notifications_monitor_id", table_name="notifications")
    op.execute(
        sa.text("DELETE FROM notifications WHERE change_event_id IS NULL")
    )
    op.alter_column("notifications", "change_event_id", nullable=False)
    op.drop_constraint(
        "fk_notifications_monitor_id_monitors",
        "notifications",
        type_="foreignkey",
    )
    op.drop_column("notifications", "monitor_id")

    op.drop_index("ix_checks_job_id", table_name="checks")
    op.drop_constraint("fk_checks_job_id_jobs", "checks", type_="foreignkey")
    op.drop_column("checks", "job_id")

    op.execute(
        sa.text(
            "UPDATE monitors SET status = 'active' "
            "WHERE status IN ('blocked', 'broken')"
        )
    )
    op.drop_constraint("ck_monitors_status", "monitors", type_="check")
    op.create_check_constraint(
        "ck_monitors_status",
        "monitors",
        "status IN ('active', 'paused')",
    )
