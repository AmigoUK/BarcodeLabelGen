"""Rich / boldAllergens text: ZPL prints it as a ^GFA raster (project 3);
TSPL still prints plain text with a warning until project 4."""

from __future__ import annotations

from typing import Any

from app.services.rich_text import compile_terms
from app.services.templates_io import _object_summary
from app.services.tspl import generate_tspl
from app.services.zpl import generate_zpl
from app.services.zpl.graphic import decode_gfa

RICH = {
    "id": "r1",
    "type": "text",
    "x": 2,
    "y": 2,
    "fontSize": 3,
    "fontFamily": "Arial",
    "text": "<h>Bread</h>\nFlour <b>milk</b> &amp; salt",
    "rich": True,
}
PLAIN = {**RICH, "id": "p1", "text": "Flour milk & salt", "rich": False}


def _canvas(*objs: dict[str, Any]) -> dict[str, Any]:
    return {"stage": {"width_mm": 50, "height_mm": 30}, "objects": list(objs)}


def _gfa(out: str) -> str:
    start = out.index("^GFA,")
    return out[start : out.index("^FS", start)]


def _ink(cmd: str) -> int:
    return sum(1 for v in decode_gfa(cmd).convert("L").tobytes() if v < 128)


def test_zpl_rich_block_is_a_graphic_without_warning() -> None:
    warnings: list[dict[str, Any]] = []
    out = generate_zpl(_canvas(RICH), warnings=warnings)
    import re

    fo = re.search(r"\^FO(\d+),(\d+)\^GFA,", out)
    assert fo is not None and int(fo[1]) < 16 and int(fo[2]) < 16  # origin minus margin
    assert "^FD" not in out and "<b>" not in out and "Bread" not in out
    assert warnings == []


def test_zpl_allergen_block_bolds_terms() -> None:
    allergen = {**PLAIN, "id": "a1", "boldAllergens": True}
    pattern = compile_terms(["milk"])
    with_terms = generate_zpl(_canvas(allergen), emphasis=pattern)
    without = generate_zpl(_canvas(allergen), emphasis=None)
    assert "^GFA," in with_terms
    assert _ink(_gfa(with_terms)) > _ink(_gfa(without))


def test_zpl_empty_rich_block_emits_nothing() -> None:
    out = generate_zpl(_canvas({**RICH, "text": "<b></b>"}))
    assert "^GF" not in out and "^FO" not in out


def test_zpl_plain_block_unchanged() -> None:
    out = generate_zpl(_canvas(PLAIN))
    assert "^FDFlour milk & salt^FS" in out and "^GF" not in out


def test_tspl_strips_markup_and_warns() -> None:
    warnings: list[dict[str, Any]] = []
    out = generate_tspl(_canvas(RICH), warnings=warnings)
    assert "Flour milk & salt" in out
    assert "<b>" not in out and "&amp;" not in out
    assert any(w["object_id"] == "r1" and "formatting" in w["message"] for w in warnings)


def test_tspl_plain_and_allergen_only_objects_print_unchanged_without_warning() -> None:
    allergen_only = {**PLAIN, "id": "a1", "boldAllergens": True}
    for gen in (generate_tspl,):
        warnings: list[dict[str, Any]] = []
        plain_out = gen(_canvas(PLAIN), warnings=warnings)
        allergen_out = gen(_canvas(allergen_only), warnings=warnings)
        assert plain_out == allergen_out
        assert warnings == []


def test_import_summary_shows_plain_text() -> None:
    assert _object_summary(RICH).label == "Text: Bread\nFlour milk & salt"


def test_batch_rows_rasterise_dataset_values_with_allergens() -> None:
    from app.services.zpl.batch import render_batch_zpl

    obj = {**PLAIN, "id": "s1", "text": "{{sklad}}", "boldAllergens": True}
    rows = [{"sklad": "milk & <eggs>"}, {"sklad": "flour & <water>"}]
    out = render_batch_zpl(_canvas(obj), rows, emphasis_forms=["milk"]).decode()
    blocks = out.split("^XZ")[:2]
    assert all("^GFA," in b for b in blocks)
    plain = render_batch_zpl(_canvas(obj), rows[:1]).decode()
    assert _ink(_gfa(blocks[0])) > _ink(_gfa(plain))
    assert "{{sklad}}" not in out and "<eggs>" not in out


def test_zpl_oversized_rich_block_is_skipped_with_warning() -> None:
    warnings: list[dict[str, Any]] = []
    out = generate_zpl(_canvas({**RICH, "fontSize": 100_000}), warnings=warnings)
    assert "^GF" not in out
    assert any(w["object_id"] == "r1" and "too large" in w["message"] for w in warnings)


def test_imported_hex_escaped_text_is_decoded_before_raster() -> None:
    from app.services.zpl.generator import decode_field_hex

    assert decode_field_hex("Sk_C5_82adniki", "_", ci=28, rich=False) == "Składniki"
    assert decode_field_hex("a_3Cb", "_", ci=28, rich=True) == "a&lt;b"
    assert decode_field_hex("x#41y", "#", ci=28, rich=False) == "xAy"
    assert decode_field_hex("_ZZ_4", "_", ci=28, rich=False) == "_ZZ_4"
    imported = {
        **PLAIN,
        "id": "h1",
        "text": "Sk_C5_82adniki",
        "boldAllergens": True,
        "zpl": {"hexEscape": "_"},
    }
    decoded = {**PLAIN, "id": "h2", "text": "Składniki", "boldAllergens": True}
    out_a = generate_zpl(_canvas(imported))
    out_b = generate_zpl(_canvas(decoded))
    assert _gfa(out_a) == _gfa(out_b)


def test_label_raster_budget_skips_blocks_with_warning(monkeypatch: Any) -> None:
    from app.services.zpl import generator

    monkeypatch.setattr(generator, "RASTER_BUDGET_BYTES", 600)
    a = {**RICH, "id": "b1"}
    b = {**RICH, "id": "b2", "y": 15}
    warnings: list[dict[str, Any]] = []
    out = generate_zpl(_canvas(a, b), warnings=warnings)
    assert out.count("^GFA,") == 1
    assert any(w["object_id"] == "b2" and "size limit" in w["message"] for w in warnings)


def test_batch_reuses_raster_for_identical_blocks(monkeypatch: Any) -> None:
    from app.services.zpl import generator
    from app.services.zpl.batch import render_batch_zpl

    calls = {"n": 0}
    real = generator.rasterize_text

    def counting(*args: Any, **kw: Any) -> Any:
        calls["n"] += 1
        return real(*args, **kw)

    monkeypatch.setattr(generator, "rasterize_text", counting)
    static = {**RICH, "id": "st"}
    varying = {**PLAIN, "id": "va", "y": 15, "text": "{{sklad}}", "boldAllergens": True}
    rows = [{"sklad": "milk"}, {"sklad": "milk"}, {"sklad": "eggs"}] * 2
    out = render_batch_zpl(_canvas(static, varying), rows).decode()
    assert out.count("^GFA,") == 12
    assert calls["n"] == 3  # static once + "milk" once + "eggs" once


def test_reimport_keeps_graphic_as_raw_and_warns() -> None:
    from app.services.zpl import parse_zpl

    out = generate_zpl(_canvas(RICH))
    parsed = parse_zpl(out)
    raw = parsed["canvas_data"]["stage"]["zpl"]["pre_raw"]
    assert any("^GFA," in r for r in raw)
    assert any("^GF" in w["message"] for w in parsed["warnings"])
