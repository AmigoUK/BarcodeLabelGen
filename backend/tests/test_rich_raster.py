"""Raster rendering of rich / boldAllergens text blocks (Zebra ^GFA path)."""

from __future__ import annotations

from typing import Any

from PIL import Image

from app.services.rich_raster import rasterize_text
from app.services.rich_text import compile_terms

DPMM = 8


def _obj(**kw: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "id": "t1",
        "type": "text",
        "x": 5,
        "y": 4,
        "fontSize": 4,
        "fontFamily": "Arial",
        "rich": True,
        "text": "MILK FLOUR",
    }
    base.update(kw)
    return base


def _ink(img: Image.Image) -> int:
    return sum(1 for v in img.convert("L").tobytes() if v < 128)


def test_position_is_object_origin_in_dots() -> None:
    block = rasterize_text(_obj(), DPMM, None)
    assert block is not None
    assert (block.x_dots, block.y_dots) == (40, 32)
    assert block.image.size[1] >= round(4 * DPMM)


def test_bold_run_has_more_ink() -> None:
    plain = rasterize_text(_obj(text="MILK FLOUR"), DPMM, None)
    bold = rasterize_text(_obj(text="<b>MILK</b> FLOUR"), DPMM, None)
    assert plain is not None and bold is not None
    assert _ink(bold.image) > _ink(plain.image)


def test_allergen_emphasis_on_plain_block() -> None:
    pattern = compile_terms(["milk"])
    off = rasterize_text(_obj(rich=False, text="milk flour"), DPMM, pattern)
    on = rasterize_text(_obj(rich=False, boldAllergens=True, text="milk flour"), DPMM, pattern)
    assert off is not None and on is not None
    assert _ink(on.image) > _ink(off.image)


def test_wraps_to_box_width() -> None:
    one = rasterize_text(_obj(text="word"), DPMM, None)
    block = rasterize_text(_obj(width=20, text="word " * 12), DPMM, None)
    assert one is not None and block is not None
    assert block.image.size[0] == 20 * DPMM
    assert block.image.size[1] > 2 * one.image.size[1]


def test_rotation_90_swaps_size_and_moves_left() -> None:
    flat = rasterize_text(_obj(), DPMM, None)
    rot = rasterize_text(_obj(rotation=90), DPMM, None)
    assert flat is not None and rot is not None
    w, h = flat.image.size
    rw, rh = rot.image.size
    assert abs(rw - h) <= 1 and abs(rh - w) <= 1
    assert abs(rot.x_dots - (40 - h)) <= 1
    assert rot.y_dots == 32


def test_rotation_180_box_ends_at_origin() -> None:
    flat = rasterize_text(_obj(), DPMM, None)
    rot = rasterize_text(_obj(rotation=180), DPMM, None)
    assert flat is not None and rot is not None
    w, h = flat.image.size
    assert abs(rot.x_dots - (40 - w)) <= 1 and abs(rot.y_dots - (32 - h)) <= 1


def test_empty_text_gives_none() -> None:
    assert rasterize_text(_obj(text=""), DPMM, None) is None
    assert rasterize_text(_obj(text="<b></b>"), DPMM, None) is None
    assert rasterize_text(_obj(text="   "), DPMM, None) is None


def test_plain_block_markup_stays_literal() -> None:
    literal = rasterize_text(_obj(rich=False, boldAllergens=True, text="a <b>x</b>"), DPMM, None)
    parsed = rasterize_text(_obj(rich=True, text="a <b>x</b>"), DPMM, None)
    assert literal is not None and parsed is not None
    assert literal.image.size[0] > parsed.image.size[0]


def test_heading_line_is_taller() -> None:
    body = rasterize_text(_obj(text="Bread"), DPMM, None)
    head = rasterize_text(_obj(text="<h>Bread</h>"), DPMM, None)
    assert body is not None and head is not None
    assert head.image.size[1] > body.image.size[1]


def test_oversized_block_is_refused_before_allocation() -> None:
    import pytest

    from app.services.rich_raster import RasterTooLargeError

    with pytest.raises(RasterTooLargeError):
        rasterize_text(_obj(fontSize=100_000), DPMM, None)
    with pytest.raises(RasterTooLargeError):
        rasterize_text(_obj(width=100_000, text="x"), DPMM, None)
    with pytest.raises(RasterTooLargeError):
        rasterize_text(
            _obj(width=50, height=50, autoFit=True, minFontSize=1, maxFontSize=90_000), DPMM, None
        )
