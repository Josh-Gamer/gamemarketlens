// @vitest-environment jsdom

import { readFileSync } from "node:fs";
import { resolve } from "node:path";

import { beforeEach, describe, expect, it, vi } from "vitest";

const permissionRequest = vi.fn();
const permissionContains = vi.fn();
const sendMessage = vi.fn();

function installPopupDom(): { button: HTMLButtonElement; status: HTMLParagraphElement; target: HTMLSelectElement } {
  document.body.replaceChildren();
  const button = document.createElement("button");
  button.id = "send-page";
  button.textContent = "Send current Steam page to GMI";
  const status = document.createElement("p");
  status.id = "status";
  status.textContent = "No capture has occurred.";
  const target = document.createElement("select");
  target.id = "gmi-target";
  const localToggle = document.createElement("input");
  localToggle.id = "enable-local-targets"; localToggle.type = "checkbox";
  document.body.append(target, localToggle, button, status);
  return { button, status, target };
}

beforeEach(() => {
  vi.resetModules();
  permissionRequest.mockReset();
  permissionContains.mockReset().mockResolvedValue(false);
  sendMessage.mockReset();
  vi.stubGlobal("chrome", {
    permissions: { request: permissionRequest, contains: permissionContains },
    runtime: { sendMessage }
  });
});

describe("popup explicit action", () => {
  it("keeps the canonical product label and decorative mark around the workflow", () => {
    const popupHtml = readFileSync(
      resolve(process.cwd(), "popup.html"),
      "utf8"
    );
    const popup = new DOMParser().parseFromString(popupHtml, "text/html");
    const brandMarks = popup.querySelectorAll("img[data-gmi-brand-mark]");

    expect(popup.querySelector("[data-gmi-brand-label]")?.textContent)
      .toBe("GameMarketLens");
    expect(popup.querySelector("h1")?.textContent).toBe("Steam Page Handoff");
    expect(brandMarks).toHaveLength(1);
    expect(brandMarks[0]?.getAttribute("src")).toBe("icons/gmi-mark-48.png");
    expect(brandMarks[0]?.getAttribute("alt")).toBe("");
    expect(brandMarks[0]?.getAttribute("aria-hidden")).toBe("true");
    expect(popup.querySelector("#send-page")).toBeInstanceOf(HTMLButtonElement);
    expect(popup.querySelector("#status")?.getAttribute("role")).toBe("status");
  });

  it("performs no permission request, capture, or send when merely opened", async () => {
    const { target } = installPopupDom();
    await import("../src/popup/main");
    expect(target.value).toBe("hosted");
    expect(permissionContains).not.toHaveBeenCalled();
    expect(Array.from(target.options, option => option.value)).toEqual(["paired", "hosted"]);
    expect(target.textContent).not.toMatch(/local|development/i);
    expect(permissionRequest).not.toHaveBeenCalled();
    expect(sendMessage).not.toHaveBeenCalled();
  });

  it.each(["local", "protected-local"])("exposes first-use %s permission only after explicit local setup", async id => {
    const { button, target } = installPopupDom();
    const toggle = document.getElementById("enable-local-targets") as HTMLInputElement;
    permissionRequest.mockResolvedValue(true);
    sendMessage.mockResolvedValue({ ok: true, code: "sent", message: "GMI received" });
    await import("../src/popup/main");
    toggle.click();
    expect(Array.from(target.options, option => option.value)).toEqual(["paired", "local", "protected-local", "hosted"]);
    expect(permissionContains).not.toHaveBeenCalled();
    expect(permissionRequest).not.toHaveBeenCalled();
    expect(sendMessage).not.toHaveBeenCalled();
    target.value = id; button.click();
    await vi.waitFor(() => expect(sendMessage).toHaveBeenCalledTimes(1));
    expect(permissionRequest).toHaveBeenCalledExactlyOnceWith({ origins: [id === "local"
      ? "http://127.0.0.1:5173/*" : "https://g18f.localhost:8443/*"] });
    expect(sendMessage).toHaveBeenCalledExactlyOnceWith({ action: "gmi.send-current-steam-page.v1", target: id });
    toggle.click();
    expect(target.value).toBe("hosted");
    expect(Array.from(target.options, option => option.value)).toEqual(["paired", "hosted"]);
    expect(sendMessage).toHaveBeenCalledTimes(1);
  });

  it("requests only the official GMI origin and reports permission denial", async () => {
    const { button, status, target } = installPopupDom();
    permissionRequest.mockResolvedValue(false);
    await import("../src/popup/main");
    target.value = "hosted";
    button.click();
    await vi.waitFor(() => expect(permissionRequest).toHaveBeenCalledTimes(1));
    expect(permissionRequest).toHaveBeenCalledWith({
      origins: ["https://gamemarketlens.com/*"]
    });
    expect(sendMessage).not.toHaveBeenCalled();
    expect(status.textContent).toBe("GameMarketLens permission denied. Nothing was captured or sent.");
  });

  it("reuses the official target's existing permission for exactly one Send", async () => {
    const { button, status } = installPopupDom();
    permissionContains.mockResolvedValue(true);
    sendMessage.mockResolvedValue({
      ok: true,
      code: "sent",
      message: "The current Steam page was sent to the exact paired GMI tab."
    });
    await import("../src/popup/main");
    button.click();
    await vi.waitFor(() => expect(sendMessage).toHaveBeenCalledTimes(1));
    expect(sendMessage).toHaveBeenCalledWith({ action: "gmi.send-current-steam-page.v1", target: "hosted" });
    expect(permissionContains).toHaveBeenCalledWith({ origins: ["https://gamemarketlens.com/*"] });
    expect(permissionRequest).not.toHaveBeenCalled();
    expect(status.textContent).toBe("GameMarketLens received the Steam page. Return there to generate the report; receiving a page does not generate or save it.");
    expect(button.disabled).toBe(false);
  });

  it("requires another explicit action after a worker interruption in pairing reuse", async () => {
    const { button, status, target } = installPopupDom();
    sendMessage.mockRejectedValue(new Error("worker stopped"));
    await import("../src/popup/main");
    target.value = "paired";
    button.click();
    await vi.waitFor(() => expect(status.textContent).toContain("interrupted"));
    expect(sendMessage).toHaveBeenCalledTimes(1);
    expect(button.disabled).toBe(false);
  });
});
