"""Sanity gate for TPCL payloads (mirror of the F29 ZPL gate)."""

from __future__ import annotations


class InvalidTpclError(ValueError):
    def __init__(self, reason: str, detail: str) -> None:
        super().__init__(detail)
        self.reason = reason
        self.detail = detail


def validate_tpcl(text: str) -> None:
    s = (text or "").strip()
    if not s:
        raise InvalidTpclError("empty", "payload is empty")
    if not s.startswith("{"):
        raise InvalidTpclError("not_tpcl", "payload does not start with a TPCL command '{'")
    if "{XS" not in s:
        raise InvalidTpclError("no_issue", "payload contains no {XS issue command")
