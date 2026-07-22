import type { StructuredResultReviewModel } from "./resultReview";

export const RESULT_SHORTLIST_FAMILIES = [
  "opportunity",
  "risk",
  "recommendation"
] as const;

export type ResultShortlistFamily = (typeof RESULT_SHORTLIST_FAMILIES)[number];
export type ResultShortlistKey = `${ResultShortlistFamily}:${number}`;

export interface ResultShortlistItem {
  key: ResultShortlistKey;
  family: ResultShortlistFamily;
  index: number;
  title: string;
}

export interface ResultShortlistGroup {
  family: ResultShortlistFamily;
  label: string;
  items: ResultShortlistItem[];
}

const FAMILY_LABELS: Record<ResultShortlistFamily, string> = {
  opportunity: "Opportunities",
  risk: "Risks",
  recommendation: "Recommendation candidates"
};

export function createResultShortlistKey(
  family: ResultShortlistFamily,
  index: number
): ResultShortlistKey | null {
  if (!RESULT_SHORTLIST_FAMILIES.includes(family) || !Number.isSafeInteger(index) || index < 0) {
    return null;
  }
  return `${family}:${index}`;
}

export function isResultShortlistKey(value: string): value is ResultShortlistKey {
  const separator = value.indexOf(":");
  if (separator <= 0 || separator !== value.lastIndexOf(":")) return false;
  const family = value.slice(0, separator) as ResultShortlistFamily;
  const rawIndex = value.slice(separator + 1);
  if (!/^(0|[1-9][0-9]*)$/.test(rawIndex)) return false;
  return createResultShortlistKey(family, Number(rawIndex)) === value;
}

export function setResultShortlistSelection(
  selection: ReadonlySet<ResultShortlistKey>,
  key: string,
  selected: boolean
): ReadonlySet<ResultShortlistKey> {
  if (!isResultShortlistKey(key) || selection.has(key) === selected) return selection;
  const next = new Set(selection);
  if (selected) next.add(key);
  else next.delete(key);
  return next;
}

export function clearResultShortlistSelection(
  selection: ReadonlySet<ResultShortlistKey>
): ReadonlySet<ResultShortlistKey> {
  return selection.size === 0 ? selection : new Set<ResultShortlistKey>();
}

export function groupResultShortlist(
  review: StructuredResultReviewModel,
  selection: ReadonlySet<ResultShortlistKey>
): ResultShortlistGroup[] {
  const sources = {
    opportunity: review.opportunities,
    risk: review.risks,
    recommendation: review.recommendationCandidates
  } as const;
  return RESULT_SHORTLIST_FAMILIES.map((family) => ({
    family,
    label: FAMILY_LABELS[family],
    items: sources[family].flatMap((item, index) => {
      const key = createResultShortlistKey(family, index);
      return key && selection.has(key) ? [{ key, family, index, title: item.title }] : [];
    })
  }));
}
