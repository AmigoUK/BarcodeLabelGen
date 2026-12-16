"""Printer language per printer (F42): printer_settings + print_jobs.language

Revision ID: 0015_printer_languages
Revises: 0014_device_agent_platform
Create Date: 2026-12-16 18:00:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0015_printer_languages"
down_revision: str | None = "0014_device_agent_platform"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "printer_settings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "owner_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("printer_name", sa.String(length=100), nullable=False),
        sa.Column("language", sa.String(length=10), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("owner_id", "printer_name", name="uq_printer_setting"),
    )
    op.create_index("ix_printer_settings_owner_id", "printer_settings", ["owner_id"])
    op.add_column(
        "print_jobs",
        sa.Column("language", sa.String(length=10), nullable=False, server_default="zpl"),
    )


def downgrade() -> None:
    op.drop_column("print_jobs", "language")
    op.drop_index("ix_printer_settings_owner_id", table_name="printer_settings")
    op.drop_table("printer_settings")
