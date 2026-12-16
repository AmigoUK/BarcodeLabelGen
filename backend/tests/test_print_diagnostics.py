"""Print diagnostics: copyable text report for a device / failed job."""

from __future__ import annotations

from flask import Flask
from flask.testing import FlaskClient

from app.services.print_diagnostics import redact_zpl, summarize_zpl
from tests.conftest import CsrfHelper
from tests.test_agent_endpoints import _bearer, _queue_job, _setup

GFA = "^FO1,1^GFA,282,282,6,:Z64:" + "A" * 500 + ":386D^FS"


def test_redact_elides_graphic_data() -> None:
    out = redact_zpl("^XA" + GFA + "^XZ")
    assert "A" * 50 not in out
    assert ":Z64:<500 chars elided>:386D" in out


def test_redact_truncates_long_payload() -> None:
    out = redact_zpl("^XA^FD" + "x" * 30_000 + "^FS^XZ", limit=1000)
    assert len(out) < 1200
    assert "truncated" in out


def test_summarize_counts() -> None:
    s = summarize_zpl("^XA^CI28" + GFA + "^PQ3^XZ\n^XA^FDb^FS^XZ")
    assert s == {
        "bytes": len(("^XA^CI28" + GFA + "^PQ3^XZ\n^XA^FDb^FS^XZ").encode()),
        "labels": 2,
        "graphics": 1,
        "pq": True,
        "ci": "28",
        "line_breaks_in_fd": False,
    }


def test_summarize_flags_raw_newlines_in_field_data() -> None:
    assert summarize_zpl("^XA^FDa\nb^FS^XZ")["line_breaks_in_fd"] is True


def test_agent_state_stores_platform_and_driver(
    app: Flask, client: FlaskClient, csrf: CsrfHelper
) -> None:
    _id, token = _setup(app, client, csrf)
    resp = client.post(
        "/api/agent/state",
        json={
            "agent_version": "0.7.0",
            "platform": "windows/amd64",
            "printers": [
                {"name": "ZDesigner GK420d", "kind": "local", "driver": "ZDesigner GK420d"}
            ],
        },
        headers=_bearer(token),
    )
    assert resp.status_code == 200
    dev = client.get("/api/devices").get_json()["devices"][0]
    assert dev["agent_platform"] == "windows/amd64"
    assert dev["printers"][0]["driver"] == "ZDesigner GK420d"


def test_device_report_with_failed_job(app: Flask, client: FlaskClient, csrf: CsrfHelper) -> None:
    device_id, token = _setup(app, client, csrf)
    client.post(
        "/api/agent/state",
        json={
            "agent_version": "0.6.1",
            "platform": "windows/amd64",
            "printers": [{"name": "Zebra-1", "kind": "local", "driver": "ZDesigner GK420d"}],
        },
        headers=_bearer(token),
    )
    job_id = _queue_job(client, csrf, device_id)
    client.get("/api/agent/jobs", headers=_bearer(token))
    client.post(
        f"/api/agent/jobs/{job_id}/status",
        json={"status": "error", "error": "printer Zebra-1 (local queue): The data is invalid."},
        headers=_bearer(token),
    )
    resp = client.get(f"/api/devices/{device_id}/diagnostics?job_id={job_id}")
    assert resp.status_code == 200
    report = resp.get_json()["report"]
    for part in (
        "BarcodeLabelGen print diagnostics",
        "app: ",
        "name: Hala",
        "connector: 0.6.1",
        "platform: windows/amd64",
        "Zebra-1 [local] driver=ZDesigner GK420d",
        f"== Job #{job_id} ==",
        "status: error",
        "The data is invalid.",
        "labels: 1",
        "^XA^FDjob^FS^XZ",
        "== Recent jobs",
    ):
        assert part in report, part
    assert "token" not in report.lower()


def test_device_report_without_job(app: Flask, client: FlaskClient, csrf: CsrfHelper) -> None:
    device_id, _token = _setup(app, client, csrf)
    report = client.get(f"/api/devices/{device_id}/diagnostics").get_json()["report"]
    assert "last seen: never" in report and "== Job" not in report


def test_report_rejects_foreign_device_and_job(
    app: Flask, client: FlaskClient, csrf: CsrfHelper
) -> None:
    device_id, _token = _setup(app, client, csrf)
    assert client.get(f"/api/devices/{device_id + 99}/diagnostics").status_code == 404
    assert client.get(f"/api/devices/{device_id}/diagnostics?job_id=12345").status_code == 404
    client.post("/api/auth/logout", headers=csrf.headers())
    assert client.get(f"/api/devices/{device_id}/diagnostics").status_code == 401
