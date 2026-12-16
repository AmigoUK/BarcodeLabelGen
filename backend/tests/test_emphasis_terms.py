from __future__ import annotations

from flask import Flask
from flask.testing import FlaskClient

from app.db.session import get_session
from app.models.user import Role
from app.services.emphasis_terms import UK_DEFAULT_TERMS, all_forms, restore_defaults
from app.services.users import create_user
from tests.conftest import CsrfHelper


def _login_as(app: Flask, client: FlaskClient, csrf: CsrfHelper, role: Role) -> None:
    email, password = f"{role.value}@example.com", "actorPassword123"
    with app.app_context():
        create_user(get_session(), email=email, plain_password=password, role=role)
    client.post(
        "/api/auth/login", json={"email": email, "password": password}, headers=csrf.headers()
    )


def _seed(app: Flask) -> None:
    with app.app_context():
        restore_defaults(get_session())


def test_uk_defaults_shape() -> None:
    labels = [t["label"] for t in UK_DEFAULT_TERMS]
    assert len(labels) == 19
    assert {"BOLD", "OATS", "CRUSTACEANS", "SULPHUR DIOXIDE", "SESAME SEEDS"} <= set(labels)
    bold = next(t for t in UK_DEFAULT_TERMS if t["label"] == "BOLD")
    assert bold["is_allergen"] is False


def test_all_forms_after_restore(app: Flask) -> None:
    _seed(app)
    with app.app_context():
        forms = all_forms(get_session())
    assert {"bold", "spelt", "sesame seeds", "wheat", "crustaceans"} <= set(forms)


def test_anonymous_get_is_401(client: FlaskClient) -> None:
    assert client.get("/api/emphasis-terms").status_code == 401


def test_editor_can_read(app: Flask, client: FlaskClient, csrf: CsrfHelper) -> None:
    _seed(app)
    _login_as(app, client, csrf, Role.EDITOR)
    res = client.get("/api/emphasis-terms")
    assert res.status_code == 200
    terms = res.get_json()["terms"]
    assert len(terms) == 19
    assert terms[0]["label"] == "WHEAT"
    assert set(terms[0]) == {"id", "label", "forms", "is_allergen"}


def test_editor_cannot_write(app: Flask, client: FlaskClient, csrf: CsrfHelper) -> None:
    _login_as(app, client, csrf, Role.EDITOR)
    res = client.put(
        "/api/admin/emphasis-terms",
        json={"terms": [{"label": "X", "forms": ["x"], "is_allergen": True}]},
        headers=csrf.headers(),
    )
    assert res.status_code == 403


def test_admin_replace_normalises(app: Flask, client: FlaskClient, csrf: CsrfHelper) -> None:
    _seed(app)
    _login_as(app, client, csrf, Role.ADMIN)
    res = client.put(
        "/api/admin/emphasis-terms",
        json={
            "terms": [
                {"label": " Milk ", "forms": ["  Butter ", "butter", "CREAM"], "is_allergen": True},
                {"label": "BOLD", "forms": [], "is_allergen": False},
            ]
        },
        headers=csrf.headers(),
    )
    assert res.status_code == 200, res.get_json()
    terms = res.get_json()["terms"]
    assert [t["label"] for t in terms] == ["Milk", "BOLD"]
    assert terms[0]["forms"] == ["milk", "butter", "cream"]
    assert terms[1]["forms"] == ["bold"]
    assert len(client.get("/api/emphasis-terms").get_json()["terms"]) == 2


def _put(client: FlaskClient, csrf: CsrfHelper, terms: object) -> int:
    res = client.put("/api/admin/emphasis-terms", json={"terms": terms}, headers=csrf.headers())
    return res.status_code


def test_admin_invalid_payloads_leave_list(
    app: Flask, client: FlaskClient, csrf: CsrfHelper
) -> None:
    _seed(app)
    _login_as(app, client, csrf, Role.ADMIN)
    assert _put(client, csrf, []) == 400
    assert _put(client, csrf, [{"label": "X", "forms": ["   "], "is_allergen": True}]) == 400
    assert _put(client, csrf, [{"label": "", "forms": ["x"], "is_allergen": True}]) == 400
    assert _put(client, csrf, [{"label": "X", "forms": ["f"] * 31, "is_allergen": True}]) == 400
    assert _put(client, csrf, [{"label": "X", "forms": ["a" * 61], "is_allergen": True}]) == 400
    too_many = [{"label": f"L{i}", "forms": [], "is_allergen": True} for i in range(201)]
    assert _put(client, csrf, too_many) == 400
    assert len(client.get("/api/emphasis-terms").get_json()["terms"]) == 19


def test_admin_restore_defaults(app: Flask, client: FlaskClient, csrf: CsrfHelper) -> None:
    _login_as(app, client, csrf, Role.ADMIN)
    _put(client, csrf, [{"label": "ONLY", "forms": [], "is_allergen": True}])
    res = client.post("/api/admin/emphasis-terms/restore-defaults", headers=csrf.headers())
    assert res.status_code == 200
    assert len(res.get_json()["terms"]) == 19
