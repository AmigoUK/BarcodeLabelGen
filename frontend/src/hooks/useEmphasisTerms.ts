import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../lib/api";

export type EmphasisTerm = { id: number; label: string; forms: string[]; is_allergen: boolean };

export const EMPHASIS_TERMS_KEY = ["emphasis-terms"] as const;

export function useEmphasisTerms() {
  return useQuery({
    queryKey: EMPHASIS_TERMS_KEY,
    queryFn: () => api<{ terms: EmphasisTerm[] }>("/api/emphasis-terms").then((r) => r.terms),
    staleTime: 5 * 60 * 1000,
  });
}

/** Every form of every term, for compileTerms(). */
export function useEmphasisForms(): string[] {
  const { data } = useEmphasisTerms();
  return data ? data.flatMap((t) => t.forms) : [];
}

export type EmphasisTermInput = Pick<EmphasisTerm, "label" | "forms" | "is_allergen">;

export function useReplaceEmphasisTerms() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (terms: EmphasisTermInput[]) =>
      api<{ terms: EmphasisTerm[] }>("/api/admin/emphasis-terms", {
        method: "PUT",
        body: JSON.stringify({ terms }),
      }).then((r) => r.terms),
    onSuccess: (terms) => qc.setQueryData(EMPHASIS_TERMS_KEY, terms),
  });
}

export function useRestoreEmphasisDefaults() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () =>
      api<{ terms: EmphasisTerm[] }>("/api/admin/emphasis-terms/restore-defaults", {
        method: "POST",
      }).then((r) => r.terms),
    onSuccess: (terms) => qc.setQueryData(EMPHASIS_TERMS_KEY, terms),
  });
}
