import { describe, expect, it } from "vitest";

import {
  isSelectedIgdbSteamBrowserAutomaticResearchReportRunData,
  isSteamBrowserHandoffCancelData,
  isSteamBrowserHandoffPairingData
} from "./automaticResearchReport";
import {
  createSelectedIgdbSteamBrowserResearchReportRunData,
  selectedIgdbSteamResearchObject
} from "./test/automaticResearchReportFixture";

function pairingData() {
  return {
    operation: "research_report_igdb_steam_store_browser_page_pairing",
    pairing_id: "A".repeat(22),
    pairing_token: "B".repeat(43),
    bridge_nonce: "C".repeat(22),
    expires_at: "2030-01-01T00:10:00Z",
    capture_protocol: "steam_store_browser_parser_capsule_v1",
    research_object: {
      igdb_id: selectedIgdbSteamResearchObject.igdbId,
      selected_title: selectedIgdbSteamResearchObject.selectedTitle,
      steam_app_id: selectedIgdbSteamResearchObject.steamAppId,
      steam_expected_title: selectedIgdbSteamResearchObject.steamExpectedTitle,
      research_object_revision: selectedIgdbSteamResearchObject.researchObjectRevision
    }
  };
}

describe("Steam browser handoff response guards", () => {
  it("accepts the exact pairing and cancel shapes and rejects key drift", () => {
    expect(isSteamBrowserHandoffPairingData(pairingData(), selectedIgdbSteamResearchObject)).toBe(true);
    expect(isSteamBrowserHandoffPairingData({ ...pairingData(), secret: true }, selectedIgdbSteamResearchObject)).toBe(false);
    expect(isSteamBrowserHandoffPairingData({ ...pairingData(), pairing_token: "short" }, selectedIgdbSteamResearchObject)).toBe(false);

    const cancelled = {
      operation: "research_report_igdb_steam_store_browser_page_pairing_cancel",
      pairing_id: "A".repeat(22),
      cancelled: true,
      cancel_reason: "user_cancelled"
    };
    expect(isSteamBrowserHandoffCancelData(cancelled, "A".repeat(22))).toBe(true);
    const reorderedCancel = {
      cancelled: true,
      operation: cancelled.operation,
      pairing_id: cancelled.pairing_id,
      cancel_reason: cancelled.cancel_reason
    };
    expect(isSteamBrowserHandoffCancelData(reorderedCancel, "A".repeat(22))).toBe(true);
    const { cancel_reason: _reason, ...missingReason } = cancelled;
    expect(isSteamBrowserHandoffCancelData(missingReason, "A".repeat(22))).toBe(false);
    expect(isSteamBrowserHandoffCancelData({ ...cancelled, extra: true }, "A".repeat(22))).toBe(false);
  });

  it("accepts the distinct browser result and rejects provenance or relationship drift", () => {
    const run = createSelectedIgdbSteamBrowserResearchReportRunData();
    expect(isSelectedIgdbSteamBrowserAutomaticResearchReportRunData(
      run,
      selectedIgdbSteamResearchObject
    )).toBe(true);

    const wrongHandoff = structuredClone(run) as unknown as {
      source_handoff: { challenge_automation_performed: boolean };
    };
    wrongHandoff.source_handoff.challenge_automation_performed = true;
    expect(isSelectedIgdbSteamBrowserAutomaticResearchReportRunData(
      wrongHandoff,
      selectedIgdbSteamResearchObject
    )).toBe(false);

    const reordered = Object.fromEntries(Object.entries(run).reverse());
    expect(isSelectedIgdbSteamBrowserAutomaticResearchReportRunData(
      reordered,
      selectedIgdbSteamResearchObject
    )).toBe(true);
    const { history_capture: _capture, ...missingCapture } = run;
    expect(isSelectedIgdbSteamBrowserAutomaticResearchReportRunData(
      missingCapture,
      selectedIgdbSteamResearchObject
    )).toBe(false);
  });
});