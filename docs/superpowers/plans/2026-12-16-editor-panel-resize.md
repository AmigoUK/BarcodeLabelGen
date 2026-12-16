# Editor Panel Resize Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make the editor's right panel width draggable (persisted) and the text object's textarea 6 rows tall.

**Architecture:** Pure width logic (clamp, load, save) lives in a small tested module; `RightPanel` holds width state and renders a pointer/keyboard-driven separator on its left edge. The canvas already re-fits via its `ResizeObserver`.

**Tech Stack:** React 18 + TypeScript + Tailwind, Vitest (node env, no DOM).

**Spec:** `docs/superpowers/specs/2026-12-16-editor-panel-resize-design.md`

## Global Constraints

- Min width 288 px; max `min(720, floor(viewport * 0.5))` px; default 288.
- localStorage key `blg.editor.rightPanelWidth`.
- Keyboard step 16 px; double-click resets to 288.
- Text textarea `rows={6}` + `resize-y`; other textareas untouched.
- Release v0.24.0 in `frontend/package.json`, `backend/pyproject.toml`, `backend/app/version.py`, CHANGELOG.

## Review Focus

- Corrupt / non-numeric / out-of-range localStorage value → falls back to clamped default, never NaN width.
- Small viewport where 50% < 288 → min wins (width 288), panel never collapses below today's size.
- Window shrinks after a wide width was saved → width re-clamped on `resize`.
- localStorage unavailable (private mode throws) → no crash, width works in-session.
- Dragging across the Konva canvas → pointer capture keeps the drag alive and no canvas selection happens.

---

### Task 1: Width logic module

**Files:**
- Create: `frontend/src/editor/panelWidth.ts`
- Test: `frontend/src/editor/panelWidth.test.ts`

**Interfaces:**
- Produces: `PANEL_MIN = 288`, `PANEL_MAX = 720`, `PANEL_STORAGE_KEY`, `maxPanelWidth(viewport: number): number`, `clampPanelWidth(w: number, viewport: number): number`, `loadPanelWidth(storage: Pick<Storage,"getItem"> | null, viewport: number): number`, `savePanelWidth(storage: Pick<Storage,"setItem"> | null, w: number): void`.

- [ ] Step 1: tests — `clampPanelWidth(100, 1920) === 288`; `clampPanelWidth(5000, 1920) === 720`; `clampPanelWidth(500, 800) === 400`; `clampPanelWidth(500, 400) === 288` (min wins); `clampPanelWidth(NaN, 1920) === 288`; `loadPanelWidth` with `"abc"`, `null`, `"9999"`, throwing getItem → 288/288/720/288; `savePanelWidth` with throwing setItem does not throw and stores `String(Math.round(w))`.
- [ ] Step 2: `npx vitest run src/editor/panelWidth.test.ts` → FAIL (module missing).
- [ ] Step 3: implement; all storage access in try/catch.
- [ ] Step 4: re-run → PASS. Step 5: commit.

### Task 2: Resizable RightPanel + taller textarea

**Files:**
- Modify: `frontend/src/editor/RightPanel.tsx` (aside at :86, TextProps textarea at :200)
- Modify: `frontend/src/i18n/locales/{pl,en}.json` (key `editor.resizePanel`: "Zmień szerokość panelu (dwuklik: domyślna)" / "Resize panel (double-click: default)")

**Interfaces:** Consumes Task 1 exports.

- [ ] Step 1: width state initialised from `loadPanelWidth(window.localStorage, window.innerWidth)`; `window` resize listener re-clamps; aside gets `style={{ width }}` and `relative`, loses `w-72`.
- [ ] Step 2: separator `div` absolutely positioned on the aside's left edge (`-left-1 w-2 cursor-col-resize`, hover/drag indigo highlight), `role="separator" aria-orientation="vertical" aria-valuemin/max/now tabIndex=0 aria-label/title=t("editor.resizePanel")`. Pointer down → `setPointerCapture`, record start x + width; move → `width = clamp(startW + (startX - clientX))`; up → save. `body.style.userSelect="none"` during drag. Double-click → 288 + save. ArrowLeft widens / ArrowRight narrows by 16 + save.
- [ ] Step 3: TextProps textarea `rows={6}` and add `resize-y` class.
- [ ] Step 4: `npm run typecheck && npm run lint && npm test` → all pass. Commit.

### Task 3: Release v0.24.0 + verify in running app

- [ ] Step 1: bump the three version files; CHANGELOG `[0.24.0] — 2026-12-16` `### Added` entry + compare links.
- [ ] Step 2: `docker compose up -d --build nginx web`; `/api/health` reports `0.24.0`; manual browser check of drag, double-click, reload persistence, textarea height.
- [ ] Step 3: commit `chore(release): v0.24.0 — resizable editor right panel`, tag, push branch, open PR (merge/tag/GH release after user OK).
