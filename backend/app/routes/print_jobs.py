"""Print-queue endpoints (session auth) — submit ZPL to a connector device."""

from __future__ import annotations

from flask import Blueprint, jsonify, request
from flask.typing import ResponseReturnValue
from flask_login import current_user, login_required
from pydantic import ValidationError

from app.api_helpers import validation_error_response
from app.db.session import get_session
from app.schemas.device import PrintJobCreateRequest, PrintJobPublic
from app.services import devices as dev_svc
from app.services import print_jobs as pj_svc
from app.services.tpcl import InvalidTpclError, validate_tpcl
from app.services.tspl import InvalidTsplError, validate_tspl
from app.services.zpl import InvalidZplError, validate_zpl

print_jobs_bp = Blueprint("print_jobs", __name__)

_MIN_LANGUAGES_CONNECTOR = (0, 8, 0)


def _connector_speaks_languages(version: str | None) -> bool:
    """Connectors before 0.8.0 send any payload raw without checking it, so
    TSPL/TPCL only go to a connector known to be 0.8.0+."""
    if not version:
        return False
    parts: list[int] = []
    for piece in version.strip().lstrip("v").split(".")[:3]:
        digits = "".join(c for c in piece if c.isdigit())
        if not digits:
            return False
        parts.append(int(digits))
    return tuple(parts + [0] * (3 - len(parts))) >= _MIN_LANGUAGES_CONNECTOR


@print_jobs_bp.post("/print-jobs")
@login_required
def create_print_job() -> ResponseReturnValue:
    try:
        payload = PrintJobCreateRequest.model_validate(request.get_json(silent=True) or {})
    except ValidationError as exc:
        return validation_error_response(exc)

    if payload.language == "system":
        return jsonify(
            {
                "error": "printer_is_system",
                "detail": "a regular printer can't take raw label data; download the PDF",
            }
        ), 400
    # F29: never queue something a printer can't print — a mispasted
    # HTML error page or PDF gets a readable rejection instead.
    if payload.language == "zpl":
        try:
            validate_zpl(payload.zpl)
        except InvalidZplError as exc:
            return jsonify(
                {"error": "invalid_zpl", "reason": exc.reason, "detail": exc.detail}
            ), 422
    else:
        check = validate_tpcl if payload.language == "tpcl" else validate_tspl
        try:
            check(payload.zpl)
        except (InvalidTpclError, InvalidTsplError) as exc:
            return jsonify(
                {"error": "invalid_payload", "reason": exc.reason, "detail": exc.detail}
            ), 422

    session = get_session()
    try:
        device = dev_svc.get_owned_device(
            session,
            payload.device_id,
            owner_id=current_user.id,
            is_admin=getattr(current_user, "is_admin", False),
        )
    except dev_svc.DeviceNotFoundError:
        return jsonify({"error": "device_not_found"}), 404

    if payload.language != "zpl" and not _connector_speaks_languages(device.agent_version):
        return jsonify(
            {
                "error": "connector_outdated",
                "detail": "the connector must be 0.8.0 or newer to print "
                + payload.language.upper(),
            }
        ), 409

    job = pj_svc.create_job(
        session,
        device_id=device.id,
        created_by=current_user.id,
        printer=payload.printer,
        zpl=payload.zpl,
        copies=payload.copies,
        language=payload.language,
    )
    return jsonify({"job": PrintJobPublic.model_validate(job).model_dump(mode="json")}), 201


@print_jobs_bp.get("/print-jobs")
@login_required
def list_print_jobs() -> ResponseReturnValue:
    limit = min(request.args.get("limit", default=50, type=int) or 50, 200)
    session = get_session()
    jobs = pj_svc.list_jobs_for_user(session, user_id=current_user.id, limit=limit)
    return jsonify(
        {"jobs": [PrintJobPublic.model_validate(j).model_dump(mode="json") for j in jobs]}
    )
