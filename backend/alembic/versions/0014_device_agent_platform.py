"""Device: connector platform (os/arch) for print diagnostics

Revision ID: 0014_device_agent_platform
Revises: 0013_emphasis_terms
Create Date: 2026-12-16 14:00:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0014_device_agent_platform"
down_revision: str | None = "0013_emphasis_terms"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("devices", sa.Column("agent_platform", sa.String(length=50), nullable=True))


def downgrade() -> None:
    op.drop_column("devices", "agent_platform")
