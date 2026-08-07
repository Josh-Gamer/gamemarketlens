import { describe, expect, it } from "vitest";

import { parsePairingMarker } from "../src/core/marker";

const exactMarker = {
  handoff_protocol: "gmi_steam_page_handoff_v1",
  capture_protocol: "steam_store_browser_parser_capsule_v1",
  pairing_id: "A".repeat(22),
  bridge_nonce: "B".repeat(22),
  steam_app_id: 1_145_360,
  research_object_revision: 2,
  expires_at: "2026-08-07T15:10:00.123456Z"
};

describe("strict GMI pairing marker parsing", () => {
  it("accepts the exact field set after cross-context key reordering", () => {
    const reordered = {
      expires_at: exactMarker.expires_at,
      research_object_revision: exactMarker.research_object_revision,
      steam_app_id: exactMarker.steam_app_id,
      bridge_nonce: exactMarker.bridge_nonce,
      pairing_id: exactMarker.pairing_id,
      capture_protocol: exactMarker.capture_protocol,
      handoff_protocol: exactMarker.handoff_protocol
    };
    expect(parsePairingMarker(reordered)).toEqual(reordered);
  });

  it("rejects missing and additional fields", () => {
    const { expires_at: _omitted, ...missing } = exactMarker;
    expect(parsePairingMarker(missing)).toBeNull();
    expect(parsePairingMarker({ ...exactMarker, extra: true })).toBeNull();
  });
});
