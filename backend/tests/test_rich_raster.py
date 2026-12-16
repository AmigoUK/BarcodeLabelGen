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
    # A small margin around the advance box keeps accents / overhangs.
    assert 40 - 0.4 * 32 <= block.x_dots < 40 and 32 - 0.4 * 32 <= block.y_dots < 32
    assert block.image.size[1] >= round(4 * DPMM)


def _ink_rows(img: Image.Image) -> list[int]:
    g = img.convert("L")
    w, h = g.size
    data = g.tobytes()
    return [y for y in range(h) if any(data[y * w + x] < 128 for x in range(w))]


def _ink_cols(img: Image.Image) -> list[int]:
    return _ink_rows(img.transpose(Image.Transpose.TRANSPOSE))


def test_polish_capitals_and_overhangs_are_not_clipped() -> None:
    for text in ("<h>ŻYTNI ŚMIETANA</h>", "ŻÓŁĆ ŚMIETANA", "<i>Wf</i>", "jajo"):
        block = rasterize_text(_obj(text=text), DPMM, None)
        assert block is not None
        w, h = block.image.size
        rows, cols = _ink_rows(block.image), _ink_cols(block.image)
        assert rows[0] > 0 and rows[-1] < h - 1, text
        assert cols[0] > 0 and cols[-1] < w - 1, text


def test_block_at_label_edge_is_cropped_not_shifted() -> None:
    block = rasterize_text(_obj(x=0, y=0, text="Bread"), DPMM, None)
    inner = rasterize_text(_obj(x=5, y=4, text="Bread"), DPMM, None)
    assert block is not None and inner is not None
    assert (block.x_dots, block.y_dots) == (0, 0)
    # Same glyph rows relative to the object origin (y=0 vs y=32 dots).
    assert _ink_rows(block.image)[0] + 0 == _ink_rows(inner.image)[0] + inner.y_dots - 32


def test_autofit_pathological_range_is_fast() -> None:
    import time

    obj = _obj(
        width=20,
        height=5,
        autoFit=True,
        minFontSize=0.01,
        maxFontSize=150,
        text=" ".join(["ingredient"] * 100),
    )
    t0 = time.perf_counter()
    rasterize_text(obj, DPMM, None)
    assert time.perf_counter() - t0 < 3.0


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
    assert 20 * DPMM <= block.image.size[0] <= 20 * DPMM + 4 * DPMM
    assert block.image.size[1] > 2 * one.image.size[1]


def test_rotation_90_swaps_size_and_moves_left() -> None:
    flat = rasterize_text(_obj(x=40, y=40), DPMM, None)
    rot = rasterize_text(_obj(x=40, y=40, rotation=90), DPMM, None)
    assert flat is not None and rot is not None
    w, h = flat.image.size
    a, b = flat.x_dots - 320, flat.y_dots - 320  # margin offsets (negative)
    rw, rh = rot.image.size
    assert abs(rw - h) <= 1 and abs(rh - w) <= 1
    # 90° clockwise: (u, v) -> (-v, u)
    assert abs(rot.x_dots - (320 - (b + h))) <= 1
    assert abs(rot.y_dots - (320 + a)) <= 1


def test_rotation_180_box_ends_at_origin() -> None:
    flat = rasterize_text(_obj(x=40, y=40), DPMM, None)
    rot = rasterize_text(_obj(x=40, y=40, rotation=180), DPMM, None)
    assert flat is not None and rot is not None
    w, h = flat.image.size
    a, b = flat.x_dots - 320, flat.y_dots - 320
    assert abs(rot.x_dots - (320 - (a + w))) <= 1 and abs(rot.y_dots - (320 - (b + h))) <= 1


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
    with pytest.raises(RasterTooLargeError):
        rasterize_text(_obj(text="x" * 20_001), DPMM, None)
