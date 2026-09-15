import type { SelectedAutomaticReportResearchObject } from "./automaticResearchReport";
import type { GameIdentityMatchResolveData, SelectedGameIdentity } from "./gameIdentityMatches";

/** Explicit IGDB projection; the provider-neutral match and its members stay intact. */
export function selectedHadesIgdbMember(
  selected: SelectedGameIdentity | null,
  data: GameIdentityMatchResolveData | null
): SelectedAutomaticReportResearchObject | null {
  if (!selected || !data || !selected.explicitUserConfirmation ||
      !selected.capabilities.identity_selectable || selected.displayTitle !== "Hades" ||
      data.requested_language !== "en" ||
      selected.aggregationRevision !== data.aggregation_revision ||
      !Number.isSafeInteger(selected.selectionRevision) || selected.selectionRevision < 1 ||
      !["single_source", "strong_match"].includes(selected.matchClassification)) return null;
  const match = data.matches.find((item) => item.match_id === selected.selectedMatchId);
  if (!match || match.match_classification !== selected.matchClassification ||
      match.display_title !== selected.displayTitle || !match.capabilities.identity_selectable) return null;
  const references = selected.sourceReferences.filter((item) => item.provider === "igdb");
  const records = data.provider_records.filter((item) =>
    item.provider === "igdb" && match.member_record_ids.includes(item.record_id));
  if (references.length !== 1 || records.length !== 1) return null;
  const reference = references[0];
  const record = records[0];
  if (typeof reference.providerRecordId !== "number" ||
      !Number.isSafeInteger(reference.providerRecordId) || reference.providerRecordId < 1 ||
      reference.providerRecordId !== selected.igdbId ||
      reference.recordId !== record.record_id ||
      reference.providerRecordId !== record.provider_record_id ||
      reference.sourceCandidateId !== record.source_candidate_id ||
      reference.selectedRecordTitle !== "Hades" || record.display_title !== "Hades") return null;
  return {
    provider: "igdb",
    sourceGameId: reference.providerRecordId,
    title: reference.selectedRecordTitle,
    selectionRevision: selected.selectionRevision
  };
}
