import { describe, expect, it } from "vitest";

import {
  isSteamBrowserCaptureMessage,
  STEAM_CAPTURE_PROTOCOL,
  STEAM_HANDOFF_MESSAGE_TYPE,
  STEAM_HANDOFF_PROTOCOL,
  type SteamBrowserCaptureMessage,
  type SteamBrowserPairingMarker
} from "./steamBrowserHandoff";
import { selectedIgdbSteamResearchObject } from "./test/automaticResearchReportFixture";

const pairing: SteamBrowserPairingMarker = {
  pairingId: "A".repeat(22),
  bridgeNonce: "B".repeat(22),
  expiresAt: "2030-01-01T00:10:00Z",
  selected: selectedIgdbSteamResearchObject
};

function message(): SteamBrowserCaptureMessage {
  return {
    type: STEAM_HANDOFF_MESSAGE_TYPE,
    handoff_protocol: STEAM_HANDOFF_PROTOCOL,
    capture_protocol: STEAM_CAPTURE_PROTOCOL,
    pairing_id: pairing.pairingId,
    bridge_nonce: pairing.bridgeNonce,
    steam_app_id: selectedIgdbSteamResearchObject.steamAppId,
    research_object_revision: selectedIgdbSteamResearchObject.researchObjectRevision,
    page_url: "https://store.steampowered.com/app/1145360/synthetic-quest/",
    page_html: "<html lang=\"english\"></html>"
  };
}

describe("Steam browser handoff message boundary", () => {
  it("accepts the exact current-pairing message", () => {
    expect(isSteamBrowserCaptureMessage(message(), pairing)).toBe(true);
    expect(Object.keys(message())).toEqual([
      "type", "handoff_protocol", "capture_protocol", "pairing_id", "bridge_nonce",
      "steam_app_id", "research_object_revision", "page_url", "page_html"
    ]);
  });

  it.each([
    ["wrong protocol", { handoff_protocol: "other" }],
    ["wrong capture", { capture_protocol: "other" }],
    ["wrong pairing", { pairing_id: "C".repeat(22) }],
    ["wrong nonce", { bridge_nonce: "C".repeat(22) }],
    ["wrong AppID", { steam_app_id: 1 }],
    ["wrong revision", { research_object_revision: 1 }],
    ["empty URL", { page_url: "" }]
  ])("rejects %s", (_label, mutation) => {
    expect(isSteamBrowserCaptureMessage({ ...message(), ...mutation }, pairing)).toBe(false);
  });

  it("accepts reordered exact fields and rejects missing, extra, and oversized capture data", () => {
    const { page_html: capturedHtml, ...otherFields } = message();
    const reordered = { page_html: capturedHtml, ...otherFields };
    expect(isSteamBrowserCaptureMessage(reordered, pairing)).toBe(true);
    expect(isSteamBrowserCaptureMessage(otherFields, pairing)).toBe(false);
    expect(isSteamBrowserCaptureMessage({ ...message(), token: "secret" }, pairing)).toBe(false);
    expect(isSteamBrowserCaptureMessage({ ...message(), page_html: "x".repeat(32_769) }, pairing)).toBe(false);
    expect(isSteamBrowserCaptureMessage({ ...message(), page_html: "😀".repeat(32_768) }, pairing)).toBe(true);
    expect(isSteamBrowserCaptureMessage({ ...message(), page_html: "😀".repeat(32_769) }, pairing)).toBe(false);
  });
});