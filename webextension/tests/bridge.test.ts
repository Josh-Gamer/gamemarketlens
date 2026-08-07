// @vitest-environment jsdom

import { describe, expect, it, vi } from "vitest";

import { postCaptureToGmi } from "../src/bridge/postCapture";

describe("one-time React bridge", () => {
  it("reconstructs exact message order after Chromium argument serialization", () => {
    const postMessage = vi.spyOn(window, "postMessage").mockImplementation(() => undefined);
    postCaptureToGmi({
      page_html: "<html lang=\"en\"></html>",
      page_url: "https://store.steampowered.com/app/1145360/synthetic-quest/",
      research_object_revision: 2,
      steam_app_id: 1_145_360,
      bridge_nonce: "B".repeat(22),
      pairing_id: "A".repeat(22),
      capture_protocol: "steam_store_browser_parser_capsule_v1",
      handoff_protocol: "gmi_steam_page_handoff_v1",
      type: "gmi.steam-page-handoff.capture.v1"
    });
    expect(postMessage).toHaveBeenCalledTimes(1);
    const [message, targetOrigin] = postMessage.mock.calls[0];
    expect(Object.keys(message as object)).toEqual([
      "type", "handoff_protocol", "capture_protocol", "pairing_id", "bridge_nonce",
      "steam_app_id", "research_object_revision", "page_url", "page_html"
    ]);
    expect(targetOrigin).toBe("http://127.0.0.1:5173");
  });
});
