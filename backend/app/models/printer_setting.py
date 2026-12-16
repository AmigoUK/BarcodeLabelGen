"""Per-user language of a printer, keyed by its name (F42).

Keyed by name, not by device: the connector rewrites the device's printer
list on every heartbeat, and the local fast path has no device id.
"""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

PRINTER_LANGUAGES = ("zpl", "tspl", "tpcl", "system")


def _utcnow() -> datetime:
    return datetime.now(UTC)


class PrinterSetting(Base):
    __tablename__ = "printer_settings"
    __table_args__ = (UniqueConstraint("owner_id", "printer_name", name="uq_printer_setting"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    printer_name: Mapped[str] = mapped_column(String(100), nullable=False)
    language: Mapped[str] = mapped_column(String(10), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )
