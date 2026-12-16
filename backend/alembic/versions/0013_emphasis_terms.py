"""Emphasis terms (allergen words) + UK default seed

Revision ID: 0013_emphasis_terms
Revises: 0012_generated_files
Create Date: 2026-12-16 12:00:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0013_emphasis_terms"
down_revision: str | None = "0012_generated_files"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Literal copy of app.services.emphasis_terms.UK_DEFAULT_TERMS at the time of
# this migration (label, forms, is_allergen) — migrations must not import app code.
SEED: list[tuple[str, list[str], bool]] = [
    ("WHEAT", ["wheat", "spelt", "khorasan"], True),
    ("RYE", ["rye"], True),
    ("BARLEY", ["barley"], True),
    ("OATS", ["oat", "oats"], True),
    ("SOYA", ["soya", "soy", "soybean", "soybeans"], True),
    ("BOLD", ["bold"], False),
    ("CELERY", ["celery", "celeriac"], True),
    ("EGG", ["egg", "eggs"], True),
    ("MILK", ["milk", "butter", "cream", "cheese", "whey", "yoghurt", "lactose"], True),
    ("MUSTARD", ["mustard"], True),
    (
        "NUTS",
        [
            "nut",
            "nuts",
            "almond",
            "almonds",
            "hazelnut",
            "hazelnuts",
            "walnut",
            "walnuts",
            "cashew",
            "cashews",
            "pecan",
            "pecans",
            "brazil nut",
            "brazil nuts",
            "pistachio",
            "pistachios",
            "macadamia",
            "macadamias",
        ],
        True,
    ),
    ("PEANUTS", ["peanut", "peanuts"], True),
    ("SESAME SEEDS", ["sesame", "sesame seeds"], True),
    ("LUPIN", ["lupin", "lupine"], True),
    ("SULPHUR DIOXIDE", ["sulphur dioxide", "sulphite", "sulphites", "sulfite", "sulfites"], True),
    ("GLUTEN", ["gluten"], True),
    ("FISH", ["fish"], True),
    ("MOLLUSCS", ["mollusc", "molluscs"], True),
    ("CRUSTACEANS", ["crustacean", "crustaceans"], True),
]


def upgrade() -> None:
    table = op.create_table(
        "emphasis_terms",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("label", sa.String(length=60), nullable=False),
        sa.Column("forms", sa.JSON(), nullable=False),
        sa.Column("is_allergen", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_emphasis_terms")),
    )
    op.bulk_insert(
        table,
        [
            {"label": label, "forms": forms, "is_allergen": allergen, "sort_order": i}
            for i, (label, forms, allergen) in enumerate(SEED)
        ],
    )


def downgrade() -> None:
    op.drop_table("emphasis_terms")
