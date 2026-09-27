// @vitest-environment jsdom

import { afterEach, describe, expect, it, vi } from "vitest";

import { postCaptureToGmi } from "../src/bridge/postCapture";
import { readGmiPairingMarker } from "../src/bridge/readMarker";
import type { BridgeMessage } from "../src/core/contracts";

afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); });

describe("one-time React bridge", () => {
  const capture: BridgeMessage = {
    page_html: "<html lang=\"en\"></html>",
    page_url: "https://store.steampowered.com/app/1145360/synthetic-quest/",
    research_object_revision: 2,
    steam_app_id: 1_145_360,
    bridge_nonce: "B".repeat(22),
    pairing_id: "A".repeat(22),
    capture_protocol: "steam_store_browser_parser_capsule_v1",
    handoff_protocol: "gmi_steam_page_handoff_v1",
    type: "gmi.steam-page-handoff.capture.v1"
  };
  it.each(["http://127.0.0.1:5173", "https://g18f.localhost:8443", "https://gamemarketlens.com"])(
    "reconstructs ordered messages only at the current exact target %s", async (origin) => {
      const events = new EventTarget();
      const fake = { location: { origin, href: origin + "/" },
        addEventListener: events.addEventListener.bind(events), removeEventListener: events.removeEventListener.bind(events),
        setTimeout: window.setTimeout.bind(window), clearTimeout: window.clearTimeout.bind(window),
        postMessage: vi.fn<(message: BridgeMessage, origin: string) => void>() };
      const postMessage = fake.postMessage;
      vi.stubGlobal("window", fake);
      const marker = document.createElement("div");
      marker.id = "gmi-steam-page-handoff-marker";
      for (const [key, value] of Object.entries(capture)) {
        marker.setAttribute("data-" + key.replaceAll("_", "-"), String(value));
      }
      marker.setAttribute("data-expires-at", new Date(Date.now() + 60000).toISOString());
      document.body.replaceChildren(marker);
      const receipt = postCaptureToGmi(capture);
      expect(postMessage).toHaveBeenCalledTimes(1);
      const ack = new MessageEvent("message", { origin, data: {
        type: "gmi.steam-page-handoff.received.v1", pairing_id: capture.pairing_id,
        bridge_nonce: capture.bridge_nonce, steam_app_id: capture.steam_app_id,
        research_object_revision: capture.research_object_revision
      } });
      Object.defineProperty(ack, "source", { value: fake });
      events.dispatchEvent(ack);
      expect(await receipt).toBe(true);
      const [message, targetOrigin] = postMessage.mock.calls[0];
      expect(Object.keys(message)).toEqual([
        "type", "handoff_protocol", "capture_protocol", "pairing_id", "bridge_nonce",
        "steam_app_id", "research_object_revision", "page_url", "page_html"
      ]);
      expect(targetOrigin).toBe(origin);
      expect(message).toEqual(capture);
      const read = vi.spyOn(document, "getElementById").mockReturnValue(null);
      expect(readGmiPairingMarker()).toBeNull();
      expect(read).toHaveBeenCalledWith("gmi-steam-page-handoff-marker");
    }
  );
  it.each([
    "https://g18f.localhost:8444", "http://g18f.localhost:8443",
    "https://127.0.0.1:8443", "https://127.0.0.1:8444",
    "https://example.invalid", "http://127.0.0.1:8443", "https://localhost:8443",
    "https://gamemarketlens.com:444", "https://gamemarketlens.com.evil.invalid",
    "http://gamemarketlens.com", "https://gmi-portfolio.onrender.com", "https://www.gamemarketlens.com"
  ])(
    "refuses marker reads and capsule posts after target navigation to %s", (origin) => {
      const postMessage = vi.fn();
      vi.stubGlobal("window", { location: { origin, href: origin + "/" }, postMessage });
      const read = vi.spyOn(document, "getElementById");
      expect(readGmiPairingMarker()).toBeNull();
      expect(read).not.toHaveBeenCalled();
      expect(() => postCaptureToGmi(capture)).toThrow("GameMarketLens target origin changed.");
      expect(postMessage).not.toHaveBeenCalled();
    }
  );
});
