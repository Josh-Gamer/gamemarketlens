import { JSDOM } from "jsdom";
import { afterEach, describe, expect, it, vi } from "vitest";

import { captureCurrentSteamPage } from "../src/capture/captureCurrentPage";
import { offlineAcceptancePageIdentityAdapter } from "../src/adapters/offlineAcceptanceIdentity";

function installDom(body: string, url = "https://store.steampowered.com/app/1145360/synthetic-quest/") {
  const dom = new JSDOM(body, { url });
  vi.stubGlobal("document", dom.window.document);
  vi.stubGlobal("location", dom.window.location);
  vi.stubGlobal("Node", dom.window.Node);
  return dom;
}

afterEach(() => vi.unstubAllGlobals());

describe("parser-preserving capsule", () => {
  it("preserves ordered parser candidates and inert About structure", () => {
    installDom(`<!doctype html><html lang="en"><head>
      <link rel="alternate CANONICAL" href="https://store.steampowered.com/app/1145360/synthetic-quest/">
      <link rel="canonical" href="https://store.steampowered.com/app/1145360/synthetic-quest/">
      <meta property="OG:URL" content="https://store.steampowered.com/app/1145360/synthetic-quest/">
    </head><body>
      <div class="apphub_AppName other">Synthetic<script>TITLE_SCRIPT_SENTINEL</script> &amp; Quest<noscript>TITLE_NOSCRIPT_SENTINEL</noscript></div>
      <div class="game_description_snippet">Short<style>SHORT_STYLE_SENTINEL</style> &lt;copy&gt;<button>SHORT_BUTTON_SENTINEL</button></div>
      <div id="game_area_description"><h2>About This Game</h2><p>Text <strong>bold</strong><a href="https://bad.example">link</a></p><ul><li>One</li></ul><script>secret()</script><noscript>ABOUT_NOSCRIPT_SENTINEL</noscript><form><input value="private"></form></div>
      <img src="https://bad.example/image.png"><button>Account</button>
    </body></html>`);

    const first = captureCurrentSteamPage();
    const second = captureCurrentSteamPage();
    expect(first).toEqual(second);
    expect(first.ok).toBe(true);
    if (!first.ok) return;
    expect(first.page_html).toBe(
      "<!DOCTYPE html><html lang=\"en\"><head><link rel=\"canonical\" href=\"https://store.steampowered.com/app/1145360/synthetic-quest/\"><link rel=\"canonical\" href=\"https://store.steampowered.com/app/1145360/synthetic-quest/\"><meta property=\"og:url\" content=\"https://store.steampowered.com/app/1145360/synthetic-quest/\"></head><body><div class=\"apphub_AppName\">Synthetic &amp; Quest</div><div class=\"game_description_snippet\">Short &lt;copy&gt;</div><div id=\"game_area_description\"><h2>About This Game</h2><p>Text <strong>bold</strong>link</p><ul><li>One</li></ul></div></body></html>"
    );
    expect(first.page_html).not.toContain("secret");
    expect(first.page_html).not.toContain("SENTINEL");
    expect(first.page_html).not.toContain("private");
    expect(first.page_html).not.toContain("bad.example");
  });

  it("fails rather than truncating an oversized capsule", () => {
    installDom(`<html lang="en"><body><div class="apphub_AppName">${"x".repeat(33_000)}</div></body></html>`);
    expect(captureCurrentSteamPage()).toEqual({ ok: false, code: "capture_too_large" });
  });

  it("refuses a non-English page before building or sending a capsule", () => {
    installDom(`<html lang="zh-cn"><body><div class="apphub_AppName">巫师 3：狂猎 - 完全版</div></body></html>`);
    expect(captureCurrentSteamPage()).toEqual({ ok: false, code: "page_not_english" });
  });

  it("validates the production URL inside capture and isolates the offline adapter", () => {
    installDom("<html lang=\"en\"><body></body></html>", "http://127.0.0.1:4179/offline-steam-product/1145360");
    expect(captureCurrentSteamPage()).toEqual({ ok: false, code: "page_navigated" });
    expect(offlineAcceptancePageIdentityAdapter.resolve(
      "http://127.0.0.1:4179/offline-steam-product/1145360"
    )).toEqual({
      appId: 1_145_360,
      pageUrl: "https://store.steampowered.com/app/1145360/synthetic-quest/"
    });
  });
});
