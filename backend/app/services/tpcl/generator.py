"""Canvas → TPCL for Toshiba TEC printers (B-EX4D2), approach B (F42).

Every text block is drawn by the PDF layout engine (`rasterize_text`) and
sent as a `{SG}` graphic, so it prints exactly like the PDF preview. Linear
barcodes, lines and boxes are native TPCL; QR codes and filled boxes are
graphics drawn on whole dots.

Units: positions in 0.1 mm, graphic sizes in dots. Commands follow the TEC
TPCL "External Equipment Interface Specification" (B-EX4 series); anything
not checked on a physical printer is noted in the F42 spec.
"""

from __future__ import annotations

import math
import re
from typing import Any

import qrcode
from PIL import Image, ImageDraw
from qrcode.constants import ERROR_CORRECT_M

from app.services.rich_raster import RasterTooLargeError, rasterize_text
from app.services.zpl.graphic import _ink_bytes
from app.services.zpl.units import DEFAULT_DPMM, mm_to_dots

GAP_MM = 3.0
# Per-label cap on graphic data (characters). Nibble mode doubles the
# bitmap size; this keeps a label under the 1 MB print-job / local-print limit.
RASTER_BUDGET_CHARS = 900_000
# TPCL barcode format numbers are 00–31.
_MAX_BARCODES = 31
_LINEAR: dict[str, str] = {
    "code128": "9",  # Code 128, automatic code-set selection
    "gtin": "9",
    "ean14": "9",
    "gs1_128": "N",  # UCC/EAN-128
    "ean13": "5",  # JAN13 / EAN-13
}
_FRAME_CHARS = re.compile(r"[|{}]")
_TABLE_PAD_MM = 0.8
# Same ceiling as the text raster guard: no single bitmap above 4 MP.
_MAX_GRAPHIC_PIXELS = 4_000_000


def _d01(mm: float) -> int:
    """Millimetres → 0.1 mm units."""
    return max(0, round(float(mm) * 10))


def _dots_to_01(dots: int, dpmm: int) -> int:
    return max(0, round(dots * 10 / dpmm))


def _num(value: Any, default: float = 0.0) -> float:  # noqa: ANN401
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


class _Ctx:
    def __init__(self, dpmm: int, warnings: list[dict[str, Any]] | None, emphasis: Any) -> None:  # noqa: ANN401
        self.dpmm = dpmm
        self.warnings = warnings
        self.emphasis = emphasis
        self.raster_chars = 0
        self.barcodes = 0

    def warn(self, obj: dict[str, Any], message: str) -> None:
        if self.warnings is not None:
            self.warnings.append({"object_id": str(obj.get("id") or ""), "message": message})


def generate_tpcl(
    canvas_data: dict[str, Any],
    *,
    dpmm: int | None = None,
    warnings: list[dict[str, Any]] | None = None,
    emphasis: re.Pattern[str] | None = None,
) -> str:
    stage = canvas_data.get("stage") or {}
    stage_zpl = stage.get("zpl") or {}
    if dpmm is None:
        dpmm = int(stage_zpl.get("dpmm") or DEFAULT_DPMM)
    ctx = _Ctx(dpmm, warnings, emphasis)

    width_mm = _num(stage.get("width_mm"))
    height_mm = _num(stage.get("height_mm"))
    out: list[str] = []
    if width_mm > 0 and height_mm > 0:
        out.append(
            f"{{D{_d01(height_mm + GAP_MM):04d},{_d01(width_mm):04d},{_d01(height_mm):04d}|}}"
        )
    elif warnings is not None:
        warnings.append(
            {"object_id": "", "message": "label size missing; printer uses its own setting"}
        )
    out.append("{C|}")

    body: list[str] = []
    for obj in canvas_data.get("objects") or []:
        if obj.get("printable") is False:
            continue
        body.extend(_emit_object(obj, ctx))
    # Graphics first: a {SG} bitmap is a white rectangle with black ink, so it
    # must never be drawn over lines, boxes or barcodes.
    out.extend(sorted(body, key=lambda cmd: 0 if cmd.startswith("{SG;") else 1))

    try:
        copies = int(stage_zpl.get("pq") or 1)
    except (TypeError, ValueError):
        copies = 1
    copies = min(max(copies, 1), 9999)
    out.append(f"{{XS;I,{copies:04d},0002C3000|}}")
    return "\r\n".join(out) + "\r\n"


def _emit_object(obj: dict[str, Any], ctx: _Ctx) -> list[str]:
    kind = obj.get("type")
    if kind == "text":
        return _emit_text(obj, ctx)
    if kind == "barcode":
        return _emit_barcode(obj, ctx)
    if kind == "rect":
        return _emit_rect(obj, ctx)
    if kind == "line":
        return _emit_line(obj, ctx)
    if kind == "table":
        return _emit_table(obj, ctx)
    if kind == "image":
        ctx.warn(obj, "image objects aren't printed in TPCL yet; skipped")
    return []


# --- graphics -------------------------------------------------------------


def _sg(img: Image.Image, x01: int, y01: int, ctx: _Ctx, obj: dict[str, Any]) -> list[str]:
    width, height = img.size
    padded = (width + 7) // 8 * 8
    data = _ink_bytes(img).hex().translate(_NIBBLE)
    if ctx.raster_chars + len(data) > RASTER_BUDGET_CHARS:
        ctx.warn(obj, "text exceeds the printer size limit for one label; skipped")
        return []
    ctx.raster_chars += len(data)
    return [f"{{SG;{x01:04d},{y01:05d},{padded:04d},{height:05d},0,{data}|}}"]


# Nibble mode: each 4 dots travel as one character 0x30–0x3F.
_NIBBLE = str.maketrans("0123456789abcdef", "0123456789:;<=>?")
_UNNIBBLE = str.maketrans("0123456789:;<=>?", "0123456789abcdef")


def decode_sg(cmd: str) -> tuple[int, int, Image.Image]:
    """Inverse of the `{SG}` encoder: (x 0.1 mm, y 0.1 mm, image "L", 0 = ink)."""
    if not cmd.startswith("{SG;") or not cmd.endswith("|}"):
        raise ValueError("not an {SG} command")
    x_s, y_s, w_s, h_s, mode, data = cmd[4:-2].split(",", 5)
    if mode != "0":
        raise ValueError("only nibble mode is supported")
    width, height = int(w_s), int(h_s)
    raw = bytes.fromhex(data.translate(_UNNIBBLE))
    if len(raw) != width // 8 * height:
        raise ValueError("graphic size mismatch")
    img = Image.frombytes("1", (width, height), raw)
    # frombytes "1": bit 1 = white; our bit 1 = ink → invert.
    inverted = img.convert("L").point(lambda p: 0 if p else 255)
    return int(x_s), int(y_s), inverted


def _emit_text(obj: dict[str, Any], ctx: _Ctx) -> list[str]:
    try:
        block = rasterize_text(obj, ctx.dpmm, ctx.emphasis)
    except RasterTooLargeError:
        ctx.warn(obj, "text block too large to print as an image; skipped")
        return []
    if block is None:
        return []
    return _sg(
        block.image,
        _dots_to_01(block.x_dots, ctx.dpmm),
        _dots_to_01(block.y_dots, ctx.dpmm),
        ctx,
        obj,
    )


def _emit_rect(obj: dict[str, Any], ctx: _Ctx) -> list[str]:
    x, y = _num(obj.get("x")), _num(obj.get("y"))
    w, h = _num(obj.get("width")), _num(obj.get("height"))
    if w <= 0 or h <= 0:
        return []
    out: list[str] = []
    fill = obj.get("fill")
    # Same rule as ZPL: a stroked rect is an outline; only a fill with no
    # stroke prints as a solid block.
    if fill and not obj.get("stroke") and fill not in ("transparent", "#ffffff", "#fff", "white"):
        wd, hd = mm_to_dots(w, ctx.dpmm), mm_to_dots(h, ctx.dpmm)
        if wd * hd > _MAX_GRAPHIC_PIXELS:
            ctx.warn(obj, "filled box too large to print; skipped")
        else:
            out += _sg(Image.new("L", (wd, hd), 0), _d01(x), _d01(y), ctx, obj)
    if obj.get("stroke"):
        t = _line_width(obj, ctx)
        out.append(f"{{LC;{_d01(x):04d},{_d01(y):04d},{_d01(x + w):04d},{_d01(y + h):04d},1,{t}|}}")
    return out


def _line_width(obj: dict[str, Any], ctx: _Ctx) -> int:
    return min(99, max(1, mm_to_dots(_num(obj.get("strokeWidth"), 0.2) or 0.2, ctx.dpmm)))


def _emit_line(obj: dict[str, Any], ctx: _Ctx) -> list[str]:
    x, y = _num(obj.get("x")), _num(obj.get("y"))
    pts = obj.get("points") or [0, 0, 0, 0]
    if len(pts) < 4:
        return []
    x1, y1, x2, y2 = (x + _num(pts[0]), y + _num(pts[1]), x + _num(pts[2]), y + _num(pts[3]))
    t = _line_width(obj, ctx)
    return [f"{{LC;{_d01(x1):04d},{_d01(y1):04d},{_d01(x2):04d},{_d01(y2):04d},0,{t}|}}"]


def _emit_table(obj: dict[str, Any], ctx: _Ctx) -> list[str]:
    from app.services.pdf_renderer import table_col_edges

    rows, cols = int(_num(obj.get("rows"))), int(_num(obj.get("cols")))
    w_mm, h_mm = _num(obj.get("width")), _num(obj.get("height"))
    if rows <= 0 or cols <= 0 or w_mm <= 0 or h_mm <= 0:
        return []
    if _num(obj.get("rotation")):
        ctx.warn(obj, "table rotation isn't supported in TPCL; printed unrotated")
    x0, y0 = _num(obj.get("x")), _num(obj.get("y"))
    t = _line_width(obj, ctx)
    row_h = h_mm / rows
    edges = table_col_edges(obj)
    out = [
        f"{{LC;{_d01(x0):04d},{_d01(y0):04d},{_d01(x0 + w_mm):04d},{_d01(y0 + h_mm):04d},1,{t}|}}"
    ]
    for c in range(1, cols):
        cx = _d01(x0 + edges[c])
        out.append(f"{{LC;{cx:04d},{_d01(y0):04d},{cx:04d},{_d01(y0 + h_mm):04d},0,{t}|}}")
    for r in range(1, rows):
        cy = _d01(y0 + r * row_h)
        out.append(f"{{LC;{_d01(x0):04d},{cy:04d},{_d01(x0 + w_mm):04d},{cy:04d},0,{t}|}}")
    cells = obj.get("cells") or []
    for r in range(rows):
        row_cells = cells[r] if r < len(cells) else []
        for c in range(cols):
            text = str(row_cells[c]) if c < len(row_cells) and row_cells[c] else ""
            if not text:
                continue
            cell = {
                "id": f"{obj.get('id')}-r{r}c{c}",
                "type": "text",
                "x": x0 + edges[c] + _TABLE_PAD_MM,
                "y": y0 + r * row_h + _TABLE_PAD_MM,
                "text": text,
                "fontSize": obj.get("fontSize") or 3,
                "fontFamily": obj.get("fontFamily"),
                "width": max(0.1, edges[c + 1] - edges[c] - 2 * _TABLE_PAD_MM),
            }
            out += _emit_text(cell, ctx)
    return out


# --- barcodes -------------------------------------------------------------


def _emit_barcode(obj: dict[str, Any], ctx: _Ctx) -> list[str]:
    bc = obj.get("barcodeType")
    data = str(obj.get("data") or "")
    if bc == "qr":
        # Drawn as a graphic: any characters are fine.
        return _emit_qr(obj, data, ctx) if data else []
    if _FRAME_CHARS.search(data):
        ctx.warn(obj, "barcode not printed: its data contains | { or } (not allowed in TPCL)")
        return []
    if bc == "ean13":
        # Printer adds the check digit (check type 3): send exactly 12 digits.
        data = "".join(c for c in data if c.isdigit())[:12]
    if not data:
        return []
    code = _LINEAR.get(bc) if isinstance(bc, str) else None
    if code is None:
        code = "9"
        ctx.warn(obj, f"barcode type {bc!r} not mapped; used Code 128")
    if ctx.barcodes >= _MAX_BARCODES:
        ctx.warn(obj, "more than 31 barcodes on one label; skipped")
        return []
    ctx.barcodes += 1
    n = ctx.barcodes
    module = max(1, round(0.25 * ctx.dpmm))
    rot = round(_num(obj.get("rotation")) / 90) % 4
    height = min(9999, _d01(_num(obj.get("height"), 15) or 15))
    x, y = _d01(_num(obj.get("x"))), _d01(_num(obj.get("y")))
    return [
        f"{{XB{n:02d};{x:04d},{y:04d},{code},3,{module:02d},{rot},{height:04d},"
        f"+0000000000,1,00,0|}}",
        f"{{RB{n:02d};{data}|}}",
    ]


def _emit_qr(obj: dict[str, Any], data: str, ctx: _Ctx) -> list[str]:
    qr = qrcode.QRCode(error_correction=ERROR_CORRECT_M, border=0)
    try:
        qr.add_data(data)
        qr.make(fit=True)
    except (ValueError, qrcode.exceptions.DataOverflowError):
        ctx.warn(obj, "QR data too long; skipped")
        return []
    matrix = qr.get_matrix()
    n = len(matrix)
    size_mm = min(_num(obj.get("width"), 0) or 1e9, _num(obj.get("height"), 0) or 1e9)
    if size_mm >= 1e9:
        size_mm = 20
    module = max(1, math.floor(mm_to_dots(size_mm, ctx.dpmm) / n))
    if (n * module) ** 2 > _MAX_GRAPHIC_PIXELS:
        ctx.warn(obj, "QR code too large to print; skipped")
        return []
    img = Image.new("L", (n * module, n * module), 255)
    draw = ImageDraw.Draw(img)
    for r, row in enumerate(matrix):
        for c, dark in enumerate(row):
            if dark:
                draw.rectangle(
                    (c * module, r * module, (c + 1) * module - 1, (r + 1) * module - 1), fill=0
                )
    return _sg(img, _d01(_num(obj.get("x"))), _d01(_num(obj.get("y"))), ctx, obj)
