import { beforeEach, describe, expect, it, vi } from "vitest";

import { collectOfflineAcceptanceDiagnostics } from "../src/adapters/offlineAcceptanceDiagnostics";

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
  it("distinguishes missing permission and zero exact-query tabs", async () => {
    permissionContains.mockResolvedValue(false);
    tabsQuery.mockResolvedValue([]);
    await expect(collectOfflineAcceptanceDiagnostics()).resolves.toBe(
      "Offline diagnostics — exact GMI permission: missing; exact-query tab IDs: 0; marker reads: 0; valid markers: 0."
    );
    expect(tabsQuery).toHaveBeenCalledWith({ url: "http://127.0.0.1:5173/*" });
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
      .mockResolvedValueOnce([{ frameId: 0, result: null }]);
    await expect(collectOfflineAcceptanceDiagnostics()).resolves.toBe(
      "Offline diagnostics — exact GMI permission: granted; exact-query tab IDs: 2; marker reads: 2; valid markers: 1."
    );
    expect(executeScript).toHaveBeenCalledTimes(2);
  });

  it("fails closed to counts when marker injection is unavailable", async () => {
    permissionContains.mockResolvedValue(true);
    tabsQuery.mockResolvedValue([{ id: 7 }]);
    executeScript.mockRejectedValue(new Error("injection denied"));
    await expect(collectOfflineAcceptanceDiagnostics()).resolves.toBe(
      "Offline diagnostics — exact GMI permission: granted; exact-query tab IDs: 1; marker reads: 0; valid markers: 0."
    );
  });
});
