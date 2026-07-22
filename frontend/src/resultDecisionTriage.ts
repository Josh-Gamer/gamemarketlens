import type { StructuredResultReviewModel } from "./resultReview";
import {
  groupResultShortlist,
  isResultShortlistKey,
  type ResultShortlistGroup,
  type ResultShortlistItem,
  type ResultShortlistKey
} from "./resultShortlist";

export const RESULT_DECISION_DISPOSITIONS = [
  "not_assessed",
  "advance",
  "hold",
  "no_current_follow_up"
] as const;

export type ResultDecisionDisposition = (typeof RESULT_DECISION_DISPOSITIONS)[number];

export const RESULT_DECISION_DISPOSITION_LABELS: Record<ResultDecisionDisposition, string> = {
  not_assessed: "Not assessed",
  advance: "Advance for follow-up",
  hold: "Hold for later review",
  no_current_follow_up: "No current follow-up"
};

export const RESULT_DECISION_NOTE_MAX_LENGTH = 500;

export interface ResultDecisionDraft {
  disposition: ResultDecisionDisposition;
  note: string;
}

export interface ResultDecisionTriageState {
  shortlistSelection: ReadonlySet<ResultShortlistKey>;
  decisionByKey: ReadonlyMap<ResultShortlistKey, ResultDecisionDraft>;
}

export interface ResultDecisionTriageItem extends ResultShortlistItem {
  decision: ResultDecisionDraft;
}

export interface ResultDecisionTriageGroup extends Omit<ResultShortlistGroup, "items"> {
  items: ResultDecisionTriageItem[];
}

export interface ResultDecisionTriageSummary {
  selected: number;
  assessed: number;
  notAssessed: number;
}

const DEFAULT_DECISION_DRAFT: Readonly<ResultDecisionDraft> = {
  disposition: "not_assessed",
  note: ""
};

export function createEmptyResultDecisionTriageState(): ResultDecisionTriageState {
  return {
    shortlistSelection: new Set<ResultShortlistKey>(),
    decisionByKey: new Map<ResultShortlistKey, ResultDecisionDraft>()
  };
}

export function isResultDecisionDisposition(value: string): value is ResultDecisionDisposition {
  return RESULT_DECISION_DISPOSITIONS.includes(value as ResultDecisionDisposition);
}

export function setResultDecisionTriageSelection(
  state: ResultDecisionTriageState,
  key: string,
  selected: boolean
): ResultDecisionTriageState {
  if (!isResultShortlistKey(key)) return state;
  const isSelected = state.shortlistSelection.has(key);
  const hasDecision = state.decisionByKey.has(key);
  if (selected && isSelected && hasDecision) return state;
  if (!selected && !isSelected && !hasDecision) return state;

  const shortlistSelection = new Set(state.shortlistSelection);
  const decisionByKey = new Map(state.decisionByKey);
  if (selected) {
    shortlistSelection.add(key);
    decisionByKey.set(key, { ...DEFAULT_DECISION_DRAFT });
  } else {
    shortlistSelection.delete(key);
    decisionByKey.delete(key);
  }
  return { shortlistSelection, decisionByKey };
}

export function clearResultDecisionTriage(
  state: ResultDecisionTriageState
): ResultDecisionTriageState {
  return state.shortlistSelection.size === 0 && state.decisionByKey.size === 0
    ? state
    : createEmptyResultDecisionTriageState();
}

export function setResultDecisionDisposition(
  state: ResultDecisionTriageState,
  key: string,
  disposition: string
): ResultDecisionTriageState {
  if (!isResultShortlistKey(key) || !isResultDecisionDisposition(disposition)) return state;
  const current = state.decisionByKey.get(key);
  if (!state.shortlistSelection.has(key) || !current || current.disposition === disposition) return state;
  const decisionByKey = new Map(state.decisionByKey);
  decisionByKey.set(key, { ...current, disposition });
  return { shortlistSelection: state.shortlistSelection, decisionByKey };
}

export function isResultDecisionNoteValid(note: string): boolean {
  return note.length <= RESULT_DECISION_NOTE_MAX_LENGTH;
}

export function setResultDecisionNote(
  state: ResultDecisionTriageState,
  key: string,
  note: string
): ResultDecisionTriageState {
  if (!isResultShortlistKey(key) || !isResultDecisionNoteValid(note)) return state;
  const current = state.decisionByKey.get(key);
  if (!state.shortlistSelection.has(key) || !current || current.note === note) return state;
  const decisionByKey = new Map(state.decisionByKey);
  decisionByKey.set(key, { ...current, note });
  return { shortlistSelection: state.shortlistSelection, decisionByKey };
}

export function hasMeaningfulResultDecisionNote(note: string): boolean {
  return note.trim().length > 0;
}

export function hasMeaningfulResultDecision(draft: ResultDecisionDraft): boolean {
  return draft.disposition !== "not_assessed" || hasMeaningfulResultDecisionNote(draft.note);
}

export function groupResultDecisionTriage(
  review: StructuredResultReviewModel,
  state: ResultDecisionTriageState
): ResultDecisionTriageGroup[] {
  return groupResultShortlist(review, state.shortlistSelection).map((group) => ({
    ...group,
    items: group.items.map((item) => ({
      ...item,
      decision: state.decisionByKey.get(item.key) ?? { ...DEFAULT_DECISION_DRAFT }
    }))
  }));
}

export function summarizeResultDecisionTriage(
  review: StructuredResultReviewModel,
  state: ResultDecisionTriageState
): ResultDecisionTriageSummary {
  const items = groupResultDecisionTriage(review, state).flatMap((group) => group.items);
  const assessed = items.filter((item) => item.decision.disposition !== "not_assessed").length;
  return {
    selected: items.length,
    assessed,
    notAssessed: items.length - assessed
  };
}
