import { placeholderKey } from "../lib/richText";
import { useCallback, useEffect, useRef, useState } from "react";
import type { KeyboardEvent, PointerEvent } from "react";
import { useTranslation } from "react-i18next";
import { Input } from "../components/ui/Input";
import { Select } from "../components/ui/Select";
import { Button } from "../components/ui/Button";
import { evaluateDatePlaceholder } from "../lib/datePlaceholder";
import {
  PANEL_MIN,
  clampPanelWidth,
  loadPanelWidth,
  maxPanelWidth,
  savePanelWidth,
} from "./panelWidth";
import {
  type FormatCommand,
  FormatToolbar,
  type PendingFormat,
  RichTextField,
} from "./RichTextField";
import { clampSelection, convertToRich } from "./richDom";
import { useEditorStore } from "./store";
import type {
  BarcodeObject,
  BarcodeType,
  EditorObject,
  ImageObject,
  LineObject,
  RectObject,
  TableObject,
  TextObject,
} from "./types";

const BARCODE_TYPES: { value: BarcodeType; label: string }[] = [
  { value: "ean13", label: "EAN-13" },
  { value: "ean14", label: "EAN-14" },
  { value: "gtin", label: "GTIN" },
  { value: "code128", label: "Code 128" },
  { value: "gs1_128", label: "GS1-128 (EAN-128)" },
  { value: "qr", label: "QR" },
];

function detectPlaceholders(value: string, rich: boolean): string[] {
  const out = new Set<string>();
  const pattern = /\{\{\s*([^}]+?)\s*\}\}/g;
  let m: RegExpExecArray | null;
  while ((m = pattern.exec(value)) !== null) {
    out.add(placeholderKey(m[1], rich));
  }
  return Array.from(out);
}

function PlaceholderChips({
  value,
  label,
  rich = false,
}: {
  value: string;
  label: string;
  rich?: boolean;
}) {
  const { t } = useTranslation();
  const fields = detectPlaceholders(value, rich);
  if (fields.length === 0) return null;
  return (
    <div className="mt-1 space-y-1">
      <p className="text-xs text-slate-500">{label}</p>
      <div className="flex flex-wrap gap-1">
        {fields.map((f) => {
          const datePreview = evaluateDatePlaceholder(f);
          return datePreview !== null ? (
            <span
              key={f}
              title={t("editor.datePreviewTooltip")}
              className="rounded bg-emerald-900/40 px-2 py-0.5 font-mono text-xs text-emerald-300"
            >
              {`{{${f}}} → ${datePreview}`}
            </span>
          ) : (
            <span
              key={f}
              className="rounded bg-indigo-900/40 px-2 py-0.5 font-mono text-xs text-indigo-300"
            >
              {`{{${f}}}`}
            </span>
          );
        })}
      </div>
    </div>
  );
}

const KEY_STEP = 16;
const NO_FORMAT = { bold: false, italic: false, underline: false, heading: false };

function storage(): Storage | null {
  try {
    return window.localStorage;
  } catch {
    return null;
  }
}

/** Width state for the right panel: persisted, re-clamped on window resize,
 *  driven by a pointer drag or the keyboard on the separator. */
function useResizablePanel() {
  const [width, setWidth] = useState(() => loadPanelWidth(storage(), window.innerWidth));
  const [dragging, setDragging] = useState(false);
  const drag = useRef<{ startX: number; startWidth: number } | null>(null);
  const widthRef = useRef(width);
  widthRef.current = width;

  useEffect(() => {
    const onResize = () => setWidth((w) => clampPanelWidth(w, window.innerWidth));
    window.addEventListener("resize", onResize);
    return () => window.removeEventListener("resize", onResize);
  }, []);

  const commit = useCallback((w: number) => {
    const next = clampPanelWidth(w, window.innerWidth);
    setWidth(next);
    savePanelWidth(storage(), next);
  }, []);

  const onPointerDown = (e: PointerEvent<HTMLDivElement>) => {
    if (e.button !== 0) return;
    e.preventDefault();
    e.currentTarget.setPointerCapture(e.pointerId);
    drag.current = { startX: e.clientX, startWidth: widthRef.current };
    setDragging(true);
    document.body.style.userSelect = "none";
  };
  const onPointerMove = (e: PointerEvent<HTMLDivElement>) => {
    if (!drag.current) return;
    // Handle sits on the panel's LEFT edge: moving left widens the panel.
    const w = drag.current.startWidth + (drag.current.startX - e.clientX);
    setWidth(clampPanelWidth(w, window.innerWidth));
  };
  const endDrag = (e: PointerEvent<HTMLDivElement>) => {
    if (!drag.current) return;
    drag.current = null;
    setDragging(false);
    document.body.style.userSelect = "";
    if (e.currentTarget.hasPointerCapture(e.pointerId)) {
      e.currentTarget.releasePointerCapture(e.pointerId);
    }
    savePanelWidth(storage(), widthRef.current);
  };
  const onKeyDown = (e: KeyboardEvent<HTMLDivElement>) => {
    if (e.key === "ArrowLeft") commit(widthRef.current + KEY_STEP);
    else if (e.key === "ArrowRight") commit(widthRef.current - KEY_STEP);
    else if (e.key === "Home") commit(PANEL_MIN);
    else return;
    e.preventDefault();
  };

  return {
    width,
    dragging,
    handleProps: {
      onPointerDown,
      onPointerMove,
      onPointerUp: endDrag,
      onPointerCancel: endDrag,
      onKeyDown,
      onDoubleClick: () => commit(PANEL_MIN),
    },
  };
}

export function RightPanel() {
  const { t } = useTranslation();
  const canvas = useEditorStore((s) => s.canvas);
  const selectedIds = useEditorStore((s) => s.selectedIds);
  const updateObject = useEditorStore((s) => s.updateObject);
  const deleteObject = useEditorStore((s) => s.deleteObject);

  // Per-object props only make sense with exactly one selection. With
  // 2+ selected, the user is in alignment mode (handled by AlignmentBar)
  // and per-object property editing would just show one object's
  // properties arbitrarily — so we surface a count instead.
  const selected =
    selectedIds.length === 1
      ? (canvas?.objects.find((o) => o.id === selectedIds[0]) ?? null)
      : null;

  const panel = useResizablePanel();

  return (
    <aside
      style={{ width: panel.width }}
      className="relative shrink-0 border-l border-slate-800 bg-slate-950"
    >
      <div
        role="separator"
        aria-orientation="vertical"
        aria-label={t("editor.resizePanel")}
        title={t("editor.resizePanel")}
        aria-valuemin={PANEL_MIN}
        aria-valuemax={maxPanelWidth(window.innerWidth)}
        aria-valuenow={panel.width}
        tabIndex={0}
        {...panel.handleProps}
        className={`absolute inset-y-0 left-0 z-10 w-1.5 cursor-col-resize touch-none transition-colors hover:bg-indigo-500/60 focus:bg-indigo-500/60 focus:outline-none ${
          panel.dragging ? "bg-indigo-500/80" : ""
        }`}
      />
      <div className="h-full space-y-4 overflow-y-auto p-4">
        <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
          {t("editor.properties")}
        </h3>

        {selectedIds.length === 0 && (
          <p className="text-sm text-slate-500">{t("editor.selectToEdit")}</p>
        )}
        {selectedIds.length >= 2 && (
          <p className="text-sm text-slate-400">
            {t("editor.multiSelected", { count: selectedIds.length })}
          </p>
        )}

        {selected && (
          <>
            <LayerProps obj={selected} update={(p) => updateObject(selected.id, p)} />
            <CommonProps obj={selected} update={(p) => updateObject(selected.id, p)} />
            {selected.type === "text" && (
              <TextProps obj={selected} update={(p) => updateObject(selected.id, p)} />
            )}
            {selected.type === "rect" && (
              <RectProps obj={selected} update={(p) => updateObject(selected.id, p)} />
            )}
            {selected.type === "image" && (
              <ImageProps obj={selected} update={(p) => updateObject(selected.id, p)} />
            )}
            {selected.type === "line" && (
              <LineProps obj={selected} update={(p) => updateObject(selected.id, p)} />
            )}
            {selected.type === "barcode" && (
              <BarcodeProps obj={selected} update={(p) => updateObject(selected.id, p)} />
            )}
            {selected.type === "table" && (
              <TableProps obj={selected} update={(p) => updateObject(selected.id, p)} />
            )}

            <div className="pt-3">
              <Button variant="danger" className="w-full" onClick={() => deleteObject(selected.id)}>
                {t("common.delete")}
              </Button>
            </div>
          </>
        )}
      </div>
    </aside>
  );
}

function LayerProps({
  obj,
  update,
}: {
  obj: EditorObject;
  update: (p: Partial<EditorObject>) => void;
}) {
  const { t } = useTranslation();
  // Defaults: missing key = unlocked + printable. The onChange handlers
  // emit the raw boolean so the persisted JSONB carries explicit values
  // once the user toggles them — no implicit "true means same as
  // missing" trickery.
  const locked = obj.locked === true;
  const printable = obj.printable !== false;
  return (
    <div className="space-y-2">
      <label className="flex items-center gap-2 text-sm text-slate-200">
        <input
          type="checkbox"
          checked={locked}
          onChange={(e) => update({ locked: e.target.checked })}
          className="h-4 w-4 rounded border-slate-700 bg-slate-900"
        />
        🔒 {t("editor.lock")}
      </label>
      <label className="flex items-center gap-2 text-sm text-slate-200">
        <input
          type="checkbox"
          checked={printable}
          onChange={(e) => update({ printable: e.target.checked })}
          className="h-4 w-4 rounded border-slate-700 bg-slate-900"
        />
        🖨 {t("editor.includeInPdf")}
      </label>
    </div>
  );
}

function CommonProps({
  obj,
  update,
}: {
  obj: EditorObject;
  update: (p: Partial<EditorObject>) => void;
}) {
  return (
    <div className="grid grid-cols-2 gap-2">
      <NumberInput label="X (mm)" value={obj.x} onChange={(x) => update({ x })} />
      <NumberInput label="Y (mm)" value={obj.y} onChange={(y) => update({ y })} />
      <NumberInput
        label="↻ (°)"
        value={obj.rotation ?? 0}
        onChange={(rotation) => update({ rotation })}
      />
    </div>
  );
}

function TextProps({ obj, update }: { obj: TextObject; update: (p: Partial<TextObject>) => void }) {
  const { t } = useTranslation();
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const [pending, setPending] = useState<PendingFormat | null>(null);
  // First B/I/U/H on a plain object: convert it to rich, then re-apply the
  // command to the same selection inside the rich editor.
  const convertAndApply = (cmd: FormatCommand) => {
    const ta = textareaRef.current;
    const [start, end] = clampSelection(
      obj.text.length,
      ta?.selectionStart ?? 0,
      ta?.selectionEnd ?? obj.text.length,
    );
    update(convertToRich(obj));
    setPending({ cmd, start, end });
  };
  return (
    <div className="space-y-3 border-t border-slate-800 pt-3">
      <div>
        <label className="mb-1 block text-sm font-medium text-slate-200">
          {t("editor.textValue")}
        </label>
        {obj.rich ? (
          <RichTextField
            key={obj.id}
            value={obj.text}
            onChange={(text) => update({ text })}
            pending={pending}
            onPendingDone={() => setPending(null)}
          />
        ) : (
          <>
            <FormatToolbar active={NO_FORMAT} onCommand={convertAndApply} />
            <textarea
              ref={textareaRef}
              value={obj.text}
              rows={6}
              onChange={(e) => update({ text: e.target.value })}
              className="block w-full resize-y rounded-md border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-100 focus:outline-none focus:ring-2 focus:ring-indigo-400"
            />
          </>
        )}
        <label className="mt-2 flex cursor-pointer items-start gap-2 text-sm text-slate-200">
          <input
            type="checkbox"
            checked={obj.boldAllergens === true}
            onChange={(e) => update({ boldAllergens: e.target.checked })}
            className="mt-0.5 h-4 w-4 rounded border-slate-700 bg-slate-900 text-indigo-600"
          />
          <span>
            {t("editor.boldAllergens")}
            <span className="block text-xs text-slate-500">{t("editor.boldAllergensHint")}</span>
          </span>
        </label>
        <p className="mt-1 text-xs text-slate-500">
          {t("editor.dynamicHint", { interpolation: { prefix: "[[", suffix: "]]" } })}
        </p>
        <PlaceholderChips
          value={obj.text}
          rich={obj.rich === true}
          label={t("editor.dynamicFields")}
        />
      </div>
      <div className="grid grid-cols-2 gap-2">
        <NumberInput
          label={t("editor.fontSizeMm")}
          step={0.5}
          min={0.5}
          value={obj.fontSize}
          onChange={(fontSize) => update({ fontSize })}
        />
        <ColorInput
          label={t("editor.fill")}
          value={obj.fill}
          onChange={(fill) => update({ fill })}
        />
      </div>
      <Select
        label={t("editor.fontFamily")}
        value={obj.fontFamily}
        onChange={(e) => update({ fontFamily: e.target.value })}
      >
        <option value="Inter, sans-serif">Inter (sans)</option>
        <option value="Arial, sans-serif">Arial</option>
        <option value="Helvetica, sans-serif">Helvetica</option>
        <option value="Times New Roman, serif">Times New Roman</option>
        <option value="Georgia, serif">Georgia</option>
        <option value="Courier New, monospace">Courier New</option>
      </Select>
      {!obj.rich && (
        <div className="grid grid-cols-2 gap-2">
          <Select
            label={t("editor.bold")}
            value={obj.fontWeight ?? "normal"}
            onChange={(e) => update({ fontWeight: e.target.value as "normal" | "bold" })}
          >
            <option value="normal">{t("editor.normal")}</option>
            <option value="bold">{t("editor.boldYes")}</option>
          </Select>
          <Select
            label={t("editor.italic")}
            value={obj.fontStyle ?? "normal"}
            onChange={(e) => update({ fontStyle: e.target.value as "normal" | "italic" })}
          >
            <option value="normal">{t("editor.normal")}</option>
            <option value="italic">{t("editor.italicYes")}</option>
          </Select>
        </div>
      )}
      <Select
        label={t("editor.align")}
        value={obj.align ?? "left"}
        onChange={(e) => update({ align: e.target.value as "left" | "center" | "right" })}
      >
        <option value="left">{t("editor.alignLeft")}</option>
        <option value="center">{t("editor.alignCenter")}</option>
        <option value="right">{t("editor.alignRight")}</option>
      </Select>

      <TextBlockExtras obj={obj} update={update} />
    </div>
  );
}

function TextBlockExtras({
  obj,
  update,
}: {
  obj: TextObject;
  update: (p: Partial<TextObject>) => void;
}) {
  const { t } = useTranslation();
  // Block mode is implied by having both width and height. Width alone
  // also exists for legacy single-line wrap-at-width. Show width/height
  // controls on every text and the auto-fit controls only when both
  // dimensions are set.
  const hasWidth = typeof obj.width === "number" && obj.width > 0;
  const hasHeight = typeof obj.height === "number" && obj.height > 0;
  const isBlock = hasWidth && hasHeight;
  const autoFit = obj.autoFit === true;
  return (
    <div className="space-y-2 border-t border-slate-800 pt-3">
      <div className="grid grid-cols-2 gap-2">
        <NumberInput
          label={t("editor.widthMm")}
          step={0.5}
          min={1}
          value={obj.width ?? 0}
          onChange={(v) => update({ width: v > 0 ? v : undefined })}
        />
        <NumberInput
          label={t("editor.heightMm")}
          step={0.5}
          min={1}
          value={obj.height ?? 0}
          onChange={(v) => update({ height: v > 0 ? v : undefined })}
        />
      </div>

      {isBlock && (
        <>
          <label className="flex items-center gap-2 text-sm text-slate-200">
            <input
              type="checkbox"
              checked={autoFit}
              onChange={(e) => update({ autoFit: e.target.checked })}
              className="h-4 w-4 rounded border-slate-700 bg-slate-900"
            />
            {t("editor.autoFit")}
          </label>
          {autoFit && (
            <div className="grid grid-cols-2 gap-2">
              <NumberInput
                label={t("editor.minFontSizeMm")}
                step={0.5}
                min={0.5}
                value={obj.minFontSize ?? 2}
                onChange={(v) => update({ minFontSize: v })}
              />
              <NumberInput
                label={t("editor.maxFontSizeMm")}
                step={0.5}
                min={0.5}
                value={obj.maxFontSize ?? 8}
                onChange={(v) => update({ maxFontSize: v })}
              />
            </div>
          )}
          <p className="text-xs text-slate-500">{t("editor.overflowReportedAtRender")}</p>
        </>
      )}
    </div>
  );
}

function RectProps({ obj, update }: { obj: RectObject; update: (p: Partial<RectObject>) => void }) {
  const { t } = useTranslation();
  return (
    <div className="space-y-3 border-t border-slate-800 pt-3">
      <div className="grid grid-cols-2 gap-2">
        <NumberInput
          label={t("editor.widthMm")}
          step={0.5}
          min={0.1}
          value={obj.width}
          onChange={(width) => update({ width })}
        />
        <NumberInput
          label={t("editor.heightMm")}
          step={0.5}
          min={0.1}
          value={obj.height}
          onChange={(height) => update({ height })}
        />
        <ColorInput
          label={t("editor.fill")}
          value={obj.fill}
          onChange={(fill) => update({ fill })}
        />
        <ColorInput
          label={t("editor.stroke")}
          value={obj.stroke ?? "#000000"}
          onChange={(stroke) => update({ stroke })}
        />
        <NumberInput
          label={t("editor.strokeMm")}
          step={0.05}
          min={0}
          value={obj.strokeWidth ?? 0}
          onChange={(strokeWidth) => update({ strokeWidth })}
        />
      </div>
    </div>
  );
}

function LineProps({ obj, update }: { obj: LineObject; update: (p: Partial<LineObject>) => void }) {
  const { t } = useTranslation();
  // Edit relative endpoint coordinates (origin at the line's anchor)
  const [x1, y1, x2, y2] = obj.points;
  const setPoints = (next: number[]) => update({ points: next });
  return (
    <div className="space-y-3 border-t border-slate-800 pt-3">
      <div className="grid grid-cols-2 gap-2">
        <NumberInput label="X₁ (mm)" value={x1} onChange={(v) => setPoints([v, y1, x2, y2])} />
        <NumberInput label="Y₁ (mm)" value={y1} onChange={(v) => setPoints([x1, v, x2, y2])} />
        <NumberInput label="X₂ (mm)" value={x2} onChange={(v) => setPoints([x1, y1, v, y2])} />
        <NumberInput label="Y₂ (mm)" value={y2} onChange={(v) => setPoints([x1, y1, x2, v])} />
        <ColorInput
          label={t("editor.stroke")}
          value={obj.stroke}
          onChange={(stroke) => update({ stroke })}
        />
        <NumberInput
          label={t("editor.strokeMm")}
          step={0.05}
          min={0.05}
          value={obj.strokeWidth}
          onChange={(strokeWidth) => update({ strokeWidth })}
        />
      </div>
    </div>
  );
}

function ImageProps({
  obj,
  update,
}: {
  obj: ImageObject;
  update: (p: Partial<ImageObject>) => void;
}) {
  const { t } = useTranslation();
  return (
    <div className="space-y-3 border-t border-slate-800 pt-3">
      <div className="grid grid-cols-2 gap-2">
        <NumberInput
          label={t("editor.widthMm")}
          step={0.5}
          min={1}
          value={obj.width}
          onChange={(width) => update({ width })}
        />
        <NumberInput
          label={t("editor.heightMm")}
          step={0.5}
          min={1}
          value={obj.height}
          onChange={(height) => update({ height })}
        />
      </div>
      <p className="text-xs text-slate-500">asset #{obj.assetId}</p>
    </div>
  );
}

function BarcodeProps({
  obj,
  update,
}: {
  obj: BarcodeObject;
  update: (p: Partial<BarcodeObject>) => void;
}) {
  const { t } = useTranslation();
  return (
    <div className="space-y-3 border-t border-slate-800 pt-3">
      <Select
        label={t("editor.barcodeType")}
        value={obj.barcodeType}
        onChange={(e) => update({ barcodeType: e.target.value as BarcodeType })}
      >
        {BARCODE_TYPES.map((b) => (
          <option key={b.value} value={b.value}>
            {b.label}
          </option>
        ))}
      </Select>
      <div>
        <label className="mb-1 block text-sm font-medium text-slate-200">
          {t("editor.barcodeData")}
        </label>
        <textarea
          value={obj.data}
          rows={2}
          onChange={(e) => update({ data: e.target.value })}
          className="block w-full rounded-md border border-slate-700 bg-slate-900 px-3 py-2 font-mono text-sm text-slate-100 focus:outline-none focus:ring-2 focus:ring-indigo-400"
        />
        <p className="mt-1 text-xs text-slate-500">
          {t("editor.dynamicHint", { interpolation: { prefix: "[[", suffix: "]]" } })}
        </p>
        <PlaceholderChips value={obj.data} label={t("editor.dynamicFields")} />
      </div>
      <div className="grid grid-cols-2 gap-2">
        <NumberInput
          label={t("editor.widthMm")}
          step={0.5}
          min={5}
          value={obj.width}
          onChange={(width) => update({ width })}
        />
        <NumberInput
          label={t("editor.heightMm")}
          step={0.5}
          min={5}
          value={obj.height}
          onChange={(height) => update({ height })}
        />
      </div>
    </div>
  );
}

/** Pad/truncate the 2D cells array to rows × cols, preserving content. */
function resizeCells(cells: string[][], rows: number, cols: number): string[][] {
  return Array.from({ length: rows }, (_, r) =>
    Array.from({ length: cols }, (_, c) => cells[r]?.[c] ?? ""),
  );
}

function TableProps({
  obj,
  update,
}: {
  obj: TableObject;
  update: (p: Partial<TableObject>) => void;
}) {
  const { t } = useTranslation();
  const colWidths =
    obj.colWidths && obj.colWidths.length === obj.cols
      ? obj.colWidths
      : Array.from({ length: obj.cols }, () => obj.width / obj.cols);

  const setGrid = (rows: number, cols: number) => {
    rows = Math.max(1, Math.min(20, Math.round(rows)));
    cols = Math.max(1, Math.min(8, Math.round(cols)));
    const nextWidths = Array.from({ length: cols }, (_, c) => colWidths[c] ?? obj.width / obj.cols);
    update({
      rows,
      cols,
      cells: resizeCells(obj.cells, rows, cols),
      colWidths: nextWidths,
      width: nextWidths.reduce((a, b) => a + b, 0),
    });
  };

  const setColWidth = (index: number, value: number) => {
    const next = colWidths.map((w, i) => (i === index ? Math.max(1, value) : w));
    update({ colWidths: next, width: next.reduce((a, b) => a + b, 0) });
  };

  return (
    <div className="space-y-3 border-t border-slate-800 pt-3">
      <div className="grid grid-cols-2 gap-2">
        <NumberInput
          label={t("editor.tableRows")}
          step={1}
          min={1}
          value={obj.rows}
          onChange={(rows) => setGrid(rows, obj.cols)}
        />
        <NumberInput
          label={t("editor.tableCols")}
          step={1}
          min={1}
          value={obj.cols}
          onChange={(cols) => setGrid(obj.rows, cols)}
        />
      </div>

      <div className="space-y-1">
        <p className="text-sm font-medium text-slate-200">{t("editor.tableCells")}</p>
        <div className="space-y-1 overflow-x-auto">
          {obj.cells.slice(0, obj.rows).map((row, r) => (
            <div key={r} className="flex gap-1">
              {row.slice(0, obj.cols).map((cell, c) => (
                <input
                  key={c}
                  value={cell}
                  onChange={(e) => {
                    const cells = obj.cells.map((rr) => [...rr]);
                    cells[r][c] = e.target.value;
                    update({ cells });
                  }}
                  className={[
                    "w-full min-w-0 rounded border border-slate-700 bg-slate-900 px-1.5 py-1 text-xs text-slate-100",
                    obj.headerRow && r === 0 ? "font-bold" : "",
                  ].join(" ")}
                />
              ))}
            </div>
          ))}
        </div>
        <PlaceholderChips value={obj.cells.flat().join("\n")} label={t("editor.dynamicFields")} />
      </div>

      <div className="space-y-1">
        <p className="text-sm font-medium text-slate-200">{t("editor.tableColWidths")}</p>
        <div className="flex gap-1">
          {colWidths.map((w, i) => (
            <input
              key={i}
              type="number"
              step={0.5}
              min={1}
              value={Math.round(w * 100) / 100}
              onChange={(e) => {
                const n = Number(e.target.value);
                if (!Number.isNaN(n)) setColWidth(i, n);
              }}
              className="w-full min-w-0 rounded border border-slate-700 bg-slate-900 px-1.5 py-1 text-xs text-slate-100"
            />
          ))}
        </div>
      </div>

      <label className="flex cursor-pointer items-center gap-2 text-sm text-slate-200">
        <input
          type="checkbox"
          checked={obj.headerRow ?? false}
          onChange={(e) => update({ headerRow: e.target.checked })}
          className="h-4 w-4 rounded border-slate-700 bg-slate-900 text-indigo-600"
        />
        {t("editor.tableHeaderRow")}
      </label>

      <div className="grid grid-cols-2 gap-2">
        <NumberInput
          label={t("editor.heightMm")}
          step={0.5}
          min={2}
          value={obj.height}
          onChange={(height) => update({ height })}
        />
        <NumberInput
          label={t("editor.fontSizeMm")}
          step={0.25}
          min={1}
          value={obj.fontSize}
          onChange={(fontSize) => update({ fontSize })}
        />
        <ColorInput
          label={t("editor.fill")}
          value={obj.fill}
          onChange={(fill) => update({ fill })}
        />
        <ColorInput
          label={t("editor.stroke")}
          value={obj.stroke}
          onChange={(stroke) => update({ stroke })}
        />
        <NumberInput
          label={t("editor.strokeMm")}
          step={0.05}
          min={0}
          value={obj.strokeWidth}
          onChange={(strokeWidth) => update({ strokeWidth })}
        />
      </div>
    </div>
  );
}

function NumberInput({
  label,
  value,
  onChange,
  step = 0.5,
  min,
}: {
  label: string;
  value: number;
  onChange: (v: number) => void;
  step?: number;
  min?: number;
}) {
  return (
    <Input
      label={label}
      type="number"
      step={step}
      min={min}
      value={Number.isFinite(value) ? Math.round(value * 100) / 100 : 0}
      onChange={(e) => {
        const n = Number(e.target.value);
        if (!Number.isNaN(n)) onChange(n);
      }}
    />
  );
}

function ColorInput({
  label,
  value,
  onChange,
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
}) {
  return (
    <div className="space-y-1">
      <label className="block text-sm font-medium text-slate-200">{label}</label>
      <input
        type="color"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="h-9 w-full cursor-pointer rounded-md border border-slate-700 bg-slate-900"
      />
    </div>
  );
}
