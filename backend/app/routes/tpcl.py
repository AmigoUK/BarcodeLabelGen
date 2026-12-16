"""HTTP endpoint for TPCL (Toshiba TEC) output — F42.

Same request shape as `/api/tspl/generate`: the live canvas or a saved
template, `{{date+x}}` placeholders evaluated, allergen emphasis applied.
"""

from __future__ import annotations

import json
from typing import Any

from flask import Blueprint, Response, jsonify, request
from flask.typing import ResponseReturnValue
from flask_login import login_required
from pydantic import ValidationError

from app.api_helpers import validation_error_response
from app.db.session import get_session
from app.routes.tspl import TsplGenerateRequest, _resolve_canvas, _resolve_template_name
from app.services import templates as tpl_svc
from app.services.emphasis_terms import all_forms
from app.services.placeholders import substitute_dates_in_canvas
from app.services.rich_text import compile_terms
from app.services.tpcl import generate_tpcl
from app.services.zpl.units import dpmm_for_dpi

tpcl_bp = Blueprint("tpcl", __name__)


@tpcl_bp.post("/tpcl/generate")
@login_required
def generate_endpoint() -> ResponseReturnValue:
    try:
        payload = TsplGenerateRequest.model_validate(request.get_json(silent=True) or {})
    except ValidationError as exc:
        return validation_error_response(exc)
    try:
        canvas_data = _resolve_canvas(payload)
    except tpl_svc.TemplateNotFoundError:
        return jsonify({"error": "template_not_found"}), 404
    except tpl_svc.TemplateAccessError:
        return jsonify({"error": "forbidden"}), 403
    if canvas_data is None:
        return jsonify({"error": "no_canvas", "detail": "provide canvas_data or template_id"}), 400

    canvas_data = substitute_dates_in_canvas(canvas_data)
    warnings: list[dict[str, Any]] = []
    emphasis = compile_terms(all_forms(get_session()))
    text = generate_tpcl(
        canvas_data, dpmm=dpmm_for_dpi(payload.dpi), warnings=warnings, emphasis=emphasis
    )

    name = "labels"
    if payload.template_id is not None:
        name = _resolve_template_name(payload.template_id) or name
    response = Response(text, mimetype="text/plain; charset=utf-8")
    response.headers["Content-Disposition"] = f'attachment; filename="{name}.tpcl.txt"'
    response.headers["Cache-Control"] = "no-store"
    if warnings:
        response.headers["X-TPCL-Warnings"] = json.dumps(warnings)
        response.headers["Access-Control-Expose-Headers"] = "X-TPCL-Warnings"
    return response
