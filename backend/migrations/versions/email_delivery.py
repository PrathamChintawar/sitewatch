from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0004_email_delivery"
down_revision: Union[str, None] = "0003_worker_controls"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "email_digest_cadence",
            sa.String(length=8),
            server_default="hourly",
            nullable=False,
        ),
    )
    op.create_check_constraint(
        "ck_users_email_digest_cadence",
        "users",
        "email_digest_cadence IN ('hourly', 'daily')",
    )

    op.drop_constraint("ck_notifications_status", "notifications", type_="check")
    op.create_check_constraint(
        "ck_notifications_status",
        "notifications",
        "status IN ('pending', 'sending', 'sent', 'failed')",
    )
    op.add_column(
        "notifications",
        sa.Column(
            "attempts",
            sa.Integer(),
            server_default="0",
            nullable=False,
        ),
    )
    op.add_column(
        "notifications",
        sa.Column(
            "next_attempt_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.add_column(
        "notifications",
        sa.Column("locked_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_check_constraint(
        "ck_notifications_lock_state",
        "notifications",
        "(status = 'sending' AND locked_at IS NOT NULL) "
        "OR (status != 'sending' AND locked_at IS NULL)",
    )
    op.create_check_constraint(
        "ck_notifications_attempts_nonnegative",
        "notifications",
        "attempts >= 0",
    )
    op.create_index(
        "ix_notifications_email_delivery",
        "notifications",
        ["channel", "status", "next_attempt_at"],
    )

    op.create_table(
        "email_daily_quotas",
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("utc_date", sa.Date(), nullable=False),
        sa.Column("attempts", sa.Integer(), server_default="0", nullable=False),
        sa.CheckConstraint(
            "attempts >= 0",
            name="ck_email_daily_quotas_attempts_nonnegative",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_email_daily_quotas_user_id_users",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "user_id",
            "utc_date",
            name="pk_email_daily_quotas",
        ),
    )


def downgrade() -> None:
    op.drop_table("email_daily_quotas")
    op.drop_index(
        "ix_notifications_email_delivery",
        table_name="notifications",
    )
    op.drop_constraint(
        "ck_notifications_attempts_nonnegative",
        "notifications",
        type_="check",
    )
    op.drop_constraint(
        "ck_notifications_lock_state",
        "notifications",
        type_="check",
    )
    op.execute(
        sa.text(
            "UPDATE notifications "
            "SET status = 'pending', locked_at = NULL "
            "WHERE status = 'sending'"
        )
    )
    op.drop_column("notifications", "locked_at")
    op.drop_column("notifications", "next_attempt_at")
    op.drop_column("notifications", "attempts")
    op.drop_constraint("ck_notifications_status", "notifications", type_="check")
    op.create_check_constraint(
        "ck_notifications_status",
        "notifications",
        "status IN ('pending', 'sent', 'failed')",
    )
    op.drop_constraint(
        "ck_users_email_digest_cadence",
        "users",
        type_="check",
    )
    op.drop_column("users", "email_digest_cadence")
