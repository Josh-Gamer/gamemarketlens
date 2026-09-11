import { beforeEach, describe, expect, it, vi } from "vitest";

import { GMI_TAB_PATTERNS } from "../src/core/contracts";

const query = vi.fn();

beforeEach(() => {
  vi.resetModules();
  query.mockReset();
  vi.stubGlobal("chrome", {
    tabs: { query },
    scripting: { executeScript: vi.fn() }
  });
});

describe("Chromium tab projection", () => {
  it("keeps an exact-query GMI tab when Chromium withholds its URL property", async () => {
    query.mockResolvedValue([{ id: 42 }]);
    const { chromiumHandoffPort } = await import("../src/adapters/chromium");

    await expect(chromiumHandoffPort.gmiTabs()).resolves.toEqual([{ id: 42 }]);
    expect(query).toHaveBeenCalledWith({ url: [...GMI_TAB_PATTERNS] });
  });

  it("still requires the active capture tab to expose its URL", async () => {
    query.mockResolvedValue([{ id: 7 }]);
    const { chromiumHandoffPort } = await import("../src/adapters/chromium");

    await expect(chromiumHandoffPort.activeTab()).resolves.toBeNull();
    expect(query).toHaveBeenCalledWith({ active: true, currentWindow: true });
  });

  it("omits malformed exact-query rows without a numeric tab ID", async () => {
    query.mockResolvedValue([{ url: "http://127.0.0.1:5173/" }]);
    const { chromiumHandoffPort } = await import("../src/adapters/chromium");

    await expect(chromiumHandoffPort.gmiTabs()).resolves.toEqual([]);
  });
});
