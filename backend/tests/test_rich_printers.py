"""Rich text is printed as plain text (with a warning) on ZPL/TSPL until the
raster path lands (projects 3/4)."""

from __future__ import annotations

from typing import Any

from app.services.templates_io import _object_summary
from app.services.tspl import generate_tspl
from app.services.zpl import generate_zpl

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


def test_zpl_strips_markup_and_warns() -> None:
    warnings: list[dict[str, Any]] = []
    out = generate_zpl(_canvas(RICH), warnings=warnings)
    assert "Bread" in out and "Flour milk & salt" in out
    assert "<b>" not in out and "&amp;" not in out and "<h>" not in out
    assert any(w["object_id"] == "r1" and "formatting" in w["message"] for w in warnings)


def test_tspl_strips_markup_and_warns() -> None:
    warnings: list[dict[str, Any]] = []
    out = generate_tspl(_canvas(RICH), warnings=warnings)
    assert "Flour milk & salt" in out
    assert "<b>" not in out and "&amp;" not in out
    assert any(w["object_id"] == "r1" and "formatting" in w["message"] for w in warnings)


def test_plain_and_allergen_only_objects_print_unchanged_without_warning() -> None:
    allergen_only = {**PLAIN, "id": "a1", "boldAllergens": True}
    for gen in (generate_zpl, generate_tspl):
        warnings: list[dict[str, Any]] = []
        plain_out = gen(_canvas(PLAIN), warnings=warnings)
        allergen_out = gen(_canvas(allergen_only), warnings=warnings)
        assert plain_out == allergen_out
        assert warnings == []


def test_import_summary_shows_plain_text() -> None:
    assert _object_summary(RICH).label == "Text: Bread\nFlour milk & salt"
