import { useQuery } from "@tanstack/react-query";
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
