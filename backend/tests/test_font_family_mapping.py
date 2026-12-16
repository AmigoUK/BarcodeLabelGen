"""Editor font family → PDF / raster base-14 face.

Regression: every sans family in the editor is stored as e.g.
"Inter, sans-serif" and the substring "serif" mapped it to Times.
"""

from __future__ import annotations

import pytest

from app.services.pdf_renderer import builtin_font_name


@pytest.mark.parametrize(
    ("family", "expected"),
    [
        ("Inter, sans-serif", "Helvetica"),
        ("Arial, sans-serif", "Helvetica"),
        ("Helvetica, sans-serif", "Helvetica"),
        ("sans-serif", "Helvetica"),
        ("Arial", "Helvetica"),
        ("", "Helvetica"),
        ("Times New Roman, serif", "Times-Roman"),
        ("Georgia, serif", "Times-Roman"),
        ("serif", "Times-Roman"),
        ("Courier New, monospace", "Courier"),
        ("monospace", "Courier"),
    ],
)
def test_family_maps_to_expected_face(family: str, expected: str) -> None:
    assert builtin_font_name({"fontFamily": family}) == expected


def test_sans_bold_italic_stays_helvetica() -> None:
    obj = {"fontFamily": "Inter, sans-serif", "fontWeight": "bold", "fontStyle": "italic"}
    assert builtin_font_name(obj) == "Helvetica-BoldOblique"
