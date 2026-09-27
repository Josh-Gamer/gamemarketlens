import { describe, expect, it, vi } from "vitest";

import type {
  BridgeMessage,
  CaptureAttempt,
  PageCheck,
  HandoffPort,
  TabReference
} from "../src/core/contracts";
import { performExplicitSend } from "../src/core/orchestrator";
import { productionPageIdentityAdapter } from "../src/core/url";

const steamUrl = "https://store.steampowered.com/app/1145360/synthetic-quest/";

function marker(appId = 1_145_360, expires = "2030-01-01T00:10:00Z") {
  return {
    handoff_protocol: "gmi_steam_page_handoff_v1",
    capture_protocol: "steam_store_browser_parser_capsule_v1",
    pairing_id: "A".repeat(22),
    bridge_nonce: "B".repeat(22),
    steam_app_id: appId,
    research_object_revision: 9,
    expires_at: expires
  };
}

class FakePort implements HandoffPort {
  active: TabReference | null = { id: 1, url: steamUrl };
  captureResult: CaptureAttempt = {
    ok: true,
    inside_before_url: steamUrl,
    inside_after_url: steamUrl,
    page_html: "<html lang=\"en\"></html>"
  };
  tabs: TabReference[] = [{ id: 2, url: "http://127.0.0.1:5173/" }];
  markers = new Map<number, unknown>([[2, marker()]]);
  posts: Array<{ tabId: number; message: BridgeMessage }> = [];

  page: PageCheck = { ok: true, appId: 1_145_360, pageUrl: steamUrl };
  async activeTab() { return this.active; }
  async inspect() { return this.page; }
  async capture() { return this.captureResult; }
  async gmiTabs() { return this.tabs; }
  async marker(tabId: number) { return this.markers.get(tabId) ?? null; }
  async post(tabId: number, message: BridgeMessage) { this.posts.push({ tabId, message }); return true; }
}

describe("one-action handoff orchestration", () => {
  it("checks readiness without collecting or sending, then sends once without an age step", async () => {
    const port = new FakePort(), capture = vi.spyOn(port, "capture");
    const checked = await performExplicitSend(port, productionPageIdentityAdapter, Date.now, true);
    expect(checked).toMatchObject({ ok: true, code: "ready" });
    expect(checked.message).toContain("No age confirmation");
    expect(capture).not.toHaveBeenCalled(); expect(port.posts).toHaveLength(0);
    expect((await performExplicitSend(port, productionPageIdentityAdapter)).code).toBe("sent");
    expect(capture).toHaveBeenCalledTimes(1); expect(port.posts).toHaveLength(1);
  });
  it("never promotes an unconfirmed or failed send to received and never retries", async () => {
    const port = new FakePort(), post = vi.spyOn(port, "post").mockResolvedValue(false);
    expect((await performExplicitSend(port, productionPageIdentityAdapter)).code).toBe("delivery_unconfirmed");
    expect(post).toHaveBeenCalledTimes(1);
    post.mockRejectedValue(new Error("interrupted"));
    const failed = await performExplicitSend(port, productionPageIdentityAdapter);
    expect(failed.code).toBe("worker_interrupted");
    expect(failed.message).toContain("Check GameMarketLens"); expect(post).toHaveBeenCalledTimes(2);
  });
  it("posts one exact token-free bridge message to one matching GMI tab", async () => {
    const port = new FakePort();
    const result = await performExplicitSend(
      port,
      productionPageIdentityAdapter,
      () => Date.parse("2029-01-01T00:00:00Z")
    );
    expect(result).toMatchObject({ ok: true, code: "sent" });
    expect(port.posts).toHaveLength(1);
    expect(port.posts[0].tabId).toBe(2);
    expect(Object.keys(port.posts[0].message)).toEqual([
      "type", "handoff_protocol", "capture_protocol", "pairing_id", "bridge_nonce",
      "steam_app_id", "research_object_revision", "page_url", "page_html"
    ]);
    expect(JSON.stringify(port.posts[0].message)).not.toContain("token");
  });

  it.each([
    ["age check", "https://store.steampowered.com/agecheck/app/1145360/", "age_check_incomplete"],
    ["login", "https://store.steampowered.com/login/", "login_required"],
    ["foreign page", "https://example.com/app/1145360/", "unsupported_page"]
  ] as const)("rejects %s before capture", async (_label, url, code) => {
    const port = new FakePort();
    port.active = { id: 1, url };
    port.page = { ok: false, code };
    const captureSpy = vi.spyOn(port, "capture");
    expect((await performExplicitSend(port, productionPageIdentityAdapter)).code).toBe(code);
    expect(captureSpy).not.toHaveBeenCalled();
  });

  it("distinguishes wrong AppID, no match, multiple matches, and expiry", async () => {
    const wrong = new FakePort();
    wrong.markers.set(2, marker(42));
    expect((await performExplicitSend(wrong, productionPageIdentityAdapter)).code).toBe("wrong_app_id");

    const none = new FakePort();
    none.tabs = [];
    expect((await performExplicitSend(none, productionPageIdentityAdapter)).code).toBe("no_paired_gmi_tab");

    const multiple = new FakePort();
    multiple.tabs.push({ id: 3, url: "http://127.0.0.1:5173/other" });
    multiple.markers.set(3, marker());
    expect((await performExplicitSend(
      multiple,
      productionPageIdentityAdapter,
      () => Date.parse("2029-01-01T00:00:00Z")
    )).code).toBe("multiple_paired_gmi_tabs");

    const expired = new FakePort();
    expect((await performExplicitSend(
      expired,
      productionPageIdentityAdapter,
      () => Date.parse("2031-01-01T00:00:00Z")
    )).code).toBe("pairing_expired");
  });

  it("fails safely for a navigation race, capture bounds, and worker interruption", async () => {
    const navigated = new FakePort();
    navigated.captureResult = {
      ok: true,
      inside_before_url: steamUrl,
      inside_after_url: "https://store.steampowered.com/app/42/",
      page_html: "<html></html>"
    };
    expect((await performExplicitSend(navigated, productionPageIdentityAdapter)).code).toBe("page_navigated");

    const large = new FakePort();
    large.captureResult = { ok: false, code: "capture_too_large" };
    expect((await performExplicitSend(large, productionPageIdentityAdapter)).code).toBe("capture_too_large");

    const localized = new FakePort();
    localized.captureResult = { ok: false, code: "page_not_english" };
    const localizedResult = await performExplicitSend(localized, productionPageIdentityAdapter);
    expect(localizedResult.code).toBe("page_not_english");
    expect(localizedResult.message).toContain("not in English");
    expect(localized.posts).toHaveLength(0);

    const interrupted = new FakePort();
    vi.spyOn(interrupted, "gmiTabs").mockRejectedValue(new Error("stopped"));
    expect((await performExplicitSend(interrupted, productionPageIdentityAdapter)).code).toBe("worker_interrupted");
  });
});
