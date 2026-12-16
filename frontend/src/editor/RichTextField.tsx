import { useCallback, useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { parse, serialize } from "../lib/richText";
import { domToLines, linesToHtml, selectPlainRange } from "./richDom";

export type FormatCommand = "bold" | "italic" | "underline" | "heading";
export type PendingFormat = { cmd: FormatCommand; start: number; end: number };
type Active = Record<FormatCommand, boolean>;

const NONE: Active = { bold: false, italic: false, underline: false, heading: false };
const DEBOUNCE_MS = 300;

export function FormatToolbar({
  active,
  onCommand,
}: {
  active: Active;
  onCommand: (cmd: FormatCommand) => void;
}) {
  const { t } = useTranslation();
  const buttons: { cmd: FormatCommand; label: string; title: string; cls: string }[] = [
    { cmd: "bold", label: "B", title: `${t("editor.fmtBold")} (Ctrl+B)`, cls: "font-bold" },
    { cmd: "italic", label: "I", title: `${t("editor.fmtItalic")} (Ctrl+I)`, cls: "italic" },
    {
      cmd: "underline",
      label: "U",
      title: `${t("editor.fmtUnderline")} (Ctrl+U)`,
      cls: "underline",
    },
    { cmd: "heading", label: "H", title: t("editor.fmtHeading"), cls: "font-bold" },
  ];
  return (
    <div className="mb-1 flex gap-1" role="toolbar" aria-label={t("editor.fmtToolbar")}>
      {buttons.map((b) => (
        <button
          key={b.cmd}
          type="button"
          title={b.title}
          aria-label={b.title}
          aria-pressed={active[b.cmd]}
          // mousedown + preventDefault keeps the text selection in the editor.
          onMouseDown={(e) => {
            e.preventDefault();
            onCommand(b.cmd);
          }}
          className={`h-7 w-7 rounded border text-sm ${b.cls} ${
            active[b.cmd]
              ? "border-indigo-400 bg-indigo-600 text-white"
              : "border-slate-700 bg-slate-900 text-slate-200 hover:bg-slate-800"
          }`}
        >
          {b.label}
        </button>
      ))}
    </div>
  );
}

/** Top-level line block that contains `node` (a direct child of root). */
function lineBlockOf(root: HTMLElement, node: Node | null): HTMLElement | null {
  let n: Node | null = node;
  while (n && n.parentNode !== root) n = n.parentNode;
  return n instanceof HTMLElement ? n : null;
}

type Props = {
  value: string;
  onChange: (markup: string) => void;
  pending: PendingFormat | null;
  onPendingDone: () => void;
};

/**
 * WYSIWYG editor for rich text markup: contenteditable + B/I/U/H. The value
 * in and out is canonical markup; the DOM is only rewritten from `value`
 * while the field is not focused (so typing never jumps the caret).
 */
export function RichTextField({ value, onChange, pending, onPendingDone }: Props) {
  const { t } = useTranslation();
  const rootRef = useRef<HTMLDivElement>(null);
  const timer = useRef<number | null>(null);
  const flushRef = useRef<() => void>(() => {});
  const [active, setActive] = useState<Active>(NONE);

  const commit = useCallback(() => {
    const root = rootRef.current;
    if (!root) return;
    const markup = serialize(domToLines(root));
    if (markup !== value) onChange(markup);
  }, [value, onChange]);

  const scheduleCommit = () => {
    if (timer.current !== null) window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => {
      timer.current = null;
      commit();
    }, DEBOUNCE_MS);
  };
  flushRef.current = () => {
    if (timer.current !== null) {
      window.clearTimeout(timer.current);
      timer.current = null;
      commit();
    }
  };
  // Flush a pending edit when the field goes away (selection change etc.).
  useEffect(() => () => flushRef.current(), []);

  // innerHTML below only ever receives linesToHtml() output: every text run
  // is escaped and the only tags are our own <div>/<b>/<i>/<u>/<br>.

  // Sync DOM from value when not editing (mount, undo/redo, conversion).
  useEffect(() => {
    const root = rootRef.current;
    if (!root || document.activeElement === root) return;
    if (root.childNodes.length === 0 || serialize(domToLines(root)) !== value) {
      root.innerHTML = linesToHtml(parse(value));
    }
  }, [value]);

  const refreshActive = useCallback(() => {
    const root = rootRef.current;
    const sel = window.getSelection();
    if (!root || !sel || sel.rangeCount === 0 || !root.contains(sel.anchorNode)) return;
    setActive({
      bold: document.queryCommandState("bold"),
      italic: document.queryCommandState("italic"),
      underline: document.queryCommandState("underline"),
      heading: lineBlockOf(root, sel.anchorNode)?.dataset.h === "1",
    });
  }, []);

  useEffect(() => {
    document.addEventListener("selectionchange", refreshActive);
    return () => document.removeEventListener("selectionchange", refreshActive);
  }, [refreshActive]);

  const toggleHeading = () => {
    const root = rootRef.current;
    const sel = window.getSelection();
    if (!root || !sel || sel.rangeCount === 0) return;
    const range = sel.getRangeAt(0);
    const first = lineBlockOf(root, range.startContainer);
    const last = lineBlockOf(root, range.endContainer) ?? first;
    if (!first || !last) return;
    const blocks: HTMLElement[] = [];
    for (let n: Element | null = first; n; n = n.nextElementSibling) {
      blocks.push(n as HTMLElement);
      if (n === last) break;
    }
    const allHeading = blocks.every((b) => b.dataset.h === "1");
    for (const b of blocks) {
      if (allHeading) delete b.dataset.h;
      else b.dataset.h = "1";
    }
  };

  const exec = (cmd: FormatCommand) => {
    const root = rootRef.current;
    if (!root) return;
    if (document.activeElement !== root) root.focus();
    if (cmd === "heading") toggleHeading();
    else {
      document.execCommand("styleWithCSS", false, "false");
      document.execCommand(cmd);
    }
    if (timer.current !== null) window.clearTimeout(timer.current);
    timer.current = null;
    commit();
    refreshActive();
  };

  // A format click on a plain textarea converted the object; re-apply it
  // to the same character range here, once.
  useEffect(() => {
    const root = rootRef.current;
    if (!pending || !root) return;
    root.innerHTML = linesToHtml(parse(value));
    root.focus();
    selectPlainRange(root, pending.start, pending.end);
    exec(pending.cmd);
    onPendingDone();
    // eslint-disable-next-line react-hooks/exhaustive-deps -- run once per pending request
  }, [pending]);

  return (
    <div>
      <FormatToolbar active={active} onCommand={exec} />
      <div
        ref={rootRef}
        contentEditable
        suppressContentEditableWarning
        role="textbox"
        aria-multiline="true"
        aria-label={t("editor.textValue")}
        onFocus={() => document.execCommand("defaultParagraphSeparator", false, "div")}
        onInput={scheduleCommit}
        onBlur={() => flushRef.current()}
        onKeyDown={(e) => {
          const mod = e.ctrlKey || e.metaKey;
          const key = e.key.toLowerCase();
          if (mod && (key === "b" || key === "i" || key === "u")) {
            e.preventDefault();
            exec(key === "b" ? "bold" : key === "i" ? "italic" : "underline");
          }
        }}
        onPaste={(e) => {
          e.preventDefault();
          document.execCommand("insertText", false, e.clipboardData.getData("text/plain"));
        }}
        className="block min-h-[9.5rem] w-full resize-y overflow-auto whitespace-pre-wrap break-words rounded-md border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-100 focus:outline-none focus:ring-2 focus:ring-indigo-400 [&_div[data-h='1']]:text-[1.4em] [&_div[data-h='1']]:font-bold"
      />
    </div>
  );
}
