"""Company-wide words emphasised (bolded) in text blocks with "Bold allergens"."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import JSON, Boolean, DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


def _utcnow() -> datetime:
    return datetime.now(UTC)


class EmphasisTerm(Base):
    __tablename__ = "emphasis_terms"

    id: Mapped[int] = mapped_column(primary_key=True)
    # Display group, e.g. "MILK"; its lowercased text is always also a form.
    label: Mapped[str] = mapped_column(String(60), nullable=False)
    # Lowercased words/phrases matched as whole words (JSON → works on SQLite too).
    forms: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    # Display only: groups "Allergens" vs "Other emphasised words" in admin.
    is_allergen: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )
