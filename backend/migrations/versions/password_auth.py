from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0006_password_auth"
down_revision: Union[str, None] = "0005_google_auth"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("users", sa.Column("password_hash", sa.String(255), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "password_hash")
