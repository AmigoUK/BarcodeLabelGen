# Zebra rich-text raster Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans.

**Goal:** print rich/boldAllergens text blocks on Zebra as `^GFA` bitmaps.
**Spec:** docs/superpowers/specs/2026-12-16-zebra-rich-raster-design.md

## Global Constraints
- Python 3.12, Pillow 12, ruff + mypy clean; existing objects' ZPL unchanged.
- Release v0.27.0 (5 version places + CHANGELOG + tag + GH release).

## Review Focus
- Rotated blocks (90/180/270 and arbitrary) land where the canvas shows them.
- Empty rich text / only placeholders that fill empty → no `^GF`, no crash.
- Dataset values with `<`, `&` in boldAllergens-only plain blocks stay literal.
- Batch series: allergens inside `{{sklad}}` are bold in every row.
- Very large blocks stay below the 512 KB print-job limit (Z64).

### Task 1: `^GFA` Z64 encoder — `zpl/graphic.py`
- `encode_gfa(img: PIL.Image.Image) -> str` (img mode "1", black = ink),
  `decode_gfa(cmd: str) -> PIL.Image.Image` (test helper, verifies CRC).
- Tests `tests/test_zpl_graphic.py`: round-trip pixel-exact; header totals
  `bytes_per_row × height`; CRC mismatch raises.

### Task 2: rasteriser — `rich_raster.py`
- `rasterize_text(obj, dpmm, emphasis) -> RasterBlock | None` with
  `RasterBlock(image, x_dots, y_dots)`.
- Tests `tests/test_rich_raster.py`: bold run has more ink than regular;
  width wraps to box; rotation 90 swaps dims and offsets; empty → None;
  `boldAllergens` on plain text with `<b>` literal keeps it literal;
  emphasis bolds "milk".

### Task 3: generator + routes
- `generate_zpl(..., emphasis=None)`, `render_batch_zpl(..., emphasis_forms=None)`;
  rich/boldAllergens text → `^FO..^GFA..^FS`, no warning. Routes compile terms.
- Tests in `tests/test_zpl_generator_rich.py` + route test via `/api/zpl/generate`.

### Task 4: release v0.27.0 (docs HELP, CHANGELOG, versions), E2E print modal.
