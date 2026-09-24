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
  document.body.append(target, button, status);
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
      .toBe("Game Market Intelligence Agent");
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

  it("requests only the exact GMI origin and reports permission denial", async () => {
    const { button, status, target } = installPopupDom();
    permissionRequest.mockResolvedValue(false);
    await import("../src/popup/main");
    target.value = "hosted";
    button.click();
    await vi.waitFor(() => expect(permissionRequest).toHaveBeenCalledTimes(1));
    expect(permissionRequest).toHaveBeenCalledWith({
      origins: ["https://gmi-portfolio.onrender.com/*"]
    });
    expect(sendMessage).not.toHaveBeenCalled();
    expect(status.textContent).toBe("GMI permission denied. Nothing was captured or sent.");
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
    expect(permissionContains).toHaveBeenCalledWith({ origins: ["https://gmi-portfolio.onrender.com/*"] });
    expect(permissionRequest).not.toHaveBeenCalled();
    expect(status.textContent).toBe("The current Steam page was sent to the exact paired GMI tab.");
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
