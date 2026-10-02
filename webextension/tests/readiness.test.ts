import { JSDOM } from "jsdom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { inspectCurrentSteamPage } from "../src/capture/inspectCurrentPage";
import { existingPairedTargetPort } from "../src/adapters/pairedTarget";

const url = "https://store.steampowered.com/app/123456/";
const html = `<html lang="en"><head><link rel="canonical" href="${url}">
<meta property="og:url" content="${url}"></head><body>
<div class="apphub_AppName">Clockwork Orchard</div>
<div class="game_description_snippet">Explore a synthetic orchard.</div>
<div id="game_area_description"><h2>About This Game</h2><p>Build mechanical gardens.</p></div>
</body></html>`;
let dom: JSDOM | null = null;
function install(source = html, address = url) {
  dom = new JSDOM(source, { url: address });
  vi.stubGlobal("document", dom.window.document);
  vi.stubGlobal("location", dom.window.location);
  vi.stubGlobal("Node", dom.window.Node);
  vi.stubGlobal("getComputedStyle", dom.window.getComputedStyle.bind(dom.window));
}
afterEach(() => { dom?.window.close(); dom = null; vi.unstubAllGlobals(); });

describe("actual Steam page readiness", () => {
  it("allows a normal page without an age form and is serializable", () => {
    install();
    const serialized = new Function("return (" + inspectCurrentSteamPage.toString() + ")")() as typeof inspectCurrentSteamPage;
    expect(serialized()).toEqual({ ok: true, appId: 123456, pageUrl: url });
  });
  it.each([
    ['<form id="agecheck_form"><input value="PRIVATE_BIRTHDAY"></form>', "age_check_incomplete"],
    ['<form id="login_form"><input value="PRIVATE_ACCOUNT"></form>', "login_required"],
    ['<div id="captcha_entry">Challenge</div>', "verification_required"],
    ['<div id="error_box">Unavailable</div>', "access_failed"]
  ])("classifies actual visible state without reading values: %s", (fragment, code) => {
    install(html.replace("</body>", fragment + "</body>"));
    const input = document.querySelector("input");
    const read = input ? vi.spyOn(input, "value", "get") : null;
    expect(inspectCurrentSteamPage()).toEqual({ ok: false, code });
    expect(read?.mock.calls.length ?? 0).toBe(0);
  });
  it("accepts the existing parser's mixed-case public identity markers", () => {
    install(html.replace('rel="canonical"', 'rel="alternate CANONICAL next"')
      .replace('property="og:url"', 'property="Og:UrL"'));
    expect(inspectCurrentSteamPage()).toEqual({ ok: true, appId: 123456, pageUrl: url });
  });
  it.each(["desktop", "responsive"])("accepts identical desktop/responsive titles with %s visible", visibleTitle => {
    const desktop = '<div id="appHubAppName" class="apphub_AppName"' +
      (visibleTitle === "desktop" ? "" : ' style="display:none"') + '>Clockwork Orchard</div>';
    const responsive = '<div id="appHubAppName_responsive" class="apphub_AppName"' +
      (visibleTitle === "responsive" ? "" : ' style="display:none"') + '>Clockwork Orchard</div>';
    install(html.replace('<div class="apphub_AppName">Clockwork Orchard</div>', desktop + responsive));
    const serialized = new Function("return (" + inspectCurrentSteamPage.toString() + ")")() as typeof inspectCurrentSteamPage;
    expect(serialized()).toEqual({ ok: true, appId: 123456, pageUrl: url });
  });
  it.each([
    '<div class="apphub_AppName" hidden>Other Game</div>',
    '<div class="apphub_AppName" hidden> </div>',
    '<div class="apphub_AppName">Clockwork Orchard</div><div class="apphub_AppName" hidden>Clockwork Orchard</div>'
  ])("refuses conflicting, empty or excessive responsive title copies", duplicate => {
    install(html.replace("</body>", duplicate + "</body>"));
    expect(inspectCurrentSteamPage()).toEqual({ ok: false, code: "capture_structure_unavailable" });
  });
  it("requires at least one title to be visible", () => {
    install(html.replace('<div class="apphub_AppName">Clockwork Orchard</div>',
      '<div class="apphub_AppName" hidden>Clockwork Orchard</div><div class="apphub_AppName" hidden>Clockwork Orchard</div>'));
    expect(inspectCurrentSteamPage()).toEqual({ ok: false, code: "capture_structure_unavailable" });
  });
  it("does not infer an age gate from a URL or a hidden old form", () => {
    install(html, new URL("/agecheck/app/123456/", url).href);
    expect(inspectCurrentSteamPage()).toEqual({ ok: false, code: "capture_structure_unavailable" });
    dom?.window.close();
    install(html.replace("</body>", '<div hidden><form id="agecheck_form"></form></div></body>'));
    expect(inspectCurrentSteamPage().ok).toBe(true);
  });
  it.each([
    html.replace("app/123456/", "app/123457/"),
    html.replace('<meta property="og:url" content="' + url + '">', ""),
    html.replace("</head>", '<link rel="canonical" href="' + url + '"></head>'),
    html.replace("<p>Build mechanical gardens.</p>", ""),
    html.replace("</body>", '<div class="apphub_AppName">Ambiguous</div></body>'),
    html.replace('lang="en"', 'lang="zh"'),
    html.replace("<p>Build mechanical gardens.</p>", '<form><input value="PRIVATE"></form>')
  ])("refuses mismatched, incomplete, duplicate or unsupported content", source => {
    install(source); expect(inspectCurrentSteamPage().ok).toBe(false);
  });
});

describe("reuse existing permission and pairing", () => {
  it("does no work until explicitly called and never requests permission", async () => {
    const contains = vi.fn().mockResolvedValue(false), request = vi.fn(), query = vi.fn();
    vi.stubGlobal("chrome", { permissions: { contains, request }, tabs: { query } });
    expect(contains).not.toHaveBeenCalled();
    expect(await existingPairedTargetPort()).toBeNull();
    expect(contains).toHaveBeenCalledTimes(3);
    expect(request).not.toHaveBeenCalled(); expect(query).not.toHaveBeenCalled();
  });
  it("bounds discovery and routes to the previously granted exact target", async () => {
    const contains = vi.fn(({ origins }: { origins: string[] }) => Promise.resolve(origins[0] === "http://127.0.0.1:5173/*"));
    const query = vi.fn().mockResolvedValue([{ id: 9 }]);
    const executeScript = vi.fn().mockResolvedValue([{ frameId: 0, result: true }]);
    const request = vi.fn();
    vi.stubGlobal("chrome", { permissions: { contains, request }, tabs: { query }, scripting: { executeScript } });
    const port = await existingPairedTargetPort();
    expect(port).not.toBeNull();
    expect(await port!.gmiTabs()).toEqual([{ id: 9 }]);
    expect(query).toHaveBeenCalledExactlyOnceWith({ url: ["http://127.0.0.1:5173/*"] });
    await port!.marker(9);
    expect(executeScript.mock.calls[0][0].args).toEqual(["http://127.0.0.1:5173"]);
    expect(request).not.toHaveBeenCalled();
    query.mockResolvedValue(Array.from({ length: 13 }, (_, id) => ({ id })));
    await expect(port!.gmiTabs()).rejects.toThrow("Too many GameMarketLens tabs");
  });
});
