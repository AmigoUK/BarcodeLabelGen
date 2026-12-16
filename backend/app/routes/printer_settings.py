"""Printer language per printer name, per user (F42)."""

from __future__ import annotations

from typing import Literal

from flask import Blueprint, jsonify, request
from flask.typing import ResponseReturnValue
from flask_login import current_user, login_required
from pydantic import BaseModel, Field, ValidationError

from app.api_helpers import validation_error_response
from app.db.session import get_session
from app.services import printer_settings as svc

printer_settings_bp = Blueprint("printer_settings", __name__)

PrinterLanguage = Literal["zpl", "tspl", "tpcl", "system"]


class PrinterSettingRequest(BaseModel):
    printer_name: str = Field(min_length=1, max_length=100)
    language: PrinterLanguage


@printer_settings_bp.get("/printer-settings")
@login_required
def list_settings() -> ResponseReturnValue:
    rows = svc.list_settings(get_session(), owner_id=current_user.id)
    return jsonify({"settings": [svc.to_public(r) for r in rows]})


@printer_settings_bp.put("/printer-settings")
@login_required
def put_setting() -> ResponseReturnValue:
    try:
        payload = PrinterSettingRequest.model_validate(request.get_json(silent=True) or {})
    except ValidationError as exc:
        return validation_error_response(exc)
    row = svc.upsert(
        get_session(),
        owner_id=current_user.id,
        printer_name=payload.printer_name.strip(),
        language=payload.language,
    )
    return jsonify({"setting": svc.to_public(row)})
