# Zebra: formatted text blocks as raster graphics (v0.27.0) — short design

**Status:** approved 2026-12-16. Project 3 of the agreed 1→4 order (hybrid printing).

## Intent
Rich text blocks (inline B/I/U/H) and blocks with "Bold allergens" must print on
Zebra printers (connector LAN/USB, `.zpl` export, dataset series) looking like the
PDF preview. Native ZPL fields have one font per field, so these blocks are
rendered server-side to a 1-bit bitmap at printer density and sent as `^GFA`.

## Approaches (picked: C, hybrid)
- A. Raster every text block — faithful, but changes every existing label.
- B. Native fields per styled run — small payload, but line wrap can't be predicted
  from printer font metrics and drifts from the preview.
- **C. Hybrid** — only rich/boldAllergens blocks become raster; every other object
  stays native and unchanged.

## Design
- One generator path: `generate_zpl` (covers print modal → connector, export,
  batch series). New `emphasis` parameter (compiled allergen pattern); routes
  pass `compile_terms(all_forms(session))`.
- Rasteriser `app/services/rich_raster.py`: same parse + `layout_rich` engine as
  the PDF, measured with Pillow + Liberation TTFs at `fontSize_mm × dpmm` px;
  baseline at `top + size × 0.718`, underline as in the PDF; auto-fit, align,
  wrap honoured. Image width = max(box width, widest line), height = total
  line height (PDF also draws overflow). Rotation clockwise around the
  object's (x, y) as in Konva; `^FO` at the rotated bounding box's top-left.
- Encoding `app/services/zpl/graphic.py`: `^GFA` with `:Z64:` (zlib + base64 +
  CRC-16/XMODEM). Threshold grey < 128 → black. Colour ignored.
- Rich/boldAllergens text no longer produce the "printed as plain text" ZPL
  warning; TSPL keeps it until project 4.

## My calls (non-goals / trade-offs)
- Z64 compression (all Link-OS Zebras incl. ZD421).
- Re-importing an exported `.zpl` keeps the block as raw ZPL passthrough (prints, not on the canvas) with an import warning.
- No physical print test here — first real check on the user's ZD421.
