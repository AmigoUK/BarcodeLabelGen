"""Native ZPL text: line breaks and wrapping (Zebra ignores CR/LF in ^FD)."""

from __future__ import annotations

import re
from typing import Any

from app.services.zpl import generate_zpl


def _zpl(**kw: Any) -> str:
    obj = {"id": "t", "type": "text", "x": 1, "y": 0.4, "fontSize": 2.75, "fontFamily": "Arial"}
    obj.update(kw)
    return generate_zpl({"stage": {"width_mm": 100, "height_mm": 75}, "objects": [obj]})


def _fb(out: str) -> tuple[int, int]:
    m = re.search(r"\^FB(\d+),(\d+),", out)
    assert m is not None, out
    return int(m[1]), int(m[2])


def test_line_breaks_become_fb_breaks() -> None:
    out = _zpl(text="Netto weight: 700g\n\nIngredients: WHEAT Flour\nSalt")
    assert "^FDNetto weight: 700g\\&\\&Ingredients: WHEAT Flour\\&Salt^FS" in out
    assert "\n\n" not in out.split("^FD", 1)[1]


def test_multiline_without_width_spans_to_label_edge() -> None:
    width, lines = _fb(_zpl(text="a\nb\nc"))
    assert width == (100 - 1) * 8
    assert lines >= 3


def test_long_text_in_box_is_not_cut_to_one_line() -> None:
    text = "Ingredients: " + ", ".join(["WHEAT Flour"] * 30)
    width, lines = _fb(_zpl(text=text, width=60))
    assert width == 480
    assert lines >= 10  # ~360 chars at 22-dot font in 480 dots wraps to many lines


def test_box_height_bounds_line_count() -> None:
    _, lines = _fb(_zpl(text="x " * 400, width=60, height=20))
    assert lines == 160 // 22  # floor(box height / line height)


def test_single_line_without_width_has_no_field_block() -> None:
    out = _zpl(text="Hello")
    assert "^FB" not in out and "^FDHello^FS" in out


def test_carriage_returns_are_normalised() -> None:
    out = _zpl(text="a\r\nb")
    assert "^FDa\\&b^FS" in out
