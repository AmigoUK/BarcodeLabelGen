"""Rich-text core vs. the shared vectors (also run by the frontend)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from app.services.rich_text import (
    Line,
    Run,
    apply_emphasis,
    compile_terms,
    escape_text,
    parse,
    serialize,
    strip_to_plain,
)

VECTORS: dict[str, Any] = json.loads(
    (Path(__file__).resolve().parents[2] / "docs/fixtures/rich-text-vectors.json").read_text(
        encoding="utf-8"
    )
)


def _to_json(lines: list[Line]) -> list[dict[str, Any]]:
    return [
        {
            "heading": ln.heading,
            "runs": [
                {"text": r.text, "bold": r.bold, "italic": r.italic, "underline": r.underline}
                for r in ln.runs
            ],
        }
        for ln in lines
    ]


def _from_json(lines: list[dict[str, Any]]) -> list[Line]:
    return [Line(heading=ln["heading"], runs=tuple(Run(**r) for r in ln["runs"])) for ln in lines]


@pytest.mark.parametrize("case", VECTORS["parse"], ids=lambda c: repr(c["markup"]))
def test_parse(case: dict[str, Any]) -> None:
    assert _to_json(parse(case["markup"])) == case["lines"]


@pytest.mark.parametrize("case", VECTORS["serialize"], ids=lambda c: repr(c["markup"]))
def test_serialize(case: dict[str, Any]) -> None:
    assert serialize(_from_json(case["lines"])) == case["markup"]


@pytest.mark.parametrize("case", VECTORS["escape"], ids=lambda c: repr(c["text"]))
def test_escape(case: dict[str, Any]) -> None:
    assert escape_text(case["text"]) == case["escaped"]


@pytest.mark.parametrize("case", VECTORS["strip"], ids=lambda c: repr(c["markup"]))
def test_strip(case: dict[str, Any]) -> None:
    assert strip_to_plain(case["markup"]) == case["plain"]


@pytest.mark.parametrize("case", VECTORS["emphasis"], ids=lambda c: repr(c["markup"]))
def test_emphasis(case: dict[str, Any]) -> None:
    pattern = compile_terms(case["forms"])
    assert serialize(apply_emphasis(parse(case["markup"]), pattern)) == case["expected"]


def test_compile_terms_empty_is_none() -> None:
    assert compile_terms([]) is None
    assert compile_terms(["  ", ""]) is None


def test_parse_canonical_round_trip() -> None:
    for case in VECTORS["parse"]:
        once = serialize(parse(case["markup"]))
        assert serialize(parse(once)) == once
