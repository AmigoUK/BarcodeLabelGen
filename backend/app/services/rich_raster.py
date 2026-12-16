"""Raster rendering of rich / boldAllergens text blocks for thermal printers.

Native printer text fields carry one font per field, so a block with inline
styles (or automatic allergen emphasis) is drawn here to a greyscale bitmap at
the printer's density and sent as a graphic (`^GFA` for ZPL). The layout is the
PDF's: same parser (`rich_lines`), same `layout_rich` engine, same Liberation
fonts, same baseline / underline ratios — so the print matches the preview.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

from PIL import Image, ImageDraw, ImageFont

from app.services.pdf_renderer import (
    _ASCENT_RATIO,
    _UNDERLINE_OFFSET,
    _UNDERLINE_THICKNESS,
    builtin_font_name,
    liberation_font_path,
    rich_lines,
)
from app.services.rich_layout import layout_rich

_PT_MM = 25.4 / 72  # one PDF point in mm (auto-fit step parity with the PDF)

FontT = ImageFont.FreeTypeFont | ImageFont.ImageFont

# Allocation guards: canvas_data comes from the client, so a block's size must
# be bounded before Pillow allocates (a 600-dpi A4 page is ~35 MP; real
# label blocks are well under 1 MP).
_MAX_FONT_PX = 4000.0
_MAX_SIDE_PX = 12_000.0
_MAX_PIXELS = 4_000_000
_MAX_FONT_MM = 150.0
_MAX_TEXT_CHARS = 20_000
# Glyph ink can rise above the 0.718 ascent line (Ż, Ó, É reach ~0.9) and
# italics overhang their advance box: pad the bitmap by this × font size.
_PAD_RATIO = 0.3
# Widths are measured once at this size and scaled (keeps auto-fit cheap).
_REF_PX = 64.0


class RasterTooLargeError(ValueError):
    """The block would need an unreasonably large bitmap."""


@dataclass
class RasterBlock:
    image: Image.Image  # mode "L", black ink on white
    x_dots: int  # top-left of the (rotated) bitmap on the label
    y_dots: int


@lru_cache(maxsize=256)
def _font(builtin: str, size_px: float) -> FontT:
    path = liberation_font_path(builtin)
    if path is None:
        return ImageFont.load_default(size_px)
    return ImageFont.truetype(path, size_px)


def _positive(value: object) -> float | None:
    return float(value) if isinstance(value, int | float) and value > 0 else None


def rasterize_text(
    obj: dict[str, Any], dpmm: int, emphasis: re.Pattern[str] | None
) -> RasterBlock | None:
    """Render a text object to a bitmap at `dpmm`; None when nothing is drawn.
    Raises `RasterTooLargeError` before allocating an oversized bitmap."""
    if len(str(obj.get("text") or "")) > _MAX_TEXT_CHARS:
        raise RasterTooLargeError("text block too large to print")
    lines = rich_lines(obj, emphasis)
    if not any(r.text.strip() for ln in lines for r in ln.runs):
        return None

    family = obj.get("fontFamily")

    def name_for(bold: bool, italic: bool) -> str:
        return builtin_font_name(
            {
                "fontFamily": family,
                "fontWeight": "bold" if bold else "normal",
                "fontStyle": "italic" if italic else "normal",
            }
        )

    def font_for(bold: bool, italic: bool, size: float) -> FontT:
        return _font(name_for(bold, italic), round(size, 3))

    # Per-call cache (bounded by this block's text): auto-fit re-measures the
    # same words at every step, scaling one reference measurement.
    ref_lengths: dict[tuple[str, str], float] = {}

    def measure(text: str, bold: bool, italic: bool, size: float) -> float:
        key = (name_for(bold, italic), text)
        ref = ref_lengths.get(key)
        if ref is None:
            ref = float(_font(key[0], _REF_PX).getlength(text))
            ref_lengths[key] = ref
        return ref * size / _REF_PX

    size_px = float(obj.get("fontSize") or 4) * dpmm
    width_mm = _positive(obj.get("width"))
    width_px = width_mm * dpmm if width_mm is not None else None
    height_mm = _positive(obj.get("height")) if width_px is not None else None
    height_px = height_mm * dpmm if height_mm is not None else None

    auto_fit: tuple[float, float, float] | None = None
    if height_px is not None and obj.get("autoFit"):
        lo = float(obj.get("minFontSize") or obj.get("fontSize") or 4) * dpmm
        hi = float(obj.get("maxFontSize") or obj.get("fontSize") or 4) * dpmm
        auto_fit = (min(lo, hi), max(lo, hi), 0.5 * _PT_MM * dpmm)

    biggest_font = max(size_px, auto_fit[1] if auto_fit else 0.0)
    if (
        biggest_font > min(_MAX_FONT_PX, _MAX_FONT_MM * dpmm)
        or max(width_px or 0.0, height_px or 0.0) > _MAX_SIDE_PX
    ):
        raise RasterTooLargeError("text block too large to print")

    layout = layout_rich(
        lines,
        font_size=size_px,
        width=width_px,
        height=height_px,
        align=str(obj.get("align") or "left"),
        measure=measure,
        auto_fit=auto_fit,
    )
    widest = max((ln.width for ln in layout.lines), default=0.0)
    box_w = math.ceil(max(width_px or 0.0, widest))
    box_h = math.ceil(sum(ln.height for ln in layout.lines))
    if box_w <= 0 or box_h <= 0:
        return None
    pad = math.ceil(max(ln.size for ln in layout.lines) * _PAD_RATIO) + 1
    w, h = box_w + 2 * pad, box_h + 2 * pad
    if w > _MAX_SIDE_PX or h > _MAX_SIDE_PX or w * h > _MAX_PIXELS:
        raise RasterTooLargeError("text block too large to print")

    img = Image.new("L", (w, h), 255)
    draw = ImageDraw.Draw(img)
    for line in layout.lines:
        baseline = pad + line.top + line.size * _ASCENT_RATIO
        for seg in line.segments:
            draw.text(
                (pad + seg.x, baseline),
                seg.text,
                fill=0,
                font=font_for(seg.bold, seg.italic, line.size),
                anchor="ls",
            )
            if seg.underline:
                thick = max(1.0, line.size * _UNDERLINE_THICKNESS)
                y_u = baseline + line.size * _UNDERLINE_OFFSET
                draw.rectangle((seg.x, y_u - thick / 2, seg.x + seg.width, y_u + thick / 2), fill=0)

    x0 = float(obj.get("x") or 0) * dpmm
    y0 = float(obj.get("y") or 0) * dpmm
    rotation = float(obj.get("rotation") or 0) % 360
    if not rotation:
        x0 -= pad
        y0 -= pad
    else:
        # Konva rotates clockwise (y down) around the object's (x, y); the
        # padded bitmap spans (-pad, -pad) .. (w - pad, h - pad) around it.
        rad = math.radians(rotation)
        cos, sin = math.cos(rad), math.sin(rad)
        corners = [(-pad, -pad), (w - pad, -pad), (-pad, h - pad), (w - pad, h - pad)]
        xs = [cx * cos - cy * sin for cx, cy in corners]
        ys = [cx * sin + cy * cos for cx, cy in corners]
        img = img.rotate(-rotation, expand=True, fillcolor=255, resample=Image.Resampling.BICUBIC)
        x0 += min(xs)
        y0 += min(ys)
    x_dots, y_dots = round(x0), round(y0)
    # Off the label's top/left edge: crop like the canvas does, never shift.
    if x_dots < 0 or y_dots < 0:
        left, top = max(0, -x_dots), max(0, -y_dots)
        if left >= img.width or top >= img.height:
            return None
        img = img.crop((left, top, img.width, img.height))
        x_dots, y_dots = max(0, x_dots), max(0, y_dots)
    return RasterBlock(image=img, x_dots=x_dots, y_dots=y_dots)
