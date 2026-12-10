from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0009_individual_email_alerts"
down_revision: Union[str, None] = "0008_user_profile"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("change_alerts_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.add_column(
        "users",
        sa.Column("status_alerts_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
    )


def downgrade() -> None:
    op.drop_column("users", "status_alerts_enabled")
    op.drop_column("users", "change_alerts_enabled")
