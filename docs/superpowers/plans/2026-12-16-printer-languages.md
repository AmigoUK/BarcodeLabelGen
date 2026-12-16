# F42 Printer Languages + TPCL Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans. Steps use `- [ ]`.

**Goal:** per-printer language (zpl/tspl/tpcl/system) through settings → queue → connector → print dialog, plus a canvas → TPCL generator (text as `{SG}` raster, barcodes/lines native).

**Architecture:** server stores language per (user, printer name); the print dialog picks the language, asks the matching `/api/<lang>/generate` endpoint for the payload and queues it with `language`; the connector validates and applies copies per language.

**Tech Stack:** Flask/SQLAlchemy/Alembic/Pillow (backend), React/TS/React Query (frontend), Go (connector).

**Spec:** docs/superpowers/specs/2026-12-16-printer-languages-design.md

## Global Constraints
- Languages exactly: `zpl`, `tspl`, `tpcl`, `system`. Missing language = `zpl` everywhere (old clients/connectors).
- Release v0.29.0, connector 0.8.0. Version in the 5 usual places + `connector/version.go`.
- Commit trailer `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus
- Old connector (0.7.0) receiving a TPCL job → must fail with a readable error, not print garbage.
- Printer renamed / unknown name in settings → falls back to suggestion, no crash.
- TPCL payload size: label full of text stays under the job size limit or warns.
- Barcode data containing `|` or `}` must not break the TPCL frame.
- `system` printer selected in the dialog → no raw job can be queued (server also refuses).

---

### Task 1: Language settings (backend)
**Files:** `backend/alembic/versions/0015_printer_languages.py`, `backend/app/models/printer_setting.py`, `backend/app/models/__init__.py`, `backend/app/models/print_job.py` (+`language`), `backend/app/services/printer_settings.py`, `backend/app/routes/printer_settings.py`, blueprint registration, `backend/tests/test_printer_settings.py`.
- Table `printer_settings(id, owner_id FK users CASCADE, printer_name String(100), language String(10), updated_at)`, unique (owner_id, printer_name). Column `print_jobs.language String(10) NOT NULL server_default 'zpl'`.
- `GET /api/printer-settings` → `{"settings":[{"printer_name","language"}]}` (own only); `PUT /api/printer-settings` body `{printer_name, language}` → upsert, 200 `{"setting":{...}}`; bad language → 400 validation.
- Tests: upsert + list, owner isolation, invalid language 400, unauthenticated 401.

### Task 2: TPCL generator + endpoint
**Files:** `backend/app/services/tpcl/{__init__,generator,validate}.py`, `backend/app/routes/tpcl.py`, `backend/tests/test_tpcl_generator.py`, `backend/tests/test_tpcl_endpoint.py`.
- `generate_tpcl(canvas, *, dpmm, warnings, emphasis=None) -> str`: `{D<pitch>,<width>,<length>|}` (0.1 mm, 4 digits, pitch = height + 3 mm gap), `{C|}`, objects, `{XS;I,0001,0002C3000|}`; lines CRLF.
- Text / table cell text / filled rect / QR → `{SG;xxxx,yyyyy,wwww,hhhhh,0,<nibble>|}` (x/y 0.1 mm, w/h dots, w padded to 8, nibble = chr(0x30+n), bit 1 = black).
- Code128/GTIN/EAN-14 → type `9`, GS1-128 → `N`, EAN-13 → `5`: `{XBnn;xxxx,yyyy,T,3,02,r,hhhh,+0000000000,1,00,0|}` + `{RBnn;data|}`; `|{}` stripped from data with a warning.
- Lines / stroked rects / table grid → `{LC;x1,y1,x2,y2,type,width|}`.
- Images skipped with warning; raster budget 450 000 chars per label, oversized block skipped with warning.
- `validate_tpcl(text)` raises `InvalidPayloadError` unless it starts with `{` and contains `{XS`.
- Route `POST /api/tpcl/generate` mirrors `/api/tspl/generate` (text/plain, `X-TPCL-Warnings`), emphasis from `all_forms`.
- Tests: header values for 60×40 mm, SG decodes back to the raster, barcode commands, `|` stripped, budget warning, rich allergen ink, validate accept/reject, endpoint 200 + warnings header.

### Task 3: Queue carries language
**Files:** `backend/app/schemas/device.py`, `backend/app/routes/print_jobs.py`, `backend/app/services/print_jobs.py`, `backend/app/services/print_diagnostics.py`, `backend/app/services/tspl/validate.py`, tests `test_print_jobs_language.py`.
- `PrintJobCreateRequest.language: Literal["zpl","tspl","tpcl","system"] = "zpl"`; `system` → 400 `printer_is_system`; validation per language (`validate_zpl` / `validate_tspl` = contains `PRINT` / `validate_tpcl`), error code `invalid_payload` (+ `invalid_zpl` kept for zpl).
- `PrintJobPublic.language`, `AgentJobPayload.language`.
- Diagnostics: job language line; `{SG…|}` data elided.

### Task 4: Connector 0.8.0
**Files:** `connector/client.go` (Job.Language), `connector/payload.go` (`copiesPayloadLang`), `connector/zplcheck.go` (`validatePayload(lang, data)`), `connector/main.go`, `connector/localapi.go`, `connector/printer.go`, `connector/version.go`, tests.
- Validate: zpl as today; tspl contains `PRINT`; tpcl starts with `{` and contains `{XS`; unknown/system → error `unsupported printer language`.
- Copies: zpl `^PQ`; tspl last `PRINT 1` → `PRINT n`; tpcl single `{XS;I,0001` → `{XS;I,%04d`; else repeat.
- `/print` accepts `language`; `/status` adds `"languages":["zpl","tspl","tpcl"]`.

### Task 5: Frontend
**Files:** `frontend/src/lib/printerLanguage.ts` (+test), `frontend/src/api/printerSettings.ts` (hooks), `frontend/src/editor/PrintModal.tsx`, `frontend/src/pages/DevicesPage.tsx`, `frontend/src/lib/localAgent.ts`, types, i18n pl/en.
- `suggestLanguage({name, driver, kind}) -> Lang`: zdesigner|zebra → zpl; toshiba|tec|b-ex|b-fv → tpcl; tsc → tspl; kind network/file → zpl; else system.
- `resolveLanguage(settings, printer) ` = saved ?? suggestion.
- Dialog: language select (saved on change), generation per language, `system` → message + Download PDF, old connector (no `languages` in /status) + non-zpl → message "update connector".
- Devices: language select per printer row.

### Task 6: Docs, release
- HELP pl/en section, CHANGELOG 0.29.0, versions, rebuild, E2E (settings + TPCL job queued), final review, merge, tag, release.
