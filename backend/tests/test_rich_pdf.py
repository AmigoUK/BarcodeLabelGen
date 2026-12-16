"""Rich text in PDFs: shared layout vectors, allergen emphasis, safe substitution."""

from __future__ import annotations

import io
import json
from pathlib import Path
from typing import Any

import pdfplumber
import pytest

from app.services.batch_render import render_batch_pdf, substitute_object
from app.services.pdf_renderer import render_template_pdf
from app.services.placeholders import substitute_dates_in_canvas
from app.services.rich_layout import layout_rich
from app.services.rich_text import parse

VECTORS: dict[str, Any] = json.loads(
    (Path(__file__).resolve().parents[2] / "docs/fixtures/rich-text-vectors.json").read_text(
        encoding="utf-8"
    )
)


def _fake_measure(text: str, bold: bool, _italic: bool, size: float) -> float:
    return len(text) * size * (0.6 if bold else 0.5)


def _approx(a: Any, b: Any) -> None:
    if isinstance(b, float | int) and not isinstance(b, bool):
        assert a == pytest.approx(b, abs=1e-6)
    elif isinstance(b, dict):
        assert set(a) == set(b)
        for k in b:
            _approx(a[k], b[k])
    elif isinstance(b, list):
        assert len(a) == len(b)
        for x, y in zip(a, b, strict=True):
            _approx(x, y)
    else:
        assert a == b


@pytest.mark.parametrize("case", VECTORS["layout"], ids=lambda c: c["name"])
def test_layout_vectors(case: dict[str, Any]) -> None:
    auto = case["auto_fit"]
    layout = layout_rich(
        parse(case["markup"]),
        font_size=case["font_size"],
        width=case["width"],
        height=case["height"],
        align=case["align"],
        measure=_fake_measure,
        auto_fit=tuple(auto) if auto else None,
    )
    _approx(layout.to_dict(), case["expected"])


def _text_obj(**kw: Any) -> dict[str, Any]:
    base = {
        "id": "t1",
        "type": "text",
        "x": 2,
        "y": 2,
        "fontSize": 4,
        "fontFamily": "Arial",
        "fill": "#000000",
        "width": 90,
        "height": 40,
    }
    return {**base, **kw}


def _words(pdf: bytes) -> list[tuple[str, str, float]]:
    """(word, fontname, size) using pdfplumber's per-char fonts."""
    with pdfplumber.open(io.BytesIO(pdf)) as doc:
        page = doc.pages[0]
        words = page.extract_words(extra_attrs=["fontname", "size"])
    return [(w["text"], w["fontname"], w["size"]) for w in words]


def _render(obj: dict[str, Any], forms: list[str] | None = None) -> bytes:
    return render_template_pdf({"objects": [obj]}, width_mm=100, height_mm=50, emphasis_forms=forms)


def test_bold_allergens_on_plain_object() -> None:
    pdf = _render(
        _text_obj(text="Wheat flour, milk, nutmeg", boldAllergens=True), ["wheat", "milk"]
    )
    fonts = {w: f for w, f, _ in _words(pdf)}
    assert "Bold" in fonts["Wheat"]
    assert "Bold" in fonts["milk"]  # pdfplumber splits words at font changes
    assert "Bold" not in fonts["nutmeg"]
    assert "Bold" not in fonts["flour,"]


def test_bold_allergens_off_leaves_text_regular() -> None:
    pdf = _render(_text_obj(text="Wheat flour"), ["wheat"])
    assert all("Bold" not in f for _, f, _ in _words(pdf))


def test_plain_object_with_angle_brackets_is_literal() -> None:
    pdf = _render(_text_obj(text="Milk <2% & <b>x</b>", boldAllergens=True), [])
    text = " ".join(w for w, _, _ in _words(pdf))
    assert "<2%" in text and "<b>x</b>" in text


def test_rich_heading_is_bigger_and_bold() -> None:
    pdf = _render(_text_obj(text="<h>Bread</h>\nflour", rich=True))
    words = {w: (f, s) for w, f, s in _words(pdf)}
    assert "Bold" in words["Bread"][0]
    assert words["Bread"][1] == pytest.approx(words["flour"][1] * 1.4, rel=0.02)


def test_rich_manual_italic_and_underline() -> None:
    pdf = _render(_text_obj(text="a <i>slanted</i> <u>under</u>", rich=True))
    fonts = {w: f for w, f, _ in _words(pdf)}
    assert "Italic" in fonts["slanted"] or "Oblique" in fonts["slanted"]
    with pdfplumber.open(io.BytesIO(pdf)) as doc:
        assert len(doc.pages[0].lines) >= 1


def test_substitute_escapes_values_for_rich_and_allergen_objects() -> None:
    row = {"sklad": "Milk <2% & <b>x</b>"}
    rich = substitute_object(_text_obj(text="<b>{{sklad}}</b>", rich=True), row)
    assert rich["text"] == "<b>Milk &lt;2% &amp; &lt;b&gt;x&lt;/b&gt;</b>"
    plain = substitute_object(_text_obj(text="{{sklad}}"), row)
    assert plain["text"] == "Milk <2% & <b>x</b>"
    allergen_plain = substitute_object(_text_obj(text="{{sklad}}", boldAllergens=True), row)
    assert allergen_plain["text"] == "Milk <2% & <b>x</b>"  # escaped at render time


def test_batch_renders_dataset_value_literally_with_emphasis() -> None:
    canvas = {"objects": [_text_obj(text="Skład: {{sklad}}", rich=True, boldAllergens=True)]}
    pdf = render_batch_pdf(
        canvas,
        [{"sklad": "MILK <2%, eggs"}],
        width_mm=100,
        height_mm=50,
        emphasis_forms=["milk", "eggs"],
    )
    words = {w: f for w, f, _ in _words(pdf)}
    assert "Bold" in words["MILK"]
    assert "<2%," in words
    assert "Bold" in words["eggs"]


def test_date_substitution_keeps_rich_markup_valid() -> None:
    canvas = {"objects": [_text_obj(text="<b>Best before</b> {{date}}", rich=True)]}
    out = substitute_dates_in_canvas(canvas)
    assert out["objects"][0]["text"].startswith("<b>Best before</b> ")
    assert "{{" not in out["objects"][0]["text"]


def test_empty_rich_text_renders() -> None:
    assert _render(_text_obj(text="", rich=True)).startswith(b"%PDF")
    assert _render(_text_obj(text="<b></b>\n<h></h>", rich=True)).startswith(b"%PDF")


def test_generate_endpoint_uses_db_terms(app: Any, client: Any, csrf: Any) -> None:
    from app.db.session import get_session
    from app.services.emphasis_terms import restore_defaults
    from tests.test_templates_endpoints import _seed_format_and_login

    fmt_id = _seed_format_and_login(app, client, csrf)
    with app.app_context():
        restore_defaults(get_session())
    canvas = {
        "objects": [
            _text_obj(
                text="Ingredients: wheat, butter, nutmeg. Allergens in BOLD", boldAllergens=True
            )
        ]
    }
    tpl = client.post(
        "/api/templates",
        json={"name": "Allergens", "format_id": fmt_id, "canvas_data": canvas},
        headers=csrf.headers(),
    ).get_json()
    resp = client.post("/api/generate", json={"template_id": tpl["id"]}, headers=csrf.headers())
    assert resp.status_code == 200
    fonts = {w: f for w, f, _ in _words(resp.data)}
    assert "Bold" in fonts["wheat"]
    assert "Bold" in fonts["butter"]
    assert "Bold" in fonts["BOLD"]
    assert "Bold" not in fonts["nutmeg."]
