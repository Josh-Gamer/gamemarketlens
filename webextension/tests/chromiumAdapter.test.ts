import { beforeEach, describe, expect, it, vi } from "vitest";

import { GMI_TARGETS } from "../src/core/contracts";

const query = vi.fn();

beforeEach(() => {
  vi.resetModules();
  query.mockReset();
  vi.stubGlobal("chrome", {
    scripting: { executeScript: vi.fn() },
    tabs: { query },
    permissions: { contains: vi.fn().mockResolvedValue(true) }
  });
});

describe("Chromium tab projection", () => {
  it("keeps an exact-query GMI tab when Chromium withholds its URL property", async () => {
    query.mockResolvedValue([{ id: 42 }]);
    const { chromiumHandoffPort } = await import("../src/adapters/chromium");

    await expect(chromiumHandoffPort.gmiTabs()).resolves.toEqual([{ id: 42 }]);
    expect(query).toHaveBeenCalledWith({ url: [`${GMI_TARGETS[0].origin}/*`] });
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
