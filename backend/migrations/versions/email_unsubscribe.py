from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0007_email_unsubscribe"
down_revision: Union[str, None] = "0006_password_auth"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "email_notifications_enabled",
            sa.Boolean(),
            server_default=sa.true(),
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_column("users", "email_notifications_enabled")
