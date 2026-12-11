from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0011_user_theme_preference"
down_revision: Union[str, None] = "0010_user_avatar"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("theme_preference", sa.String(length=8), nullable=False, server_default="system"),
    )
    op.create_check_constraint(
        "ck_users_theme_preference",
        "users",
        "theme_preference IN ('light', 'dark', 'system')",
    )


def downgrade() -> None:
    op.drop_constraint("ck_users_theme_preference", "users", type_="check")
    op.drop_column("users", "theme_preference")
