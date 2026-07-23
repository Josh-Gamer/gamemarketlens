import {
  isResultDecisionDisposition,
  isResultDecisionNoteValid,
  type ResultDecisionTriageState
} from "./resultDecisionTriage";
import { groupResultShortlist } from "./resultShortlist";
import { parseStructuredResultReview } from "./resultReview";
import type {
  DecisionContinuityCaptureRequest,
  DecisionContinuityTriageItem,
  JsonObject
} from "./types";

export type DecisionContinuityCaptureResult =
  | { status: "available"; capture: DecisionContinuityCaptureRequest }
  | { status: "unavailable" };

export function hasInvalidUtf16Sequence(value: string): boolean {
  for (let index = 0; index < value.length; index += 1) {
    const unit = value.charCodeAt(index);
    if (unit >= 0xd800 && unit <= 0xdbff) {
      const next = value.charCodeAt(index + 1);
      if (!(next >= 0xdc00 && next <= 0xdfff)) return true;
      index += 1;
    } else if (unit >= 0xdc00 && unit <= 0xdfff) {
      return true;
    }
  }
  return false;
}

export function captureDecisionContinuity(
  jsonExport: JsonObject,
  triageState: ResultDecisionTriageState
): DecisionContinuityCaptureResult {
  const parsed = parseStructuredResultReview(jsonExport);
  if (parsed.status !== "available" || triageState.shortlistSelection.size === 0 ||
      triageState.decisionByKey.size !== triageState.shortlistSelection.size) {
    return { status: "unavailable" };
  }
  const groups = groupResultShortlist(parsed.review, triageState.shortlistSelection);
  const shortlisted = groups.flatMap((group) => group.items);
  if (shortlisted.length !== triageState.shortlistSelection.size) {
    return { status: "unavailable" };
  }
  const triageItems: DecisionContinuityTriageItem[] = [];
  for (const item of shortlisted) {
    const decision = triageState.decisionByKey.get(item.key);
    if (!decision || !isResultDecisionDisposition(decision.disposition) ||
        !isResultDecisionNoteValid(decision.note) || hasInvalidUtf16Sequence(decision.note)) {
      return { status: "unavailable" };
    }
    triageItems.push({
      item_key: item.key,
      disposition: decision.disposition,
      note: decision.note
    });
  }
  return {
    status: "available",
    capture: {
      json_export: jsonExport,
      triage_items: triageItems
    }
  };
}
