# Editor: resizable right panel + taller text field — design (short)

**Date:** 2026-12-16
**Status:** awaiting approval
**Size:** small change (project 1 of 4 in the "rich text / allergens" track)

## Intent

The user edits long text blocks (ingredient lists) in the right panel. The
panel is a fixed 288 px (`w-72`) and the text field is 3 rows high — too
cramped. This is step 1 of a larger track: (2) rich-text runs + manual
B/I/U/heading + automatic allergen bolding, (3) printing styled blocks on
Zebra via `^GFA` raster (hybrid), (4) native TPCL for Toshiba (F42).

## Approaches

- **Drag handle on the panel's left edge (picked).** Familiar (VS Code,
  Figma), no new dependency, the canvas already re-fits via
  `ResizeObserver` in `Canvas.tsx`.
- Preset widths (S/M/L toggle) — rejected: the user asked for dragging.
- A split-pane library — rejected: one handle doesn't justify a dependency.

## Design

- `RightPanel` width becomes state; a 4–6 px vertical handle on its left
  edge (`cursor-col-resize`, highlighted on hover/drag) resizes it with
  pointer events (pointer capture, so dragging over the Konva canvas works).
- Limits: min 288 px (today's width), max `min(720 px, 50% of viewport)`;
  clamped again on window resize.
- Double-click on the handle resets to 288 px.
- Width persisted in `localStorage` (`blg.editor.rightPanelWidth`) — per
  browser, no backend change. *(Builder call: per-user server setting not
  worth it now.)*
- Keyboard accessibility: handle is focusable (`role="separator"`,
  `aria-orientation="vertical"`, `aria-valuenow`), ←/→ change width by 16 px.
- Text object's "Text" textarea: `rows` 3 → 6, plus `resize-y` so the user
  can stretch it further. Other textareas (barcode data, table cells)
  unchanged.

## Non-goals

- Left panel resizing; collapsing panels.
- Any change to rendering, data model or printing.

## Release

Minor bump (new user-visible feature) → **v0.24.0**, CHANGELOG entry, tag, GitHub release
(per project release workflow). Verified with `tsc` + `eslint` and a manual
check in the running app.
