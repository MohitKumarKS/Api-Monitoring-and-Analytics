"""Add gateway settings on apis, source column on logs, and health_checks table.

Revision ID: 0002_gateway_and_health_checks
Revises: 0001_initial_schema
Create Date: 2026-12-29
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0002_gateway_and_health_checks"
down_revision: Union[str, None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("apis") as batch_op:
        batch_op.add_column(
            sa.Column(
                "health_check_path",
                sa.String(length=255),
                nullable=False,
                server_default="/health",
            )
        )
        batch_op.add_column(
            sa.Column(
                "timeout_seconds",
                sa.Float(),
                nullable=False,
                server_default="10.0",
            )
        )

    with op.batch_alter_table("logs") as batch_op:
        batch_op.add_column(
            sa.Column(
                "source",
                sa.String(length=32),
                nullable=False,
                server_default="direct",
            )
        )
        batch_op.create_index("ix_logs_source", ["source"], unique=False)

    op.create_table(
        "health_checks",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("api_id", sa.Integer(), nullable=False),
        sa.Column("status_code", sa.Integer(), nullable=True),
        sa.Column("response_time_ms", sa.Integer(), nullable=False),
        sa.Column("is_healthy", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("error_message", sa.String(length=255), nullable=True),
        sa.Column("checked_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["api_id"], ["apis.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_health_checks_id", "health_checks", ["id"], unique=False)
    op.create_index("ix_health_checks_api_id", "health_checks", ["api_id"], unique=False)
    op.create_index("ix_health_checks_checked_at", "health_checks", ["checked_at"], unique=False)
    op.create_index(
        "ix_health_checks_api_checked", "health_checks", ["api_id", "checked_at"], unique=False
    )


def downgrade() -> None:
    op.drop_index("ix_health_checks_api_checked", table_name="health_checks")
    op.drop_index("ix_health_checks_checked_at", table_name="health_checks")
    op.drop_index("ix_health_checks_api_id", table_name="health_checks")
    op.drop_index("ix_health_checks_id", table_name="health_checks")
    op.drop_table("health_checks")

    with op.batch_alter_table("logs") as batch_op:
        batch_op.drop_index("ix_logs_source")
        batch_op.drop_column("source")

    with op.batch_alter_table("apis") as batch_op:
        batch_op.drop_column("timeout_seconds")
        batch_op.drop_column("health_check_path")
