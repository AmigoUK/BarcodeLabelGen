# Rich text blocks + automatic allergen emphasis — design

**Date:** 2026-12-16
**Status:** draft, awaiting approval
**Track:** project 2 of 4 (1 = resizable panel, shipped in v0.24.0; 3 = styled
blocks on Zebra via `^GFA` raster, hybrid; 4 = native TPCL for Toshiba, F42)

## Intent and the why

The user prints UK food labels (bakery). UK/EU food-information law requires
the 14 regulated allergens to be **emphasised** in the ingredients list. The
ingredients usually come from a dataset column (`{{sklad}}`), so nobody types
them in the editor: the emphasis has to happen **automatically, at render
time, after placeholder substitution**. The user also wants manual inline
formatting inside one text block: **bold**, *italic*, underline and a
heading line, edited WYSIWYG.

Success: a template with `Ingredients: {{sklad}}` and "Bold allergens" on
renders every listed allergen in bold in the PDF for every dataset row, with
no manual work; manual B/I/U/H formatting looks the same on the canvas and in
the PDF.

## Goals

1. Inline styles inside a text object: bold, italic, underline (per span);
   heading (per line).
2. WYSIWYG editing in the right panel (decided: in the panel, not on the
   canvas).
3. A company-wide list of terms to emphasise, editable by admins, seeded with
   the UK default list.
4. Per-text-block switch "Bold allergens" that bolds every matching term after
   placeholder/date substitution.
5. Canvas preview and PDF agree on layout (wrap, auto-fit, alignment).

## Non-goals (this project)

- Printing styled blocks on Zebra / Toshiba with the styles (projects 3, 4).
- Inline editing directly on the canvas.
- Rich text in table cells, per-span font size/colour/family, lists, links.
- Per-user allergen lists (decided: one list for the whole company).
- Language-aware stemming/morphology: matching is by listed word forms only.

## Anti-goals (failure even if it "works")

- Existing templates change appearance, or ZPL/TSPL export/printing of
  existing templates breaks.
- Dataset values containing `<`, `>` or `&` corrupt the output or inject
  markup.
- An allergen silently not bolded because of letter case or plural.
- A term bolded inside another word ("egg" inside "nutmeg", "oats" inside
  "goats").

## Constraints

- Stack: Flask + SQLAlchemy + Alembic + ReportLab (backend), React + Konva +
  Zustand (frontend). No new runtime service. Fonts: ReportLab built-in
  Helvetica/Times/Courier families (bold/italic variants already resolved by
  `_resolve_font`), browser fonts on the canvas.
- Text layout constants already shared in spirit: line height 1.2 ×
  font size (`_LINE_HEIGHT_FACTOR`), ascent 0.718 (`_ASCENT_RATIO`).
- Release management: minor bump → **v0.25.0**, CHANGELOG, tag, GH release.

## Approaches (decided: A)

- **A. Lightweight HTML-like markup in the existing `text` field, flagged by
  `rich: true` (picked).** Minimal change to everything that already reads
  `text` (placeholder substitution, series wizard, versions, template
  import/export); plain objects stay byte-identical.
- B. Structured runs (`runs: [{text,bold,…}]`) — rejected: every consumer
  must learn runs, `{{placeholder}}` can straddle run boundaries, ~2× the
  change surface and regression risk.
- C. Markdown-like (`**b**`, `_i_`, `# h`) — rejected: `*` and `_` occur in
  real ingredient text and product codes; fragile WYSIWYG round-trip.

## Design

### 1. Data model

`TextObject` gains two optional fields (frontend `types.ts`, mirrored loosely
in backend dict handling):

```ts
rich?: boolean;           // text is markup (see grammar); absent/false = plain
boldAllergens?: boolean;  // emphasise allergen terms at render time
```

Markup grammar (only these, everything else is escaped text):

- Inline: `<b>…</b>`, `<i>…</i>`, `<u>…</u>`, nestable in any order.
- Line: a line wrapped as `<h>…</h>` is a heading. A line = text between
  `\n` separators (existing semantics). `<h>` may contain inline tags.
- Entities: `&lt;` `&gt;` `&amp;` only. Literal `<`, `>`, `&` in user text
  are always stored escaped.
- `{{placeholders}}` stay literal inside the markup.
- Unknown/unbalanced tags: the parser is lenient — unknown tags are kept as
  literal text, unclosed tags close at end of line. Never throws.

A rich object whose markup contains no tags renders exactly like the plain
equivalent.

`boldAllergens` is allowed on plain objects too. Their text is **taken
literally** (never parsed as markup): at render time the substituted plain
text is passed through `escapeText` and then parsed, so `Milk <2%` stays text.
Ticking the checkbox does **not** convert the object to rich. *(Builder call.)*

Object-level `fontWeight` / `fontStyle` vs. spans: on conversion to rich (first
B/I/U/H click) an object-level bold/italic is folded into the markup (whole
text wrapped in `<b>`/`<i>`) and the object fields are reset to normal; for
rich objects the panel hides the object-level bold/italic selects. So spans
are the single source of truth and B can always un-bold. *(Builder call.)*

### 2. Shared rich-text core (implemented twice, one test-vector file)

Pure modules, no I/O:

- Frontend `frontend/src/lib/richText.ts`, backend
  `backend/app/services/rich_text.py`, same API shape:
  - `parse(markup) -> Line[]` where `Line = { heading: bool, runs: Run[] }`,
    `Run = { text, bold, italic, underline }` (entities decoded).
  - `serialize(lines) -> markup` (canonical form: tags in b,i,u order,
    adjacent equal runs merged).
  - `escapeText(s)` (for values inserted into markup).
  - `stripToPlain(markup) -> str` (for ZPL/TSPL export and summaries).
  - `applyAllergenEmphasis(lines, terms) -> lines` — splits runs at matches
    and sets `bold = true` on matched spans; never un-bolds.
- Shared fixtures: `docs/fixtures/rich-text-vectors.json` (parse/serialize
  round-trips, escaping, allergen matching cases) loaded by both vitest and
  pytest so the two implementations cannot drift.

### 3. Placeholder substitution with rich objects

Where `{{…}}` is substituted for a text object (`batch_render.substitute_object`,
`placeholders.substitute_dates_in_canvas`, and the frontend canvas preview
for date placeholders), if the object is rich the **substituted value is
passed through `escapeText` first**. A dataset value `Milk <2%` becomes
`Milk &lt;2%` in the markup and renders as `Milk <2%`. Plain objects are
unchanged. A placeholder inside `<b>` gives a bold value.

### 4. Allergen terms

**Storage:** new table `emphasis_terms` (Alembic `0013_emphasis_terms`):
`id`, `label` (display group, e.g. "MILK"), `forms` (text[] of words/phrases
to match, e.g. `["milk","butter","cream","cheese","whey","yoghurt","lactose"]`),
`is_allergen` (bool; false for e.g. "BOLD"), `sort_order`, timestamps.
Company-wide; no owner.

**Seed (migration data, UK default as given by the user + required
additions):** WHEAT (wheat, spelt, khorasan), RYE, BARLEY, OATS (oat, oats),
SOYA (soya, soy, soybean,
soybeans), BOLD (`is_allergen=false`), CELERY, EGG (egg, eggs), MILK (milk,
butter, cream, cheese, whey, yoghurt, lactose), MUSTARD, NUTS (nuts, nut,
almond(s), hazelnut(s), walnut(s), cashew(s), pecan(s), brazil nut(s),
pistachio(s), macadamia(s)), PEANUTS (peanut, peanuts), SESAME SEEDS
(sesame, sesame seeds), LUPIN (lupin, lupine), SULPHUR DIOXIDE (sulphur
dioxide, sulphite, sulphites, sulfite, sulfites), GLUTEN, FISH, MOLLUSCS
(mollusc, molluscs), CRUSTACEANS (crustacean, crustaceans), CELERY (celery,
celeriac), MUSTARD. Each label's own word (lowercased) is always one of its
forms. Seed is English only (UK labels); Polish forms can be added by the
admin. *(Builder call: obvious singular/plural and the law's named gluten
cereals added to the user's list.)*

**BOLD and `is_allergen`:** the user wants the word "BOLD" itself emphasised
(product descriptions say "allergens in **BOLD**"). So BOLD is an ordinary
group with form `bold`. `is_allergen` is **display only** (admin list groups
"Allergens" vs "Other emphasised words"); matching treats every group the
same — "Bold allergens" emphasises all groups.

**Matching rules:**
- Case-insensitive; Unicode-aware word boundaries: a match must not be
  preceded or followed by a letter or digit (so "eggs" matches in "EGGS,",
  "(egg)", "egg-free"; not in "nutmeg", "goats").
- Multi-word forms match across single or multiple spaces ("brazil  nut").
- Longest form wins on overlap ("sesame seeds" over "sesame").
- Matching runs over the plain text of a line (runs concatenated) so a term
  split by a manual tag boundary (`<i>mi</i>lk`) still matches.
- The original letter case of the text is preserved (no auto-uppercasing).

**API:** `GET /api/emphasis-terms` (any logged-in user — the editor needs it
for the canvas), `PUT /api/admin/emphasis-terms` (admin; replaces the whole
list in one transaction; validation: label 1–60 chars, 1–30 forms per label,
each form 1–60 chars, max 200 labels; forms trimmed, lowercased, deduped).

**Admin UI:** new nav item under Admin: "Allergens / Alergeny"
(`/admin/allergens`): table of labels with their forms as removable chips,
add-form input per row, "allergen" checkbox, add/delete row, Save, and
"Restore UK defaults". PL + EN translations.

### 5. Editor (right panel)

- `TextProps` replaces the plain textarea with a `RichTextField` component
  when the object is rich **or** the user presses a format button — the first
  B/I/U/H click on a plain object converts it (`rich: true`, text escaped).
  Plain objects that are never formatted stay plain.
- `RichTextField`: a `contenteditable` div (same size/look as the textarea:
  6 rows min, `resize-y`) with a toolbar **B I U H** and the "Bold allergens"
  checkbox. Ctrl/Cmd+B/I/U toggle styles on the selection; H toggles heading
  on the line(s) of the caret/selection. Enter inserts a line break
  (`\n`), never a `<div>`/`<p>`. Paste is plain-text only.
- The DOM ⇄ markup conversion goes through `richText.ts` (`parse` /
  `serialize`) — the stored value is always canonical markup, never raw
  browser HTML. Undo/redo stays the editor store's (each committed change is
  one `updateObject`), debounced while typing like the textarea today.
- Placeholder chips and the dynamic-fields hint keep working (they read the
  markup; `{{…}}` is literal).
- Toolbar buttons show the active state for the caret position.

### 6. Canvas rendering

`TextObject.tsx`: plain objects render exactly as today. Rich objects render
through a new `RichTextObject` (Konva `Group` of `Text` nodes, one per run
segment per line, plus a `Line` per underlined segment), laid out by a pure
`layoutRich(lines, opts, measure)` function in `frontend/src/lib/richLayout.ts`:

- Greedy word wrap over runs (a word may span runs), honouring `\n`,
  `width`, `align`; heading lines at 1.4 × `fontSize`, bold.
- No auto-fit on the canvas, exactly like plain text today (the canvas
  renders at `fontSize`; auto-fit happens in the PDF). Converting a block to
  rich must not change its on-canvas size. *(Builder call: parity with the
  existing plain-text behaviour.)*
- Fonts: canvas measures with the browser fonts it uses today; the PDF uses
  the embedded Liberation fonts. Line breaks are "close", not guaranteed
  identical — same as plain text today; the PDF preview is the source of
  truth. *(Builder call: vendoring webfonts for exact parity is out of
  scope.)*
- `measure(text, font)` injected (canvas `measureText` in the browser, a fake
  in tests).
- Selection/transform/drag behave as today (the Group carries id, x, y,
  rotation; block resize changes width/height, not font).
- Allergen emphasis applied on the canvas too when `boldAllergens` is on,
  using terms from `GET /api/emphasis-terms` (React Query, cached). On the
  canvas `{{placeholders}}` are shown literally (as today), so only literal
  text gets emphasised there; PDF preview shows the real result.

### 7. PDF rendering

`pdf_renderer._draw_text`: plain objects unchanged. Rich (or
`boldAllergens`) objects go through `_draw_rich_text`, which mirrors
`layoutRich` in Python (`rich_layout.py`): same wrap/auto-fit/align/
heading rules using `stringWidth` with the per-run font from
`_resolve_font` (bold/italic per run), drawing runs with `drawString` at
the computed x and underline with `line()` at baseline − 0.12 × size,
thickness 0.06 × size. *(Builder call: a mirrored custom layout instead of
ReportLab `Paragraph` — `Paragraph` would wrap differently from the canvas
and from today's `_wrap_lines`, breaking preview/PDF parity.)*

The allergen term list is loaded once per render request (single label,
batch, preview) and passed down to `_draw_text` via the existing render
entry points; batch jobs load it once per job.

Overflow warnings ("text didn't fit…") behave as today.

### 8. ZPL / TSPL export and printing (until projects 3/4)

Generators call `stripToPlain` for rich objects (escaped entities decoded,
tags dropped, heading lines kept as plain lines) and add a warning per
object: "formatting (bold/italic/underline/heading) is not printed in
ZPL/TSPL yet". The print dialog already surfaces generator warnings.
ZPL import is unchanged (produces plain objects).

### 9. Other consumers of `text`

- `units.ts` bounding box for single-line text uses `stripToPlain` for length.
- Template import/export summary (`templates_io._object_summary`) uses
  `stripToPlain`.
- Series wizard placeholder detection works on markup as-is (regex on `{{}}`).
- Template versions/history: no change (markup is just text).

## Testing

- Shared vectors (JSON) run in vitest and pytest: parse/serialize
  round-trip, entity escaping, lenient parsing of broken markup, allergen
  matching (case, plurals, boundaries incl. nutmeg/goats, multi-word,
  longest-wins, split-by-tag, never-unbold).
- Backend: migration seeds the list; API auth (editor GET ok, editor PUT
  403, admin PUT validates); substitution escapes values only for rich
  objects; PDF render of a rich block with `boldAllergens` uses bold font
  for matched words (check via pdfplumber char fontnames); plain-object PDF
  output unchanged for the existing QA templates (`flask qa-templates`,
  `qa-text-align` still pass); ZPL/TSPL strip + warning.
- Frontend: `layoutRich` wrap/auto-fit/heading with a fake measurer;
  serialize/parse of DOM-produced structures; typecheck/lint.
- E2E (Playwright, headless): the test creates its own template + dataset
  via the API (no reliance on local demo data); format a word bold in the
  panel → canvas shows bold; enable "Bold allergens" with a dataset row
  containing "Wheat flour, MILK, eggs, nutmeg" → PDF has wheat/MILK/eggs bold
  and nutmeg regular; admin adds a term → it bolds.

## Left to the builder

- Exact component split inside the editor and admin page, styling within the
  existing Tailwind look.
- contenteditable implementation details (selection save/restore), as long as
  the stored value is canonical markup and paste is plain text.
- Exact pdfplumber assertions and test fixture contents.
