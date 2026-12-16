# F42 — Printer language per printer + native TPCL (Toshiba B-EX4D2)

Date: 2026-12-16 · Target release: **v0.29.0** (connector **0.8.0**)

## Intent

The connector today sends raw ZPL to any printer it is told to use. A regular
A4 printer would print the ZPL source as text; the Toshiba B-EX4D2 (TPCL)
would ignore it. Each printer needs a known **language**, and the whole print
path (settings → queue → connector → print dialog) must produce and accept
that language. The Toshiba must print natively in **TPCL** (user decision,
F39 spec: no Z-MODE emulation).

## Goals

- Language per printer: `zpl` | `tspl` | `tpcl` | `system` ("regular printer").
- Server renders the job in the printer's language; the queue stores it.
- Connector validates per language and handles copies per language.
- New canvas → TPCL generator (approach B below).
- TSPL from the queue too (TSC / B-FV), with formatted text as `BITMAP`.
- Raw printing to `system` printers is refused with "use Download PDF".

## Non-goals

- Printing PDF through the connector to regular printers (later, if wanted).
- Native TPCL fonts for plain text (approach A, rejected for v1).
- Changing how Zebra prints (stays hybrid: native text, `^GFA` for formatted).

## Approaches (TPCL rendering)

- **A. Hybrid like Zebra** — plain text in printer fonts (`{PV}`), formatted
  text as image, barcodes native. Least data; fonts differ from the preview
  and need several physical test rounds. Rejected.
- **B. All text as image, barcodes / lines / boxes native — CHOSEN by user.**
  Every text block is rendered by the same engine as the PDF (`rich_raster`)
  and sent as a TPCL graphic (`{SG}`); barcodes `{XB}`/`{RB}`, lines and
  boxes `{LC}`. Text looks exactly like the PDF; barcodes stay sharp. ~10–60 KB
  per label, irrelevant on LAN/USB. Fewest TPCL commands to get right.
- **C. Whole label as one image** — simplest, but barcodes rasterised at
  203 dpi may scan worse. Rejected.

## Design

### Language setting
- Stored server-side, **per user, keyed by printer name**
  (`printer_settings(owner_id, printer_name, language)`), because the
  connector overwrites the device's printer list on every heartbeat and the
  local fast path has no device id. Same name on two computers = same model in
  practice.
- **Default suggested from the driver / name** when no setting exists:
  ZDesigner / Zebra → `zpl`; TOSHIBA / TEC / B-EX → `tpcl`; TSC → `tspl`;
  file:// and network (port 9100) printers → `zpl` (today's behaviour);
  anything else local → `system`.
- Editable in **Devices** (per printer row) and in the **print dialog**
  (next to the printer select; change is saved).
- `GET/PUT /api/printer-settings` (list; upsert one `{printer_name, language}`).

### Server
- `POST /api/print-jobs` gains `language` (default `zpl`, old clients keep
  working) and the field `zpl` is renamed internally to `payload`
  (column rename in migration `0015`, API accepts both `payload` and `zpl`).
- Print dialog asks the server for the payload in the chosen language:
  existing `POST /api/zpl/generate` for ZPL, new `POST /api/tpcl/generate`
  and `POST /api/tspl/generate` (same body: `canvas_data`, `dpi`), each
  returning `{payload, warnings}`. Validation gate per language mirrors F29.
- `language = system` → 400 `printer_is_system` ("use Download PDF").
- Diagnostics report shows the job language and, for TPCL/TSPL, the payload
  with graphic data elided.

### TPCL generator (`app/services/tpcl/generator.py`)
- Label: `{D<pitch>,<width>,<length>|}` from canvas size (0.1 mm units),
  `{C|}` clear, objects, `{XS;I,<copies>,…|}` issue.
- Text (plain and formatted): `rasterize_text` → 1-bit image → `{SG}`
  (hex/nibble mode), positioned in 0.1 mm. Emphasis (allergens) applies.
- Barcodes: Code128 / GS1-128 / EAN-13 / QR / DataMatrix natively via
  `{XB}`+`{RB}`; unsupported types are rasterised with a warning.
- Lines / rectangles: `{LC}`; ellipses and images: raster `{SG}`.
- Same size guards as the Zebra raster (per-label budget, max pixels).
- Exact command syntax is taken from the Toshiba TEC B-EX4 TPCL
  specification; anything not verifiable without the printer is listed for
  the user's test print.

### TSPL
- Existing generator joins the queue; formatted text → `BITMAP` (raster) and
  the "printed without formatting" warning disappears for TSPL.

### Connector 0.8.0
- Job payload carries `language`; missing = `zpl` (old server).
- Validation per language: ZPL `^XA…^XZ`; TSPL contains `PRINT`; TPCL starts
  with `{` and contains `{XS`. All reject HTML/PDF/PS/PCL. `system` refused.
- Copies: ZPL `^PQ` (as today); TSPL `PRINT n`; TPCL issue count in `{XS`;
  otherwise payload repeated.
- Local fast path `/print` accepts `language`; `/status` reports
  `languages: ["zpl","tspl","tpcl"]` so the dialog can tell an old connector
  ("update the connector to print TSPL/TPCL").

### Print dialog
- Language select under the printer (default from settings / suggestion);
  `system` shows the block message + a "Download PDF" button.

## Testing

- Unit: language suggestion table; settings API (owner isolation); TPCL
  generator (label header, `{SG}` decodes back to the PDF-like raster,
  barcodes native, guards, copies); TSPL bitmap; job creation per language;
  `system` refused; old clients (`zpl` field, no `language`) still work.
- Go: validation per language, copies per language, unknown language refused.
- E2E (headless): settings saved from Devices and the dialog; TPCL job queued.
- **Not verifiable here:** real B-EX4D2 output — the user prints a test label
  (text, Code128, EAN-13, QR, box) and sends diagnostics; fixes iterate.

## Left to the builder
- Exact TPCL command parameters (from the TEC spec), hex vs nibble graphic
  mode, sensor/cut defaults in `{XS}` (default: transmissive sensor, no cut).
