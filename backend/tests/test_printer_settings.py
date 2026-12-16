"""Per-user printer language settings (F42)."""

from __future__ import annotations

from flask import Flask
from flask.testing import FlaskClient

from app.db.session import get_session
from app.models.user import Role
from app.services.users import create_user
from tests.conftest import CsrfHelper


def _login(app: Flask, client: FlaskClient, csrf: CsrfHelper, email: str) -> None:
    with app.app_context():
        create_user(get_session(), email=email, plain_password="actorPassword123", role=Role.EDITOR)
    client.post(
        "/api/auth/login",
        json={"email": email, "password": "actorPassword123"},
        headers=csrf.headers(),
    )


def test_anonymous_is_401(client: FlaskClient) -> None:
    assert client.get("/api/printer-settings").status_code == 401


def test_upsert_and_list(app: Flask, client: FlaskClient, csrf: CsrfHelper) -> None:
    _login(app, client, csrf, "a@example.com")
    assert client.get("/api/printer-settings").get_json() == {"settings": []}

    res = client.put(
        "/api/printer-settings",
        json={"printer_name": "TOSHIBA B-EX4D2", "language": "tpcl"},
        headers=csrf.headers(),
    )
    assert res.status_code == 200
    assert res.get_json()["setting"] == {"printer_name": "TOSHIBA B-EX4D2", "language": "tpcl"}

    client.put(
        "/api/printer-settings",
        json={"printer_name": "TOSHIBA B-EX4D2", "language": "zpl"},
        headers=csrf.headers(),
    )
    assert client.get("/api/printer-settings").get_json()["settings"] == [
        {"printer_name": "TOSHIBA B-EX4D2", "language": "zpl"}
    ]


def test_invalid_language_is_400(app: Flask, client: FlaskClient, csrf: CsrfHelper) -> None:
    _login(app, client, csrf, "b@example.com")
    res = client.put(
        "/api/printer-settings",
        json={"printer_name": "X", "language": "pcl"},
        headers=csrf.headers(),
    )
    assert res.status_code == 400


def test_settings_are_per_user(app: Flask, client: FlaskClient, csrf: CsrfHelper) -> None:
    _login(app, client, csrf, "c@example.com")
    client.put(
        "/api/printer-settings",
        json={"printer_name": "Office", "language": "system"},
        headers=csrf.headers(),
    )
    client.post("/api/auth/logout", headers=csrf.headers())
    _login(app, client, csrf, "d@example.com")
    assert client.get("/api/printer-settings").get_json() == {"settings": []}
