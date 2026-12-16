"""Sanity gate for TSPL payloads (mirror of the F29 ZPL gate)."""

from __future__ import annotations

import re

_PRINT_RE = re.compile(r"^\s*PRINT\s+\d", re.MULTILINE)


class InvalidTsplError(ValueError):
    def __init__(self, reason: str, detail: str) -> None:
        super().__init__(detail)
        self.reason = reason
        self.detail = detail


def validate_tspl(text: str) -> None:
    s = (text or "").strip()
    if not s:
        raise InvalidTsplError("empty", "payload is empty")
    if s.startswith(("<", "%PDF", "{", "^XA")):
        raise InvalidTsplError("not_tspl", "payload is not TSPL")
    if not _PRINT_RE.search(s):
        raise InvalidTsplError("no_print", "payload contains no PRINT command")
