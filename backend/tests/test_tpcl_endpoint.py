"""HTTP layer for /api/tpcl/generate (F42)."""

from __future__ import annotations

import json

from flask import Flask
from flask.testing import FlaskClient

from app.db.session import get_session
from app.models.user import Role
from app.services.users import create_user
from tests.conftest import CsrfHelper

_CANVAS = {
    "stage": {"width_mm": 50, "height_mm": 30},
    "objects": [
        {"id": "t", "type": "text", "x": 5, "y": 5, "fontSize": 3, "text": "Hi"},
        {"id": "i", "type": "image", "x": 0, "y": 0},
    ],
}


def _login(app: Flask, client: FlaskClient, csrf: CsrfHelper) -> None:
    with app.app_context():
        create_user(
            get_session(), email="tpcl@example.com", plain_password="password123!", role=Role.EDITOR
        )
    client.post(
        "/api/auth/login",
        json={"email": "tpcl@example.com", "password": "password123!"},
        headers=csrf.headers(),
    )


def test_unauthenticated_is_401(client: FlaskClient, csrf: CsrfHelper) -> None:
    res = client.post("/api/tpcl/generate", json={"canvas_data": _CANVAS}, headers=csrf.headers())
    assert res.status_code == 401


def test_returns_tpcl_with_warnings(app: Flask, client: FlaskClient, csrf: CsrfHelper) -> None:
    _login(app, client, csrf)
    res = client.post(
        "/api/tpcl/generate", json={"canvas_data": _CANVAS, "dpi": 203}, headers=csrf.headers()
    )
    assert res.status_code == 200
    body = res.get_data(as_text=True)
    assert body.startswith("{D0330,0500,0300|}")
    assert "{SG;" in body and "{XS;I,0001" in body
    warnings = json.loads(res.headers["X-TPCL-Warnings"])
    assert warnings[0]["object_id"] == "i"


def test_missing_canvas_is_400(app: Flask, client: FlaskClient, csrf: CsrfHelper) -> None:
    _login(app, client, csrf)
    res = client.post("/api/tpcl/generate", json={}, headers=csrf.headers())
    assert res.status_code == 400
