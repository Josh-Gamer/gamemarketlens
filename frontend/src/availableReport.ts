import {
  isSelectedIgdbAutomaticResearchReportRunData,
  isSelectedIgdbWikidataAutomaticResearchReportRunData,
  isSelectedWikidataAutomaticResearchReportRunData,
  type SelectedAutomaticReportResearchObject,
  type SelectedIgdbWikidataAutomaticReportResearchObject,
  type SelectedWikidataAutomaticReportResearchObject
} from "./automaticResearchReport";
import { isItadPriceSnapshotRunData } from "./itadPriceSnapshot";
import { isOpenCriticRunData } from "./opencriticEvidence";
import type { ProfileReport } from "./reportWorkflow";

export type AvailableReportSelection =
  | { kind: "igdb"; value: SelectedAutomaticReportResearchObject }
  | { kind: "combined"; value: SelectedIgdbWikidataAutomaticReportResearchObject }
  | { kind: "wikidata"; value: SelectedWikidataAutomaticReportResearchObject };

export function availableReportBody(selection: AvailableReportSelection) {
  const selected = selection.value;
  if (selection.kind === "igdb") {
    const s = selection.value;
    return { selection: { igdb_id: s.sourceGameId, selected_title: s.title,
      research_object_revision: s.selectionRevision } };
  }
  if (selection.kind === "wikidata") {
    const s = selection.value;
    return { selection: { wikidata_qid: s.wikidataQid, selected_title: s.selectedTitle,
      selected_match_id: s.selectedMatchId, aggregation_revision: s.aggregationRevision,
      selection_revision: s.selectionRevision, requested_language: s.requestedLanguage } };
  }
  const s = selection.value;
  return { selection: { selected_match_id: s.selectedMatchId, selected_title: s.selectedTitle,
    match_classification: s.matchClassification, aggregation_revision: s.aggregationRevision,
    selection_revision: selected.selectionRevision, requested_language: s.requestedLanguage,
    member_source_references: s.memberSourceReferences.map((ref) => ({
      provider: ref.provider, record_id: ref.recordId, provider_record_id: ref.providerRecordId,
      selected_record_title: ref.selectedRecordTitle
    })) } };
}

export function availableReportGuard(selection: AvailableReportSelection) {
  return (value: unknown): value is ProfileReport => {
    if (selection.kind === "wikidata") {
      return isSelectedWikidataAutomaticResearchReportRunData(value, selection.value, "bff");
    }
    let igdb: SelectedAutomaticReportResearchObject;
    if (selection.kind === "combined") {
      if (isSelectedIgdbWikidataAutomaticResearchReportRunData(value, selection.value, "bff")) return true;
      const member = selection.value.memberSourceReferences.find((ref) => ref.provider === "igdb");
      if (!member || typeof member.providerRecordId !== "number") return false;
      igdb = { provider: "igdb", sourceGameId: member.providerRecordId,
        title: member.selectedRecordTitle, selectionRevision: selection.value.selectionRevision };
    } else igdb = selection.value;
    return isSelectedIgdbAutomaticResearchReportRunData(value, igdb, "bff") ||
      isItadPriceSnapshotRunData(value, igdb) || isOpenCriticRunData(value, igdb);
  };
}
