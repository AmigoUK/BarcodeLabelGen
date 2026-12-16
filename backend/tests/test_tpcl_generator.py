"""Canvas → TPCL (Toshiba TEC, B-EX4D2): text as {SG} raster, barcodes and
lines native (F42, approach B)."""

from __future__ import annotations

from typing import Any

import pytest

from app.services.rich_text import compile_terms
from app.services.tpcl import InvalidTpclError, decode_sg, generate_tpcl, validate_tpcl


def _canvas(*objects: dict[str, Any], w: float = 60, h: float = 40, **stage: Any) -> dict[str, Any]:
    return {"stage": {"width_mm": w, "height_mm": h, **stage}, "objects": list(objects)}


def _lines(tpcl: str) -> list[str]:
    return [ln for ln in tpcl.split("\r\n") if ln]


def _text(**kw: Any) -> dict[str, Any]:
    base = {
        "id": "t1",
        "type": "text",
        "x": 5,
        "y": 4,
        "text": "Milk chocolate",
        "fontSize": 4,
        "fontFamily": "Inter, sans-serif",
    }
    return {**base, **kw}


def _ink(img: Any) -> int:
    return sum(1 for p in img.tobytes() if p == 0)


def test_frame_for_60x40_label() -> None:
    lines = _lines(generate_tpcl(_canvas(), dpmm=8))
    assert lines[0] == "{D0430,0600,0400|}"
    assert lines[1] == "{C|}"
    assert lines[-1] == "{XS;I,0001,0002C3000|}"


def test_copies_from_stage_pq() -> None:
    out = generate_tpcl(_canvas(zpl={"pq": 3}), dpmm=8)
    assert _lines(out)[-1] == "{XS;I,0003,0002C3000|}"


def test_text_becomes_graphic_at_its_position() -> None:
    out = generate_tpcl(_canvas(_text()), dpmm=8)
    sg = [ln for ln in _lines(out) if ln.startswith("{SG;")]
    assert len(sg) == 1
    x01mm, y01mm, img = decode_sg(sg[0])
    # The raster carries a small padding around the glyphs, so it starts a
    # little above/left of the object's 5 mm / 4 mm origin.
    assert 30 <= x01mm <= 50
    assert 20 <= y01mm <= 40
    assert img.size[0] % 8 == 0
    assert _ink(img) > 50


def test_allergen_emphasis_adds_ink() -> None:
    terms = compile_terms(["milk"])
    plain = generate_tpcl(_canvas(_text()), dpmm=8, emphasis=terms)
    bold = generate_tpcl(_canvas(_text(boldAllergens=True)), dpmm=8, emphasis=terms)
    ink_plain = _ink(decode_sg(next(ln for ln in _lines(plain) if ln.startswith("{SG;")))[2])
    ink_bold = _ink(decode_sg(next(ln for ln in _lines(bold) if ln.startswith("{SG;")))[2])
    assert ink_bold > ink_plain


def test_empty_text_emits_nothing() -> None:
    out = generate_tpcl(_canvas(_text(text="   ")), dpmm=8)
    assert "{SG;" not in out


@pytest.mark.parametrize(
    ("bc_type", "code"),
    [("code128", "9"), ("gtin", "9"), ("ean14", "9"), ("gs1_128", "N"), ("ean13", "5")],
)
def test_linear_barcodes_are_native(bc_type: str, code: str) -> None:
    bc = {
        "id": "b",
        "type": "barcode",
        "barcodeType": bc_type,
        "x": 10,
        "y": 20,
        "width": 40,
        "height": 15,
        "data": "5901234123457",
    }
    lines = _lines(generate_tpcl(_canvas(bc), dpmm=8))
    assert f"{{XB01;0100,0200,{code},3,02,0,0150,+0000000000,1,00,0|}}" in lines
    expected = "590123412345" if bc_type == "ean13" else "5901234123457"
    assert f"{{RB01;{expected}|}}" in lines


def test_barcode_module_scales_with_dpi() -> None:
    bc = {
        "id": "b",
        "type": "barcode",
        "barcodeType": "code128",
        "x": 0,
        "y": 0,
        "height": 10,
        "data": "A1",
    }
    assert ",9,3,03,0," in generate_tpcl(_canvas(bc), dpmm=12)


def test_qr_is_a_graphic_with_whole_dot_modules() -> None:
    bc = {
        "id": "q",
        "type": "barcode",
        "barcodeType": "qr",
        "x": 10,
        "y": 5,
        "width": 20,
        "height": 20,
        "data": "https://example.com",
    }
    out = generate_tpcl(_canvas(bc), dpmm=8)
    sg = [ln for ln in _lines(out) if ln.startswith("{SG;")]
    assert len(sg) == 1
    x, y, img = decode_sg(sg[0])
    assert (x, y) == (100, 50)
    assert _ink(img) > 100
    assert "{XB" not in out


def test_lines_and_boxes_are_native() -> None:
    line = {"id": "l", "type": "line", "x": 0, "y": 10, "points": [0, 0, 50, 0], "strokeWidth": 0.5}
    box = {
        "id": "r",
        "type": "rect",
        "x": 2,
        "y": 3,
        "width": 20,
        "height": 10,
        "stroke": "#000",
        "strokeWidth": 0.25,
    }
    lines = _lines(generate_tpcl(_canvas(line, box), dpmm=8))
    assert "{LC;0000,0100,0500,0100,0,4|}" in lines
    assert "{LC;0020,0030,0220,0130,1,2|}" in lines


def test_filled_rect_is_a_graphic() -> None:
    box = {"id": "r", "type": "rect", "x": 0, "y": 0, "width": 4, "height": 2, "fill": "#000"}
    out = generate_tpcl(_canvas(box), dpmm=8)
    x, y, img = decode_sg(next(ln for ln in _lines(out) if ln.startswith("{SG;")))
    assert (x, y) == (0, 0)
    assert _ink(img) == 32 * 16


def test_image_is_skipped_with_warning() -> None:
    warnings: list[dict[str, Any]] = []
    out = generate_tpcl(
        _canvas({"id": "i", "type": "image", "x": 0, "y": 0}), dpmm=8, warnings=warnings
    )
    assert "{SG;" not in out
    assert warnings and "image" in warnings[0]["message"]


def test_raster_budget_skips_further_blocks() -> None:
    big = [
        _text(id=f"t{i}", text="Wheat flour, water. " * 30, width=55, height=35, fontSize=6)
        for i in range(40)
    ]
    warnings: list[dict[str, Any]] = []
    out = generate_tpcl(_canvas(*big), dpmm=8, warnings=warnings)
    assert len(out) < 1_000_000
    assert any("size limit" in w["message"] for w in warnings)


def test_validate_accepts_generated_and_rejects_others() -> None:
    validate_tpcl(generate_tpcl(_canvas(_text()), dpmm=8))
    for bad in ("", "^XA^FDx^FS^XZ", "<html></html>", "{D0430,0600,0400|}\r\n{C|}"):
        with pytest.raises(InvalidTpclError):
            validate_tpcl(bad)


def test_oversized_qr_is_skipped_not_allocated() -> None:
    bc = {
        "id": "q",
        "type": "barcode",
        "barcodeType": "qr",
        "x": 0,
        "y": 0,
        "width": 1e7,
        "height": 1e7,
        "data": "x",
    }
    warnings: list[dict[str, Any]] = []
    out = generate_tpcl(_canvas(bc), dpmm=8, warnings=warnings)
    assert "{SG;" not in out
    assert any("too large" in w["message"] for w in warnings)


# --- final review fixes ---------------------------------------------------


def test_stroked_rect_with_fill_is_an_outline_like_zpl() -> None:
    box = {
        "id": "r",
        "type": "rect",
        "x": 2,
        "y": 3,
        "width": 30,
        "height": 20,
        "fill": "#94a3b8",
        "stroke": "#000",
        "strokeWidth": 0.25,
    }
    out = generate_tpcl(_canvas(box), dpmm=8)
    assert "{SG;" not in out
    assert "{LC;0020,0030,0320,0230,1,2|}" in _lines(out)


def test_graphics_come_before_lines_and_barcodes() -> None:
    line = {"id": "l", "type": "line", "x": 0, "y": 6, "points": [0, 0, 50, 0]}
    bc = {
        "id": "b",
        "type": "barcode",
        "barcodeType": "code128",
        "x": 0,
        "y": 20,
        "height": 10,
        "data": "A1",
    }
    lines = _lines(generate_tpcl(_canvas(line, bc, _text()), dpmm=8))
    kinds = [ln[:3] for ln in lines]
    assert kinds.index("{SG") < kinds.index("{LC") < kinds.index("{XB")


def test_barcode_with_frame_characters_is_skipped_not_altered() -> None:
    bc = {
        "id": "b",
        "type": "barcode",
        "barcodeType": "code128",
        "x": 0,
        "y": 0,
        "height": 10,
        "data": "AB|C",
    }
    warnings: list[dict[str, Any]] = []
    out = generate_tpcl(_canvas(bc), dpmm=8, warnings=warnings)
    assert "{RB" not in out
    assert any("not printed" in w["message"] for w in warnings)


def test_ean13_with_check_digit_sends_twelve_digits() -> None:
    bc = {
        "id": "b",
        "type": "barcode",
        "barcodeType": "ean13",
        "x": 0,
        "y": 0,
        "height": 10,
        "data": "590-1234-12345-7",
    }
    assert "{RB01;590123412345|}" in _lines(generate_tpcl(_canvas(bc), dpmm=8))


def test_text_heavy_300dpi_label_is_not_cut() -> None:
    blocks = [
        _text(
            id=f"t{i}",
            y=1 + i * 9.5,
            text="Wheat flour, water, rye, salt. " * 6,
            width=96,
            height=9,
            fontSize=2.5,
        )
        for i in range(15)
    ]
    warnings: list[dict[str, Any]] = []
    out = generate_tpcl(_canvas(*blocks, w=100, h=150), dpmm=12, warnings=warnings)
    assert not warnings
    assert out.count("{SG;") == 15
    assert len(out.encode()) < 1024 * 1024 - 4096


def test_qr_data_may_contain_frame_characters() -> None:
    bc = {
        "id": "q",
        "type": "barcode",
        "barcodeType": "qr",
        "x": 0,
        "y": 0,
        "width": 20,
        "height": 20,
        "data": '{"sku":"A|1"}',
    }
    warnings: list[dict[str, Any]] = []
    out = generate_tpcl(_canvas(bc), dpmm=8, warnings=warnings)
    assert "{SG;" in out
    assert not warnings
