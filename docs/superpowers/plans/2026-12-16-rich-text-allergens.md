# Rich Text + Allergen Emphasis Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Inline B/I/U/heading in text blocks (WYSIWYG in the right panel) and automatic emphasis of a company-wide allergen word list at render time; plus the app version in the footer.

**Architecture:** Markup (`<b><i><u>`, line `<h>`) lives in the existing `text` field, flagged `rich: true`. A pure rich-text core (parse / serialize / escape / strip / emphasis / layout) is implemented in Python and TypeScript and pinned to one shared JSON vector file. The PDF renderer and the Konva canvas both draw from the layout output; ZPL/TSPL strip markup with a warning. Terms live in a new `emphasis_terms` table edited on an admin page.

**Tech Stack:** Flask, SQLAlchemy 2, Alembic, ReportLab, pytest (SQLite in tests); React 18, TypeScript, Konva/react-konva, React Query, Vitest (+ jsdom for one DOM test file), Tailwind, i18next.

**Spec:** `docs/superpowers/specs/2026-12-16-rich-text-allergens-design.md`

## Global Constraints

- Plain text objects (no `rich`, no `boldAllergens`) must render byte-for-byte as before on canvas, PDF, ZPL, TSPL.
- Markup grammar: only `<b>`, `<i>`, `<u>` (inline, nestable), `<h>` (whole line), entities `&lt; &gt; &amp;`. Parser is lenient and never throws; unknown tags are literal text.
- Canonical serialization: per run `<b><i><u>text</u></i></b>` (outer→inner b,i,u, only those set); adjacent runs with equal style merged; empty runs dropped; heading line wrapped in `<h>…</h>`; lines joined by `\n`.
- Heading line = 1.4 × fontSize and bold. Line height 1.2 × size; ascent 0.718 × size.
- Matching: case-insensitive; not preceded/followed by a letter or digit; whitespace inside a form matches `\s+`; longest form wins; emphasis only ever sets bold.
- Substituted placeholder values are escaped (`escapeText`) for rich objects and for `boldAllergens` objects; never for plain objects.
- `forms` stored as JSON array (SQLite tests), lowercased, trimmed, deduped. API limits: label 1–60 chars, 1–30 forms per label, form 1–60 chars, ≤200 labels.
- Canvas: no auto-fit (as today). PDF: auto-fit as today, 0.5 pt step.
- Release: **v0.25.0** in `frontend/package.json`, `frontend/package-lock.json` (root entries), `backend/pyproject.toml`, `backend/uv.lock` (barcodelabelgen-backend), `backend/app/version.py`; CHANGELOG; tag; GH release.
- Footer gains `· v{version}` linking to `https://github.com/AmigoUK/BarcodeLabelGen/releases/tag/v{version}`.

## Review Focus

- Dataset value containing `<b>`, `&`, `<2%` inserted into a rich / boldAllergens block → shown literally, no markup injection (test in Task 4).
- Allergen word at the very start/end of a line, next to punctuation `(MILK)`, `eggs.` and inside larger words `nutmeg`, `goats` (vectors in Task 1).
- Object with old-style `fontWeight: "bold"` converted to rich keeps looking bold and B can un-bold it (Task 7 test on `convertToRich`).
- Empty rich text / text that is only tags / heading-only line → no crash, nothing drawn (vectors + Task 4).
- Admin saves an empty list or a form with only spaces → 400, existing list untouched (Task 3).

---

### Task 0: Version in the footer

**Files:** Modify `frontend/vite.config.ts`, `frontend/src/vite-env.d.ts`, `frontend/src/components/AppFooter.tsx`; Create `frontend/src/lib/appVersion.ts`, `frontend/src/lib/appVersion.test.ts`.

**Interfaces:** Produces `APP_VERSION: string`, `releaseUrl(v: string): string`.

- [ ] Test: `releaseUrl("0.24.0") === "https://github.com/AmigoUK/BarcodeLabelGen/releases/tag/v0.24.0"`; `APP_VERSION` matches `/^\d+\.\d+\.\d+$/` and equals `package.json` version (read via fs in the test).
- [ ] Run `npx vitest run src/lib/appVersion.test.ts` → FAIL (module missing).
- [ ] vite `define: { __APP_VERSION__: JSON.stringify(pkg.version) }` (pkg read with `readFileSync`); declare `__APP_VERSION__` in `vite-env.d.ts`; vitest gets the same define (vite.config is shared). Footer appends separator + `<a href={releaseUrl(APP_VERSION)}>v{APP_VERSION}</a>` with the same muted link style.
- [ ] Re-run → PASS; `npm run typecheck && npm run lint`. Commit `feat(footer): show app version`.

### Task 1: Shared vectors + Python rich-text core

**Files:** Create `docs/fixtures/rich-text-vectors.json`, `backend/app/services/rich_text.py`, `backend/tests/test_rich_text.py`.

**Interfaces (Produces):**
```python
@dataclass(frozen=True) class Run: text: str; bold: bool=False; italic: bool=False; underline: bool=False
@dataclass(frozen=True) class Line: heading: bool; runs: tuple[Run, ...]
def parse(markup: str) -> list[Line]
def serialize(lines: Sequence[Line]) -> str
def escape_text(s: str) -> str
def strip_to_plain(markup: str) -> str
def compile_terms(forms: Iterable[str]) -> re.Pattern[str] | None   # None when no forms
def apply_emphasis(lines: Sequence[Line], pattern: re.Pattern[str] | None) -> list[Line]
```
Vector file sections (JSON): `parse` [{markup, lines}], `serialize` [{lines, markup}], `escape` [{text, escaped}], `strip` [{markup, plain}], `emphasis` [{markup, forms, expected}] (expected = canonical markup), `layout` (Task 4/6). Runs in JSON as `{"text","bold","italic","underline"}`, lines as `{"heading","runs"}`.

- [ ] Write vectors (≥40 cases) covering: plain text; nested `<b><i>x</i></b>`; reversed nesting `<i><b>x</b></i>` serializes canonically; unclosed `<b>` closes at line end; `</b>` without open ignored; unknown `<x>` literal; entities both ways and `&foo;` literal; `<h>` line with inline tags; `<h>` not at line start → literal; empty string → one empty line; multiple `\n`; adjacent-run merge; emphasis cases: `Wheat flour, MILK, eggs, nutmeg` with forms [wheat, milk, eggs, egg] → `<b>Wheat</b> flour, <b>MILK</b>, <b>eggs</b>, nutmeg`; `goats oats` [oats]; `(milk)`; `sesame seeds` with [sesame, sesame seeds] → whole phrase; `brazil  nuts` with [brazil nuts]; `<i>mi</i>lk` with [milk] → `<b><i>mi</i></b><b>lk</b>`; already-bold stays bold; `BOLD` with [bold]; forms empty → unchanged; diacritics `mąka pszenna` [pszenna].
- [ ] Test file loads the JSON via `Path(__file__).resolve().parents[2] / "docs/fixtures/rich-text-vectors.json"` and parametrizes each section. Run `uv run pytest tests/test_rich_text.py -q` → FAIL (import error).
- [ ] Implement. Boundary regex: `(?<![^\W_])(?:alt1|alt2…)(?![^\W_])`, flags `re.IGNORECASE`, alternatives = escaped forms sorted by length desc with internal whitespace → `\s+`. Emphasis works on the concatenated plain text of each line, then splits runs at match offsets.
- [ ] Re-run → PASS; `uv run ruff check . && uv run ruff format --check . && uv run mypy app`. Commit `feat(rich-text): python core + shared vectors`.

### Task 2: TypeScript rich-text core

**Files:** Create `frontend/src/lib/richText.ts`, `frontend/src/lib/richText.test.ts`.

**Interfaces (Produces):** `type Run = {text: string; bold: boolean; italic: boolean; underline: boolean}`, `type Line = {heading: boolean; runs: Run[]}`, `parse(markup): Line[]`, `serialize(lines): string`, `escapeText(s): string`, `stripToPlain(markup): string`, `compileTerms(forms: string[]): RegExp | null`, `applyEmphasis(lines, re: RegExp | null): Line[]`. Same semantics as Task 1; boundary `(?<![\p{L}\p{N}])…(?![\p{L}\p{N}])` with flags `giu`.

- [ ] Test reads `docs/fixtures/rich-text-vectors.json` via `readFileSync(new URL("../../../docs/fixtures/rich-text-vectors.json", import.meta.url))` and runs every non-layout section. Run → FAIL.
- [ ] Implement → `npx vitest run src/lib/richText.test.ts` PASS; typecheck + lint. Commit `feat(rich-text): typescript core`.

### Task 3: Emphasis terms — model, migration + seed, API

**Files:** Create `backend/app/models/emphasis_term.py`, `backend/alembic/versions/0013_emphasis_terms.py`, `backend/app/services/emphasis_terms.py`, `backend/app/routes/emphasis_terms.py`, `backend/app/schemas/emphasis_terms.py`, `backend/tests/test_emphasis_terms.py`; Modify `backend/app/models/__init__.py`, `backend/app/factory.py`.

**Interfaces (Produces):**
```python
class EmphasisTerm(Base): __tablename__="emphasis_terms"; id; label: str(60); forms: JSON list[str]; is_allergen: bool; sort_order: int; created_at; updated_at
UK_DEFAULT_TERMS: list[dict]   # label, forms, is_allergen — exactly the spec's seed list, in that order
def list_terms(session) -> list[EmphasisTerm]
def all_forms(session) -> list[str]
def replace_all(session, items: list[TermIn]) -> list[EmphasisTerm]
def restore_defaults(session) -> list[EmphasisTerm]
```
HTTP: `GET /api/emphasis-terms` (login) → `{"terms":[{id,label,forms,is_allergen}]}`; `PUT /api/admin/emphasis-terms` (admin) body `{"terms":[{label,forms,is_allergen}]}`; `POST /api/admin/emphasis-terms/restore-defaults` (admin). Validation per Global Constraints; label's own lowercased word auto-added to forms.

- [ ] Tests: editor GET 200 sees seeded list after `restore_defaults`; editor PUT 403; anon GET 401; admin PUT replaces list and normalises (`"  Milk "` → `"milk"`, dedupe); PUT `{"terms": []}` → 400 and list unchanged; form `"   "` → 400; 31 forms → 400; restore-defaults returns 19 labels incl. BOLD (`is_allergen` false), OATS, CRUSTACEANS; `all_forms` contains `"bold"`, `"spelt"`, `"sesame seeds"`. Run → FAIL.
- [ ] Implement; migration creates the table and bulk-inserts `UK_DEFAULT_TERMS` (copied literal in the migration, not imported). Run tests → PASS; full `uv run pytest -q`; ruff/mypy. Commit `feat(allergens): emphasis terms table, seed and API`.

### Task 4: PDF — rich layout, emphasis, safe substitution

**Files:** Create `backend/app/services/rich_layout.py`, `backend/tests/test_rich_pdf.py`; Modify `backend/app/services/pdf_renderer.py`, `backend/app/services/batch_render.py`, `backend/app/services/placeholders.py`, `backend/app/routes/generate.py`, `docs/fixtures/rich-text-vectors.json` (add `layout` section).

**Interfaces:**
- Consumes Task 1 core, Task 3 `all_forms`.
- Produces:
```python
@dataclass class Segment: x: float; text: str; bold: bool; italic: bool; underline: bool; width: float
@dataclass class LaidLine: top: float; size: float; height: float; width: float; segments: list[Segment]
@dataclass class Layout: font_size: float; lines: list[LaidLine]; fits: bool
def layout_rich(lines: Sequence[Line], *, font_size: float, width: float | None, height: float | None,
                align: str, measure: Callable[[str, bool, bool, float], float],
                auto_fit: tuple[float, float, float] | None = None) -> Layout   # auto_fit=(min,max,step)
def text_object_markup(obj: dict, pattern: re.Pattern | None) -> list[Line] | None  # None → plain path
render_template_pdf(..., emphasis_forms: list[str] | None = None)
render_batch_pdf(..., emphasis_forms: list[str] | None = None)
```
Layout rules: per source line size = font_size × (1.4 if heading else 1), heading forces bold; words = split on `" "` (pieces may span runs); greedy wrap when `width` set (first word of a line always placed); line width measured including inner spaces; `top` cumulative by `height = size × 1.2`; align center/right offsets only when `width` set; segments = merged consecutive pieces of equal style; auto-fit searches max→min by step until all lines ≤ width and total height ≤ height, else min with `fits=False`.

- [ ] Add `layout` vectors with the fake measurer `len(text) × size × (0.6 if bold else 0.5)` (italic ignored): wrap across runs, heading size, center/right align, auto-fit picks a size, no-width single line.
- [ ] Tests (`test_rich_pdf.py`): layout vectors; `substitute_object` on a rich object with row `{"sklad": "Milk <2% & <b>x</b>"}` yields escaped markup and the PDF text contains `Milk <2% & <b>x</b>` literally; plain object substitution unchanged; rendering `{"text":"Wheat flour, milk, nutmeg","boldAllergens":true,…}` with forms [wheat, milk] → pdfplumber chars of "Wheat"/"milk" have a Bold fontname, "nutmeg" not; manual `<u>` draws a line object; heading line chars are 1.4× size; QA: existing `test_pdf_renderer.py` and `test_batch_render.py` still pass unchanged. Run → FAIL.
- [ ] Implement: `_draw_text` dispatches to `_draw_rich_text` when `obj.get("rich") or obj.get("boldAllergens")`; markup = text if rich else `escape_text(text)`; underline `c.line` at baseline − 0.12 × size, width 0.06 × size; rotation as today. Substitution escaping in `batch_render.substitute_object` and `placeholders.substitute_dates_in_canvas` when rich/boldAllergens. Routes in `generate.py` load `all_forms(session)` once per request and pass it down.
- [ ] Run full `uv run pytest -q` → PASS; ruff/mypy. Commit `feat(pdf): rich text layout + allergen emphasis`.

### Task 5: ZPL/TSPL and other `text` readers

**Files:** Modify `backend/app/services/zpl/generator.py`, `backend/app/services/tspl/generator.py`, `backend/app/services/templates_io.py`; Test `backend/tests/test_zpl.py`, `backend/tests/test_tspl.py`, `backend/tests/test_templates_io.py` (new cases).

- [ ] Tests: rich object `"<h>Bread</h>\nFlour <b>milk</b> &amp; salt"` → ZPL `^FD` contains `Bread` and `Flour milk & salt`, no `<`; a warning with message containing `formatting` for that object id; TSPL same; plain objects' output unchanged (existing tests); `_object_summary` label shows stripped text. Run → FAIL.
- [ ] Implement via `strip_to_plain` (rich only; `boldAllergens`-only plain objects print plain text without warning). Tests PASS; full suite; ruff/mypy. Commit `feat(zpl,tspl): strip rich markup with warning`.

### Task 6: Canvas rendering

**Files:** Create `frontend/src/lib/richLayout.ts`, `frontend/src/lib/richLayout.test.ts`, `frontend/src/editor/objects/RichTextObject.tsx`, `frontend/src/hooks/useEmphasisTerms.ts`; Modify `frontend/src/editor/types.ts` (`rich?: boolean; boldAllergens?: boolean`), `frontend/src/editor/Canvas.tsx` (dispatch), `frontend/src/editor/units.ts` (`stripToPlain` for single-line bbox).

**Interfaces:** `layoutRich(lines, opts: {fontSize; width?; align; measure: (text, bold, italic, size) => number}): Layout` (same shape as Task 4, camelCase, no auto-fit); `useEmphasisTerms(): { forms: string[] }` (GET `/api/emphasis-terms`, staleTime 5 min).

- [ ] Test: run the `layout` vectors that have no `auto_fit` through `layoutRich` with the same fake measurer → equal output. Run → FAIL.
- [ ] Implement layout; `RichTextObject` = Konva `Group` (id, x, y, rotation, draggable, same select/drag/transform handlers as `TextObject`; transform end resizes width/height like block mode) containing one `Text` per segment (fontStyle from bold/italic, fontSize = size × scale) and a `Line` per underlined segment; measure via a shared offscreen canvas `measureText` with `${italic?"italic ":""}${bold?"bold ":""}${px}px ${fontFamily}`; apply `applyEmphasis(parse(markup), compileTerms(forms))` when `boldAllergens`. Canvas uses `RichTextObject` when `rich || boldAllergens`.
- [ ] Vitest PASS; typecheck/lint. Commit `feat(editor): render rich text on canvas`.

### Task 7: Right-panel WYSIWYG field

**Files:** Create `frontend/src/editor/RichTextField.tsx`, `frontend/src/editor/richDom.ts`, `frontend/src/editor/richDom.test.ts` (`// @vitest-environment jsdom`); Modify `frontend/src/editor/RightPanel.tsx` (TextProps), `frontend/package.json` (devDependency `jsdom`), `frontend/src/i18n/locales/{pl,en}.json`.

**Interfaces:** `linesToHtml(lines: Line[]): string` (one `<div data-h="1"?>` per line, inline `<b><i><u>`, text escaped, empty line → `<div><br></div>`); `domToLines(root: HTMLElement): Line[]` (reads `b/strong`, `i/em`, `u`, inline `font-weight:bold|700`, `font-style:italic`, `text-decoration:underline`; each block child = a line, `<br>` inside a block splits lines, `data-h` → heading); `convertToRich(obj: TextObject): Partial<TextObject>` (escape text, fold object bold/italic into markup, reset `fontWeight`/`fontStyle` to normal, set `rich: true`).

- [ ] Tests: `domToLines(el with linesToHtml(parse(m)))` round-trips for the `parse` vectors; Chrome-style `<span style="font-weight: bold">` read as bold; pasted `<p>` blocks become lines; `convertToRich({text:"a<b", fontWeight:"bold"})` → `{rich:true, text:"<b>a&lt;b</b>", fontWeight:"normal", fontStyle:"normal"}`. Run → FAIL.
- [ ] Implement `richDom.ts`; `RichTextField` (contenteditable, `min-h` ≈ 6 rows, `resize-y`, toolbar B I U H with active state from `document.queryCommandState`, Ctrl/Cmd+B/I/U, H toggles `data-h` on selected line divs, paste as plain text via `insertText`, input debounced 300 ms → `update({text: serialize(domToLines(root))})`; external text changes re-render only when not focused). TextProps: B/I/U/H on a plain object calls `convertToRich` first; "Bold allergens" checkbox for every text object (`boldAllergens`); object bold/italic selects hidden when `rich`. i18n keys `editor.bold`, `editor.italic`, `editor.underline`, `editor.heading`, `editor.boldAllergens`, `editor.boldAllergensHint`.
- [ ] Vitest PASS; typecheck/lint/format. Commit `feat(editor): WYSIWYG rich text field`.

### Task 8: Admin "Allergens" page

**Files:** Create `frontend/src/pages/admin/AllergensPage.tsx`, `frontend/src/hooks/useEmphasisTermsAdmin.ts`; Modify `frontend/src/App.tsx` (route `/admin/allergens`, admin-only like `/admin/users`), `frontend/src/layouts/AppLayout.tsx` (nav item), i18n.

- [ ] Page: two groups (Allergens / Other emphasised words by `is_allergen`), each row: label input, forms as removable chips + add-form input (Enter adds), allergen checkbox, delete row; "Add word", "Save" (PUT, shows server validation errors), "Restore UK defaults" (confirm, POST). Footer present (shell page).
- [ ] typecheck/lint/vitest PASS. Commit `feat(admin): allergens page`.

### Task 9: Release v0.25.0 + E2E

- [ ] Bump versions (see Global Constraints); CHANGELOG `[0.25.0] — 2026-12-16` Added (rich text, allergens, admin page, footer version) + Changed (ZPL/TSPL warning) + links; HELP.pl.md / HELP.en.md short section "Formatowanie tekstu i alergeny" / "Text formatting and allergens".
- [ ] `docker compose up -d --build web nginx`; migration 0013 applied; `/api/health` → 0.25.0; Playwright script (own fixtures via API): bold a word in the panel → canvas Text node with bold fontStyle; `boldAllergens` + dataset row "Wheat flour, MILK, eggs, nutmeg" → generated PDF chars bold for Wheat/MILK/eggs, regular for nutmeg; admin adds term "flour" → it bolds; footer shows `v0.25.0`.
- [ ] Full backend + frontend suites green; commit `chore(release): v0.25.0 — rich text + automatic allergen emphasis`; final whole-branch review; merge to main, tag, push, GH release.
