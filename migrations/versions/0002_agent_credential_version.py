"""Add the version used to invalidate old agent credentials."""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0002_credential_version"
down_revision: Union[str, None] = "0001_initial"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    columns = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("agents")}
    if "credential_version" not in columns:
        op.add_column("agents", sa.Column("credential_version", sa.Integer(),
                                           server_default="0", nullable=False))


def downgrade() -> None:
    columns = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("agents")}
    if "credential_version" in columns:
        op.drop_column("agents", "credential_version")
