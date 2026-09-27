import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { collectOfflineAcceptanceDiagnostics, readOfflineTargetState } from "../src/adapters/offlineAcceptanceDiagnostics";

afterEach(() => { vi.unstubAllGlobals(); });

const permissionContains = vi.fn();
const tabsQuery = vi.fn();
const executeScript = vi.fn();

beforeEach(() => {
  permissionContains.mockReset();
  tabsQuery.mockReset();
  executeScript.mockReset();
  vi.stubGlobal("chrome", {
    permissions: { contains: permissionContains },
    tabs: { query: tabsQuery },
    scripting: { executeScript }
  });
});

describe("offline acceptance count-only diagnostics", () => {
  it.each(["http://127.0.0.1:5173", "https://g18f.localhost:8443"])(
    "reads only presence and visibility at the exact target %s", (origin) => {
      const read = vi.fn().mockReturnValue({ privateValue: "must-not-leave-page" });
      vi.stubGlobal("window", { location: { origin } });
      vi.stubGlobal("document", { getElementById: read, visibilityState: "hidden" });
      expect(readOfflineTargetState()).toEqual({ exactOrigin: true, markerPresent: true, visible: false });
      expect(read).toHaveBeenCalledWith("gmi-steam-page-handoff-marker");
      read.mockReturnValue(null);
      vi.stubGlobal("document", { getElementById: read, visibilityState: "visible" });
      expect(readOfflineTargetState()).toEqual({ exactOrigin: true, markerPresent: false, visible: true });
    }
  );

  it.each(["http://g18f.localhost:8443", "https://g18f.localhost:8444"])(
    "does not inspect the document after navigation to %s", (origin) => {
      const read = vi.fn();
      vi.stubGlobal("window", { location: { origin } });
      vi.stubGlobal("document", { getElementById: read });
      expect(readOfflineTargetState()).toEqual({ exactOrigin: false, markerPresent: false, visible: false });
      expect(read).not.toHaveBeenCalled();
    }
  );

  it("distinguishes an existing rejected marker from a missing element", async () => {
    permissionContains.mockResolvedValue(true);
    tabsQuery.mockResolvedValue([{ id: 7 }]);
    executeScript
      .mockResolvedValueOnce([{ frameId: 0, result: { pairing_id: "malformed-private-value" } }])
      .mockResolvedValueOnce([{ frameId: 0, result: { exactOrigin: true, markerPresent: true, visible: false } }]);
    await expect(collectOfflineAcceptanceDiagnostics()).resolves.toBe(
      "Offline diagnostics v2 — exact GameMarketLens permission: granted; exact-query tab IDs: 1; marker reads: 1; valid markers: 0; state reads: 1; exact origins: 1; marker elements: 1; visible targets: 0."
    );
  });

  it("does not claim absent elements when the separate state read failed", async () => {
    permissionContains.mockResolvedValue(true);
    tabsQuery.mockResolvedValue([{ id: 7 }]);
    executeScript
      .mockResolvedValueOnce([{ frameId: 0, result: null }])
      .mockRejectedValueOnce(new Error("state injection denied"));
    await expect(collectOfflineAcceptanceDiagnostics()).resolves.toBe(
      "Offline diagnostics v2 — exact GameMarketLens permission: granted; exact-query tab IDs: 1; marker reads: 1; valid markers: 0; state reads: 0; exact origins: 0; marker elements: 0; visible targets: 0."
    );
  });

  it("distinguishes missing permission and zero exact-query tabs", async () => {
    permissionContains.mockResolvedValue(false);
    tabsQuery.mockResolvedValue([]);
    await expect(collectOfflineAcceptanceDiagnostics()).resolves.toBe(
      "Offline diagnostics v2 — exact GameMarketLens permission: missing; exact-query tab IDs: 0; marker reads: 0; valid markers: 0; state reads: 0; exact origins: 0; marker elements: 0; visible targets: 0."
    );
    const origins = ["http://127.0.0.1:5173/*", "https://g18f.localhost:8443/*"];
    expect(tabsQuery).toHaveBeenCalledWith({ url: origins });
    expect(permissionContains).toHaveBeenCalledWith({ origins });
    expect(executeScript).not.toHaveBeenCalled();
  });

  it("reports only counts for readable valid markers", async () => {
    permissionContains.mockResolvedValue(true);
    tabsQuery.mockResolvedValue([{ id: 7 }, { id: 8 }, {}]);
    executeScript
      .mockResolvedValueOnce([{ frameId: 0, result: {
        handoff_protocol: "gmi_steam_page_handoff_v1",
        capture_protocol: "steam_store_browser_parser_capsule_v1",
        pairing_id: "A".repeat(22),
        bridge_nonce: "B".repeat(22),
        steam_app_id: 1145360,
        research_object_revision: 2,
        expires_at: "2026-08-07T15:00:00Z"
      } }])
      .mockResolvedValueOnce([{ frameId: 0, result: { exactOrigin: true, markerPresent: true, visible: false } }])
      .mockResolvedValueOnce([{ frameId: 0, result: null }])
      .mockResolvedValueOnce([{ frameId: 0, result: { exactOrigin: true, markerPresent: false, visible: true } }]);
    await expect(collectOfflineAcceptanceDiagnostics()).resolves.toBe(
      "Offline diagnostics v2 — exact GameMarketLens permission: granted; exact-query tab IDs: 2; marker reads: 2; valid markers: 1; state reads: 2; exact origins: 2; marker elements: 1; visible targets: 1."
    );
    expect(executeScript).toHaveBeenCalledTimes(4);
    expect(executeScript.mock.calls[1][0]).toEqual({ target: { tabId: 7 }, func: readOfflineTargetState });
    expect(executeScript.mock.calls[3][0]).toEqual({ target: { tabId: 8 }, func: readOfflineTargetState });
  });

  it("fails closed to counts when marker injection is unavailable", async () => {
    permissionContains.mockResolvedValue(true);
    tabsQuery.mockResolvedValue([{ id: 7 }]);
    executeScript.mockRejectedValue(new Error("injection denied"));
    await expect(collectOfflineAcceptanceDiagnostics()).resolves.toBe(
      "Offline diagnostics v2 — exact GameMarketLens permission: granted; exact-query tab IDs: 1; marker reads: 0; valid markers: 0; state reads: 0; exact origins: 0; marker elements: 0; visible targets: 0."
    );
  });
});
