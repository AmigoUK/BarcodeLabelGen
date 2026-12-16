"""Print queue carries the printer language (F42)."""

from __future__ import annotations

from flask import Flask
from flask.testing import FlaskClient

from app.services.print_diagnostics import redact_zpl
from tests.conftest import CsrfHelper
from tests.test_devices_endpoints import _create_device, _login

TPCL = "{D0430,0600,0400|}\r\n{C|}\r\n{XS;I,0001,0002C3000|}\r\n"
TSPL = 'SIZE 60 mm, 40 mm\nCLS\nTEXT 10,10,"3",0,1,1,"Hi"\nPRINT 1'


def _job(client: FlaskClient, csrf: CsrfHelper, device_id: int, **kw: object) -> object:
    body = {"device_id": device_id, "printer": "TOSHIBA B-EX4D2", **kw}
    return client.post("/api/print-jobs", json=body, headers=csrf.headers())


def test_tpcl_job_is_queued_and_reaches_the_agent(
    app: Flask, client: FlaskClient, csrf: CsrfHelper
) -> None:
    _login(app, client, csrf)
    dev = _create_device(client, csrf)
    _agent_state(app, dev["token"], "0.8.0")
    res = _job(client, csrf, dev["device"]["id"], zpl=TPCL, language="tpcl")
    assert res.status_code == 201  # type: ignore[attr-defined]
    assert res.get_json()["job"]["language"] == "tpcl"  # type: ignore[attr-defined]

    agent = app.test_client()
    jobs = agent.get(
        "/api/agent/jobs", headers={"Authorization": f"Bearer {dev['token']}"}
    ).get_json()["jobs"]
    assert jobs[0]["language"] == "tpcl"
    assert jobs[0]["zpl"] == TPCL


def test_language_defaults_to_zpl(app: Flask, client: FlaskClient, csrf: CsrfHelper) -> None:
    _login(app, client, csrf)
    dev = _create_device(client, csrf)
    res = _job(client, csrf, dev["device"]["id"], zpl="^XA^FDx^FS^XZ")
    assert res.get_json()["job"]["language"] == "zpl"  # type: ignore[attr-defined]


def test_system_printer_is_refused(app: Flask, client: FlaskClient, csrf: CsrfHelper) -> None:
    _login(app, client, csrf)
    dev = _create_device(client, csrf)
    res = _job(client, csrf, dev["device"]["id"], zpl="^XA^XZ", language="system")
    assert res.status_code == 400  # type: ignore[attr-defined]
    assert res.get_json()["error"] == "printer_is_system"  # type: ignore[attr-defined]


def test_payload_is_validated_for_its_language(
    app: Flask, client: FlaskClient, csrf: CsrfHelper
) -> None:
    _login(app, client, csrf)
    dev = _create_device(client, csrf)
    dev_id = dev["device"]["id"]
    _agent_state(app, dev["token"], "0.8.0")
    bad_tpcl = _job(client, csrf, dev_id, zpl="^XA^FDx^FS^XZ", language="tpcl")
    assert bad_tpcl.status_code == 422  # type: ignore[attr-defined]
    assert bad_tpcl.get_json()["error"] == "invalid_payload"  # type: ignore[attr-defined]
    assert _job(client, csrf, dev_id, zpl=TSPL, language="tspl").status_code == 201  # type: ignore[attr-defined]
    bad_tspl = _job(client, csrf, dev_id, zpl="<html></html>", language="tspl")
    assert bad_tspl.status_code == 422  # type: ignore[attr-defined]


def test_diagnostics_elide_tpcl_graphics() -> None:
    data = "0123456789:;<=>?" * 20
    out = redact_zpl("{C|}\r\n{SG;0010,00020,0016,00020,0," + data + "|}\r\n{XS;I,0001,0002C3000|}")
    assert data not in out
    assert "{SG;0010,00020,0016,00020,0,<320 chars elided>|}" in out


def _agent_state(app: Flask, token: str, version: str | None) -> None:
    body: dict[str, object] = {"printers": []}
    if version:
        body["agent_version"] = version
    app.test_client().post(
        "/api/agent/state", json=body, headers={"Authorization": f"Bearer {token}"}
    )


def test_non_zpl_job_needs_connector_0_8(app: Flask, client: FlaskClient, csrf: CsrfHelper) -> None:
    _login(app, client, csrf)
    dev = _create_device(client, csrf)
    dev_id, token = dev["device"]["id"], dev["token"]
    # never connected → unknown version → refused
    res = _job(client, csrf, dev_id, zpl=TPCL, language="tpcl")
    assert res.status_code == 409  # type: ignore[attr-defined]
    assert res.get_json()["error"] == "connector_outdated"  # type: ignore[attr-defined]
    _agent_state(app, token, "0.7.0")
    assert _job(client, csrf, dev_id, zpl=TPCL, language="tpcl").status_code == 409  # type: ignore[attr-defined]
    # ZPL still fine on an old connector
    assert _job(client, csrf, dev_id, zpl="^XA^XZ").status_code == 201  # type: ignore[attr-defined]
    _agent_state(app, token, "0.8.0")
    assert _job(client, csrf, dev_id, zpl=TPCL, language="tpcl").status_code == 201  # type: ignore[attr-defined]


def test_tpcl_payload_up_to_one_megabyte_is_accepted(
    app: Flask, client: FlaskClient, csrf: CsrfHelper
) -> None:
    _login(app, client, csrf)
    dev = _create_device(client, csrf)
    _agent_state(app, dev["token"], "0.8.0")
    big = "{C|}\r\n{SG;0000,00000,0008,00001,0," + "0" * 900_000 + "|}\r\n{XS;I,0001,0002C3000|}"
    assert _job(client, csrf, dev["device"]["id"], zpl=big, language="tpcl").status_code == 201  # type: ignore[attr-defined]
