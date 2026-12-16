"""Per-user printer language settings (F42)."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.printer_setting import PrinterSetting


def list_settings(session: Session, *, owner_id: int) -> list[PrinterSetting]:
    stmt = (
        select(PrinterSetting)
        .where(PrinterSetting.owner_id == owner_id)
        .order_by(PrinterSetting.printer_name)
    )
    return list(session.scalars(stmt))


def upsert(session: Session, *, owner_id: int, printer_name: str, language: str) -> PrinterSetting:
    row = session.scalar(
        select(PrinterSetting).where(
            PrinterSetting.owner_id == owner_id, PrinterSetting.printer_name == printer_name
        )
    )
    if row is None:
        row = PrinterSetting(owner_id=owner_id, printer_name=printer_name, language=language)
        session.add(row)
    else:
        row.language = language
    session.commit()
    session.refresh(row)
    return row


def to_public(row: PrinterSetting) -> dict[str, str]:
    return {"printer_name": row.printer_name, "language": row.language}
