"""Add rate_limit_rpm column on apis table.

Revision ID: 0004_api_rate_limit
Revises: 0003_api_keys_table
Create Date: 2026-12-29
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0004_api_rate_limit"
down_revision: Union[str, None] = "0003_api_keys_table"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("apis") as batch_op:
        batch_op.add_column(
            sa.Column(
                "rate_limit_rpm",
                sa.Integer(),
                nullable=False,
                server_default="120",
            )
        )


def downgrade() -> None:
    with op.batch_alter_table("apis") as batch_op:
        batch_op.drop_column("rate_limit_rpm")
