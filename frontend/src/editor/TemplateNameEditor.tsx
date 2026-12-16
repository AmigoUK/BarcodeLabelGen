import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useUpdateTemplate } from "../hooks/useTemplates";
import { TEMPLATE_NAME_MAX, normalizeTemplateName } from "../lib/templateName";

type Props = { templateId: number; name: string };

/**
 * Template title in the editor toolbar. Click (or Enter/F2 when focused)
 * switches to an input; Enter or blur saves, Escape cancels. Only the name
 * is sent — the canvas and its unsaved changes are untouched.
 */
export function TemplateNameEditor({ templateId, name }: Props) {
  const { t } = useTranslation();
  const update = useUpdateTemplate();
  const [draft, setDraft] = useState<string | null>(null);

  const save = () => {
    if (draft === null) return;
    const next = normalizeTemplateName(draft);
    setDraft(null);
    if (next === null || next === name) return;
    update.mutate({ id: templateId, patch: { name: next } });
  };

  if (draft !== null) {
    const invalid = normalizeTemplateName(draft) === null;
    return (
      <input
        autoFocus
        value={draft}
        maxLength={TEMPLATE_NAME_MAX + 50}
        aria-label={t("templates.name")}
        aria-invalid={invalid}
        onChange={(e) => setDraft(e.target.value)}
        onFocus={(e) => e.target.select()}
        onBlur={save}
        onKeyDown={(e) => {
          // Keep editor shortcuts (Delete, Ctrl+Z, arrows…) out of the input.
          e.stopPropagation();
          if (e.key === "Enter") save();
          else if (e.key === "Escape") setDraft(null);
        }}
        className={`w-64 rounded border bg-slate-900 px-2 py-0.5 text-sm font-semibold text-slate-100 focus:outline-none focus:ring-2 ${
          invalid ? "border-rose-500 focus:ring-rose-500" : "border-slate-700 focus:ring-indigo-400"
        }`}
      />
    );
  }

  return (
    <button
      type="button"
      onClick={() => setDraft(name)}
      title={t("editor.renameHint")}
      className="group flex max-w-xs items-center gap-1.5 rounded px-1 text-left text-sm font-semibold text-slate-100 hover:bg-slate-800"
    >
      <span className="truncate">
        {update.isPending ? (update.variables?.patch.name ?? name) : name}
      </span>
      <span aria-hidden className="text-xs text-slate-500 opacity-0 group-hover:opacity-100">
        ✎
      </span>
      {update.isError && (
        <span className="text-xs font-normal text-rose-400">{t("editor.renameFailed")}</span>
      )}
    </button>
  );
}
