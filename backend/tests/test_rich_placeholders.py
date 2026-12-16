"""Placeholder keys inside rich markup: tags and entities are not part of
the column name (review finding: {{<b>name</b>}} / {{Salt &amp; Fat}}
printed blank)."""

import json
from datetime import date
from pathlib import Path

import pytest

from app.services.batch_render import substitute_string
from app.services.placeholders import substitute_date_string
from app.services.rich_text import placeholder_key

VECTORS = json.loads(
    (Path(__file__).resolve().parents[2] / "docs/fixtures/rich-text-vectors.json").read_text()
)


@pytest.mark.parametrize("case", VECTORS["placeholder_key"], ids=lambda c: c["raw"])
def test_placeholder_key_vectors(case: dict) -> None:
    assert placeholder_key(case["raw"], rich=case["rich"]) == case["key"]


def test_formatted_placeholder_keeps_value_and_formatting() -> None:
    out = substitute_string("A {{<b>name</b>}}!", {"name": "X<1"}, escape=True)
    assert out == "A <b>X&lt;1</b>!"


def test_partially_formatted_placeholder_stays_balanced() -> None:
    assert substitute_string("{{<b>na</b>me}}", {"name": "X"}, escape=True) == "<b>X</b>"


def test_column_with_ampersand_in_rich_block() -> None:
    out = substitute_string("{{Salt &amp; Fat}}", {"Salt & Fat": "1 & 2"}, escape=True)
    assert out == "1 &amp; 2"


def test_plain_block_keys_unchanged() -> None:
    assert substitute_string("{{Salt & Fat}}", {"Salt & Fat": "v"}) == "v"
    assert substitute_string("{{<b>x</b>}}", {"<b>x</b>": "v"}) == "v"


def test_date_format_with_ampersand_in_rich_block() -> None:
    out = substitute_date_string("{{date:DD&amp;MM}}", today=date(2026, 12, 16), escape=True)
    assert out == "16&amp;12"


def test_formatted_date_placeholder_keeps_formatting() -> None:
    out = substitute_date_string("{{<i>date:DD</i>}}", today=date(2026, 12, 16), escape=True)
    assert out == "<i>16</i>"
