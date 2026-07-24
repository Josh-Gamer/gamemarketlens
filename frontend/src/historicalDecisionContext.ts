import type {
  DecisionContinuityTriageItem,
  SavedCompetitorEvidence,
  SavedDecisionFinding,
  SavedDecisionRecommendation,
  SavedFeedbackEvidence
} from "./types";

export const HISTORICAL_DISPOSITION_LABELS = {
  not_assessed: "Not assessed",
  advance: "Advance for follow-up",
  hold: "Hold for later review",
  no_current_follow_up: "No current follow-up"
} as const;

export interface HistoricalDecisionCard {
  item: SavedDecisionFinding | SavedDecisionRecommendation;
  decision: DecisionContinuityTriageItem;
}

export type HistoricalEvidenceCard =
  | { family: "competitor"; evidence: SavedCompetitorEvidence }
  | { family: "feedback"; evidence: SavedFeedbackEvidence };

export function normalizeHistoricalQuery(query: string): string {
  return query.trim().toLowerCase();
}

export function buildHistoricalDecisionCards(
  opportunities: readonly SavedDecisionFinding[],
  risks: readonly SavedDecisionFinding[],
  recommendations: readonly SavedDecisionRecommendation[],
  decisions: readonly DecisionContinuityTriageItem[]
): HistoricalDecisionCard[] {
  const decisionByKey = new Map(decisions.map((decision) => [decision.item_key, decision]));
  return [...opportunities, ...risks, ...recommendations].map((item) => ({
    item,
    decision: decisionByKey.get(item.item_key)!
  }));
}

export function buildHistoricalEvidenceCards(
  competitors: readonly SavedCompetitorEvidence[],
  feedback: readonly SavedFeedbackEvidence[]
): HistoricalEvidenceCard[] {
  return [
    ...competitors.map((evidence) => ({ family: "competitor" as const, evidence })),
    ...feedback.map((evidence) => ({ family: "feedback" as const, evidence }))
  ];
}

function decisionSearchableText(card: HistoricalDecisionCard): string {
  const { decision, item } = card;
  const common = [
    item.title,
    item.family,
    HISTORICAL_DISPOSITION_LABELS[decision.disposition],
    decision.note
  ];
  const specific = item.family === "recommendation"
    ? [
        item.recommendation_type,
        item.rationale,
        item.caveat,
        ...item.derived_from,
        ...item.supporting_evidence_ids
      ]
    : [item.analysis, ...item.evidence_ids];
  return [...common, ...specific].join("\n").toLowerCase();
}

function evidenceSearchableText(card: HistoricalEvidenceCard): string {
  const fields = card.family === "competitor"
    ? [
        card.evidence.evidence_id,
        card.evidence.name,
        card.evidence.genre,
        ...card.evidence.platforms,
        card.evidence.positioning,
        ...card.evidence.differentiators,
        card.evidence.source_label,
        card.evidence.source_type,
        card.evidence.source_url
      ]
    : [
        card.evidence.evidence_id,
        card.evidence.text,
        card.evidence.source_label,
        card.evidence.source_type,
        card.evidence.source_url
      ];
  return fields.filter((value): value is string => value !== null).join("\n").toLowerCase();
}

export function filterHistoricalDecisionCards(
  cards: readonly HistoricalDecisionCard[],
  query: string
): HistoricalDecisionCard[] {
  const normalizedQuery = normalizeHistoricalQuery(query);
  return normalizedQuery === ""
    ? [...cards]
    : cards.filter((card) => decisionSearchableText(card).includes(normalizedQuery));
}

export function filterHistoricalEvidenceCards(
  cards: readonly HistoricalEvidenceCard[],
  query: string
): HistoricalEvidenceCard[] {
  const normalizedQuery = normalizeHistoricalQuery(query);
  return normalizedQuery === ""
    ? [...cards]
    : cards.filter((card) => evidenceSearchableText(card).includes(normalizedQuery));
}
