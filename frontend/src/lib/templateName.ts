/** Mirrors the backend's `name: str = Field(min_length=1, max_length=200)`. */
export const TEMPLATE_NAME_MAX = 200;

/** Trim and collapse whitespace; `null` when the result is empty or too long. */
export function normalizeTemplateName(raw: string): string | null {
  const name = raw.replace(/\s+/g, " ").trim();
  if (name.length === 0 || name.length > TEMPLATE_NAME_MAX) return null;
  return name;
}
