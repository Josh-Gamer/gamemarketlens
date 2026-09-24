// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { postCaptureToGmi } from "../src/bridge/postCapture";
import { readGmiPairingMarker } from "../src/bridge/readMarker";
import { GMI_TARGETS, type BridgeMessage } from "../src/core/contracts";

const message: BridgeMessage = {
  type: "gmi.steam-page-handoff.capture.v1", handoff_protocol: "gmi_steam_page_handoff_v1",
  capture_protocol: "steam_store_browser_parser_capsule_v1", pairing_id: "A".repeat(22),
  bridge_nonce: "B".repeat(22), steam_app_id: 42, research_object_revision: 1,
  page_url: "https://store.steampowered.com/app/42/", page_html: "<html>synthetic</html>"
};
const read = new Function("return (" + readGmiPairingMarker.toString() + ")")() as typeof readGmiPairingMarker;
const post = new Function("return (" + postCaptureToGmi.toString() + ")")() as typeof postCaptureToGmi;
function page(origin: string, href = origin + "/") {
  const events = new EventTarget();
  const fake = { location: { origin, href }, postMessage: vi.fn(),
    addEventListener: events.addEventListener.bind(events), removeEventListener: events.removeEventListener.bind(events),
    setTimeout: window.setTimeout.bind(window), clearTimeout: window.clearTimeout.bind(window) };
  const postMessage = fake.postMessage;
  vi.stubGlobal("window", fake);
  const marker = document.createElement("div");
  marker.id = "gmi-steam-page-handoff-marker";
  for (const [key, value] of Object.entries(message)) marker.setAttribute("data-" + key.replaceAll("_", "-"), String(value));
  marker.setAttribute("data-expires-at", new Date(Date.now() + 60000).toISOString());
  document.body.replaceChildren(marker);
  return { postMessage, marker, events, fake };
}
beforeEach(() => vi.resetModules());
afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); document.body.replaceChildren(); });

describe("serialized exact-target bridge", () => {
  it.each(GMI_TARGETS)("runs without imported module closures at $id", async ({ origin }) => {
    const current = page(origin);
    expect(read(origin)).toMatchObject({ steam_app_id: 42, bridge_nonce: message.bridge_nonce });
    const receipt = post(message, origin);
    expect(current.postMessage).toHaveBeenCalledExactlyOnceWith(message, origin);
    const ack = new MessageEvent("message", { origin, data: {
      type: "gmi.steam-page-handoff.received.v1", pairing_id: message.pairing_id,
      bridge_nonce: message.bridge_nonce, steam_app_id: message.steam_app_id,
      research_object_revision: message.research_object_revision
    } });
    Object.defineProperty(ack, "source", { value: current.fake });
    current.events.dispatchEvent(ack);
    expect(await receipt).toBe(true);
  });
  it.each(["nonce", "appid", "pairing", "revision", "expiry", "navigation", "userinfo", "cross target"])(
    "refuses a stale or redirected capture: %s", (caseName) => {
      const origin = GMI_TARGETS[2].origin;
      const current = page(origin);
      if (caseName === "nonce") current.marker.setAttribute("data-bridge-nonce", "C".repeat(22));
      if (caseName === "appid") current.marker.setAttribute("data-steam-app-id", "43");
      if (caseName === "pairing") current.marker.setAttribute("data-pairing-id", "C".repeat(22));
      if (caseName === "revision") current.marker.setAttribute("data-research-object-revision", "2");
      if (caseName === "expiry") current.marker.setAttribute("data-expires-at", "2020-01-01T00:00:00Z");
      if (caseName === "navigation") window.location.href = "https://gamemarketlens.com:444/";
      if (caseName === "userinfo") window.location.href = "https://user@gamemarketlens.com/";
      expect(() => post(message, caseName === "cross target" ? GMI_TARGETS[0].origin : origin)).toThrow();
      expect(current.postMessage).not.toHaveBeenCalled();
      if (["navigation", "userinfo", "cross target"].includes(caseName)) {
        expect(read(caseName === "cross target" ? GMI_TARGETS[0].origin : origin)).toBeNull();
      }
    }
  );
});

describe("one selected optional permission", () => {
  it.each(GMI_TARGETS)("admits only visible production targets: $id", async ({ id, origin }) => {
    const select = document.createElement("select"); select.id = "gmi-target";
    const button = document.createElement("button"); button.id = "send-page";
    const status = document.createElement("p"); status.id = "status";
    document.body.append(select, button, status);
    let grant!: (value: boolean) => void;
    const request = vi.fn(() => new Promise<boolean>((resolve) => { grant = resolve; }));
    const sendMessage = vi.fn().mockResolvedValue({ ok: true, code: "sent", message: "Sent" });
    const contains = vi.fn().mockResolvedValue(false);
    vi.stubGlobal("chrome", { permissions: { request, contains }, runtime: { sendMessage } });
    await import("../src/popup/main");
    expect(request).not.toHaveBeenCalled();
    select.value = id;
    button.click(); button.click();
    if (id !== "hosted") {
      expect(select.value).toBe("");
      expect(contains).not.toHaveBeenCalled();
      expect(request).not.toHaveBeenCalled();
      expect(sendMessage).not.toHaveBeenCalled();
      return;
    }
    await vi.waitFor(() => expect(request).toHaveBeenCalledExactlyOnceWith({ origins: [origin + "/*"] }));
    expect(select.disabled).toBe(true);
    grant(true);
    await vi.waitFor(() => expect(sendMessage).toHaveBeenCalledExactlyOnceWith({ action: "gmi.send-current-steam-page.v1", target: id }));
    expect(select.disabled).toBe(false);
  });
  it.each(GMI_TARGETS)("rechecks $id permission before capture and posting", async ({ id, origin }) => {
    const contains = vi.fn().mockResolvedValue(true), executeScript = vi.fn().mockResolvedValue([{ frameId: 0 }]);
    const query = vi.fn().mockResolvedValue([{ id: 7 }]);
    vi.stubGlobal("chrome", { permissions: { contains }, tabs: { query }, scripting: { executeScript } });
    const { createChromiumHandoffPort } = await import("../src/adapters/chromium");
    const port = createChromiumHandoffPort(id);
    await port.gmiTabs();
    expect(query).toHaveBeenCalledExactlyOnceWith({ url: [origin + "/*"] });
    await port.marker(7);
    expect(executeScript.mock.calls[0][0].args).toEqual([origin]);
    await port.post(7, message);
    expect(executeScript.mock.calls[1][0].args).toEqual([message, origin]);
    contains.mockResolvedValue(false);
    await expect(port.capture(7)).rejects.toThrow("permission unavailable");
    await expect(port.post(7, message)).rejects.toThrow("permission unavailable");
    expect(executeScript).toHaveBeenCalledTimes(2);
    expect(contains).toHaveBeenLastCalledWith({ origins: [origin + "/*"] });
  });
});
