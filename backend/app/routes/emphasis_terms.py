"""Emphasis terms (allergen word list): read for everyone, edit for admins."""

from __future__ import annotations

from flask import Blueprint, jsonify, request
from flask.typing import ResponseReturnValue
from flask_login import login_required
from pydantic import ValidationError

from app.api_helpers import validation_error_response
from app.auth.decorators import admin_required
from app.db.session import get_session
from app.models.emphasis_term import EmphasisTerm
from app.schemas.emphasis_terms import ReplaceTermsRequest
from app.services import emphasis_terms as svc

emphasis_terms_bp = Blueprint("emphasis_terms", __name__)


def _payload(terms: list[EmphasisTerm]) -> ResponseReturnValue:
    return jsonify({"terms": [svc.to_public(t) for t in terms]})


@emphasis_terms_bp.get("/emphasis-terms")
@login_required
def list_terms() -> ResponseReturnValue:
    return _payload(svc.list_terms(get_session()))


@emphasis_terms_bp.put("/admin/emphasis-terms")
@admin_required
def replace_terms() -> ResponseReturnValue:
    try:
        payload = ReplaceTermsRequest.model_validate(request.get_json(silent=True) or {})
    except ValidationError as exc:
        return validation_error_response(exc)
    return _payload(svc.replace_all(get_session(), payload.terms))


@emphasis_terms_bp.post("/admin/emphasis-terms/restore-defaults")
@admin_required
def restore_defaults() -> ResponseReturnValue:
    return _payload(svc.restore_defaults(get_session()))
