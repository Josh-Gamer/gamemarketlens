/** Non-report choice after an actual Steam age gate; never a saved-report schema. */
import type { JointInsufficient, JointRunData } from "./jointReport";
import { isJointSelection, selectedJoint, type JointSelection, type SelectedJointResearchObject } from "./jointSelection";
import { exact, integer } from "./jointSchema";

export type SteamAccessDecision = "continue_without_store";
export interface JointSteamAccessRequired {
  operation: "research_report_joint_game_evidence_run";
  status: "steam_access_required";
  selection: JointSelection;
  steam_app_id: number;
  reason: "age_gate";
  provider_call_count: 0;
  report_generated: false;
}
export type JointGenerationData = JointRunData | JointInsufficient | JointSteamAccessRequired;

export function isJointSteamAccessRequired(
  value: unknown, expected: SelectedJointResearchObject, steamAppId: number | undefined
): value is JointSteamAccessRequired {
  if (!exact(value, ["operation", "status", "selection", "steam_app_id", "reason", "provider_call_count", "report_generated"]) ||
      value.operation !== "research_report_joint_game_evidence_run" || value.status !== "steam_access_required" ||
      value.reason !== "age_gate" || value.provider_call_count !== 0 || value.report_generated !== false ||
      !integer(value.steam_app_id, 1, 4294967295) || value.steam_app_id !== steamAppId ||
      !isJointSelection(value.selection)) return false;
  const selected = selectedJoint(value.selection);
  return selected.provider === expected.provider && String(selected.sourceGameId) === String(expected.sourceGameId) &&
    selected.title === expected.title && selected.selectionRevision === expected.selectionRevision;
}
