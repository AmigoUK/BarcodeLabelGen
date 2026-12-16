import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Button } from "../../components/ui/Button";
import {
  type EmphasisTerm,
  useEmphasisTerms,
  useReplaceEmphasisTerms,
  useRestoreEmphasisDefaults,
} from "../../hooks/useEmphasisTerms";
import { ApiError } from "../../lib/api";

type Row = { key: string; label: string; forms: string[]; is_allergen: boolean };

let keySeq = 0;
const toRows = (terms: EmphasisTerm[]): Row[] =>
  terms.map((t) => ({
    key: `r${++keySeq}`,
    label: t.label,
    forms: [...t.forms],
    is_allergen: t.is_allergen,
  }));

function FormChips({ row, onChange }: { row: Row; onChange: (forms: string[]) => void }) {
  const { t } = useTranslation();
  const [draft, setDraft] = useState("");
  const add = () => {
    const parts = draft
      .split(",")
      .map((p) => p.trim().toLowerCase().replace(/\s+/g, " "))
      .filter((p) => p && !row.forms.includes(p));
    if (parts.length) onChange([...row.forms, ...parts]);
    setDraft("");
  };
  return (
    <div className="flex flex-wrap items-center gap-1.5">
      {row.forms.map((f) => (
        <span
          key={f}
          className="inline-flex items-center gap-1 rounded-full border border-slate-700 bg-slate-800 px-2 py-0.5 text-xs text-slate-200"
        >
          {f}
          <button
            type="button"
            onClick={() => onChange(row.forms.filter((x) => x !== f))}
            className="text-slate-500 hover:text-rose-400"
            aria-label={t("admin.allergens.removeForm", { form: f })}
          >
            ×
          </button>
        </span>
      ))}
      <input
        value={draft}
        onChange={(e) => setDraft(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter" || e.key === ",") {
            e.preventDefault();
            add();
          }
        }}
        onBlur={add}
        placeholder={t("admin.allergens.addForm")}
        aria-label={t("admin.allergens.addFormFor", { label: row.label || "—" })}
        className="w-40 rounded border border-slate-700 bg-slate-900 px-2 py-0.5 text-xs text-slate-100 focus:outline-none focus:ring-2 focus:ring-indigo-400"
      />
    </div>
  );
}

export function AllergensPage() {
  const { t } = useTranslation();
  const terms = useEmphasisTerms();
  const save = useReplaceEmphasisTerms();
  const restore = useRestoreEmphasisDefaults();
  const [rows, setRows] = useState<Row[] | null>(null);
  const [dirty, setDirty] = useState(false);

  useEffect(() => {
    if (terms.data && (!dirty || rows === null)) setRows(toRows(terms.data));
    // eslint-disable-next-line react-hooks/exhaustive-deps -- reset only from server data
  }, [terms.data]);

  const patch = (key: string, p: Partial<Row>) => {
    setRows((rs) => rs?.map((r) => (r.key === key ? { ...r, ...p } : r)) ?? null);
    setDirty(true);
  };
  const remove = (key: string) => {
    setRows((rs) => rs?.filter((r) => r.key !== key) ?? null);
    setDirty(true);
  };
  const addRow = (isAllergen: boolean) => {
    setRows((rs) => [
      ...(rs ?? []),
      { key: `r${++keySeq}`, label: "", forms: [], is_allergen: isAllergen },
    ]);
    setDirty(true);
  };

  const error = save.error ?? restore.error;
  const errorText =
    error instanceof ApiError
      ? `${t("admin.allergens.saveFailed")} (${error.code})`
      : error
        ? t("admin.allergens.saveFailed")
        : null;

  const section = (isAllergen: boolean) => {
    const list = (rows ?? []).filter((r) => r.is_allergen === isAllergen);
    return (
      <section className="space-y-2">
        <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-400">
          {isAllergen ? t("admin.allergens.groupAllergens") : t("admin.allergens.groupOther")}
        </h2>
        {list.map((row) => (
          <div
            key={row.key}
            className="grid grid-cols-[12rem_1fr_auto] items-start gap-3 rounded-lg border border-slate-800 bg-slate-900/50 p-3"
          >
            <div className="space-y-1.5">
              <input
                value={row.label}
                onChange={(e) => patch(row.key, { label: e.target.value })}
                maxLength={60}
                aria-label={t("admin.allergens.label")}
                placeholder={t("admin.allergens.label")}
                className={`w-full rounded border bg-slate-900 px-2 py-1 text-sm font-semibold text-slate-100 focus:outline-none focus:ring-2 focus:ring-indigo-400 ${
                  row.label.trim() ? "border-slate-700" : "border-rose-500"
                }`}
              />
              <label className="flex cursor-pointer items-center gap-1.5 text-xs text-slate-400">
                <input
                  type="checkbox"
                  checked={row.is_allergen}
                  onChange={(e) => patch(row.key, { is_allergen: e.target.checked })}
                  className="h-3.5 w-3.5 rounded border-slate-700 bg-slate-900 text-indigo-600"
                />
                {t("admin.allergens.isAllergen")}
              </label>
            </div>
            <FormChips row={row} onChange={(forms) => patch(row.key, { forms })} />
            <button
              type="button"
              onClick={() => remove(row.key)}
              className="rounded px-2 py-1 text-sm text-rose-400 hover:bg-rose-950/50"
              aria-label={t("admin.allergens.deleteRow", { label: row.label || "—" })}
            >
              ✕
            </button>
          </div>
        ))}
        <Button variant="secondary" onClick={() => addRow(isAllergen)}>
          + {t("admin.allergens.addRow")}
        </Button>
      </section>
    );
  };

  const invalid = (rows ?? []).some((r) => !r.label.trim()) || (rows ?? []).length === 0;

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">{t("admin.allergens.title")}</h1>
          <p className="mt-1 max-w-2xl text-sm text-slate-400">{t("admin.allergens.intro")}</p>
        </div>
        <div className="flex items-center gap-2">
          {dirty && <span className="text-xs text-amber-300">{t("editor.unsaved")}</span>}
          <Button
            variant="secondary"
            disabled={restore.isPending}
            onClick={() => {
              if (confirm(t("admin.allergens.confirmRestore"))) {
                restore.mutate(undefined, {
                  onSuccess: (data) => {
                    setRows(toRows(data));
                    setDirty(false);
                  },
                });
              }
            }}
          >
            {t("admin.allergens.restore")}
          </Button>
          <Button
            disabled={!dirty || invalid || save.isPending}
            onClick={() =>
              save.mutate(
                (rows ?? []).map(({ label, forms, is_allergen }) => ({
                  label,
                  forms,
                  is_allergen,
                })),
                {
                  onSuccess: (data) => {
                    setRows(toRows(data));
                    setDirty(false);
                  },
                },
              )
            }
          >
            {t("common.save")}
          </Button>
        </div>
      </header>
      {errorText && <p className="text-sm text-rose-400">{errorText}</p>}
      {terms.isLoading && <p className="text-sm text-slate-500">…</p>}
      {rows && (
        <>
          {section(true)}
          {section(false)}
        </>
      )}
    </div>
  );
}
