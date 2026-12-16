"""Copyable plain-text diagnostics for connector printing (device + job).

Meant to be pasted into a support conversation: app/connector versions,
platform, printers (kind, address, driver), the job's status / error /
timestamps, payload facts and the ZPL itself with bitmap data elided. Never
includes the device token (only its hash is stored anyway).
"""

from __future__ import annotations

import re
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.device import Device
from app.models.print_job import PrintJob
from app.version import APP_VERSION

ZPL_LIMIT = 20_000
RECENT_JOBS = 10

_Z64_RE = re.compile(r"(:Z64:)([A-Za-z0-9+/=]+)(:[0-9A-Fa-f]{4})")
_HEX_GF_RE = re.compile(r"(\^GFA,\d+,\d+,\d+,)([0-9A-Fa-f]{64,})")
_SG_RE = re.compile(r"(\{SG;\d+,\d+,\d+,\d+,\d,)([0-?]{16,})(\|\})")
_CI_RE = re.compile(r"\^CI(\d+)", re.IGNORECASE)
_FD_RE = re.compile(r"\^FD(.*?)\^FS", re.DOTALL)


def redact_zpl(zpl: str, *, limit: int = ZPL_LIMIT) -> str:
    """ZPL with graphic payloads replaced by a length marker, then truncated."""
    out = _Z64_RE.sub(lambda m: f"{m[1]}<{len(m[2])} chars elided>{m[3]}", zpl)
    out = _HEX_GF_RE.sub(lambda m: f"{m[1]}<{len(m[2])} hex chars elided>", out)
    out = _SG_RE.sub(lambda m: f"{m[1]}<{len(m[2])} chars elided>{m[3]}", out)
    if len(out) > limit:
        out = out[:limit] + f"\n… [truncated, {len(out) - limit} more chars]"
    return out


def summarize_zpl(zpl: str) -> dict[str, object]:
    upper = zpl.upper()
    ci = _CI_RE.search(zpl)
    return {
        "bytes": len(zpl.encode("utf-8")),
        "labels": upper.count("^XA"),
        "graphics": upper.count("^GF"),
        "pq": "^PQ" in upper,
        "ci": ci[1] if ci else None,
        "line_breaks_in_fd": any("\n" in m[1] for m in _FD_RE.finditer(zpl)),
    }


def _ts(value: datetime | None) -> str:
    if value is None:
        return "-"
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(UTC).strftime("%Y-%m-%d %H:%M:%S UTC")


def _printer_line(p: dict[str, object]) -> str:
    name = p.get("name") or "?"
    kind = p.get("kind") or "network"
    parts = [f"  - {name} [{kind}]"]
    if kind != "local" and p.get("host"):
        parts.append(f"{p.get('host')}:{p.get('port') or 9100}")
    if p.get("driver"):
        parts.append(f"driver={p.get('driver')}")
    return " ".join(parts)


def build_report(session: Session, *, device: Device, job: PrintJob | None) -> str:
    now = datetime.now(UTC)
    lines = [
        "BarcodeLabelGen print diagnostics",
        f"generated: {_ts(now)}  app: {APP_VERSION}",
        "",
        "== Device ==",
        f"name: {device.name}  (id {device.id})",
        f"connector: {device.agent_version or 'unknown'}"
        f"  platform: {device.agent_platform or 'unknown'}",
    ]
    if device.last_seen_at is None:
        lines.append("last seen: never")
    else:
        seen = device.last_seen_at
        if seen.tzinfo is None:
            seen = seen.replace(tzinfo=UTC)
        lines.append(f"last seen: {_ts(seen)} ({int((now - seen).total_seconds())} s ago)")
    printers = list(device.printers or [])
    lines.append(f"printers ({len(printers)}):")
    lines.extend(_printer_line(p) for p in printers if isinstance(p, dict))

    if job is not None:
        facts = summarize_zpl(job.zpl)
        lines += [
            "",
            f"== Job #{job.id} ==",
            f"status: {job.status}  printer: {job.printer}  copies: {job.copies}"
            f"  language: {job.language}",
            f"created: {_ts(job.created_at)}  sent: {_ts(job.sent_at)}"
            f"  finished: {_ts(job.finished_at)}",
            f"error: {job.error or '-'}",
            "payload: {bytes} bytes, labels: {labels}, graphics (^GF): {graphics},"
            " ^PQ: {pq}, ^CI: {ci}, raw line breaks in ^FD: {line_breaks_in_fd}".format(**facts),
            f"--- {job.language.upper()} (graphic data elided) ---",
            redact_zpl(job.zpl),
            f"--- end {job.language.upper()} ---",
        ]

    recent = session.scalars(
        select(PrintJob)
        .where(PrintJob.device_id == device.id)
        .order_by(PrintJob.created_at.desc(), PrintJob.id.desc())
        .limit(RECENT_JOBS)
    ).all()
    lines += ["", f"== Recent jobs ({len(recent)}) =="]
    for j in recent:
        err = (j.error or "").replace("\n", " ")
        if len(err) > 160:
            err = err[:160] + "…"
        lines.append(
            f"#{j.id} {_ts(j.created_at)} {j.status} {j.printer} x{j.copies} {j.language}"
            + (f" — {err}" if err else "")
        )
    return "\n".join(lines) + "\n"
