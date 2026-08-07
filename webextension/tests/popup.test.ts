// @vitest-environment jsdom

import { beforeEach, describe, expect, it, vi } from "vitest";

const permissionRequest = vi.fn();
const sendMessage = vi.fn();

function installPopupDom(): { button: HTMLButtonElement; status: HTMLParagraphElement } {
  document.body.replaceChildren();
  const button = document.createElement("button");
  button.id = "send-page";
  button.textContent = "Send current Steam page to GMI";
  const status = document.createElement("p");
  status.id = "status";
  status.textContent = "No capture has occurred.";
  document.body.append(button, status);
  return { button, status };
}

beforeEach(() => {
  vi.resetModules();
  permissionRequest.mockReset();
  sendMessage.mockReset();
  vi.stubGlobal("chrome", {
    permissions: { request: permissionRequest },
    runtime: { sendMessage }
  });
});

describe("popup explicit action", () => {
  it("performs no permission request, capture, or send when merely opened", async () => {
    installPopupDom();
    await import("../src/popup/main");
    expect(permissionRequest).not.toHaveBeenCalled();
    expect(sendMessage).not.toHaveBeenCalled();
  });

  it("requests only the exact GMI origin and reports permission denial", async () => {
    const { button, status } = installPopupDom();
    permissionRequest.mockResolvedValue(false);
    await import("../src/popup/main");
    button.click();
    await vi.waitFor(() => expect(permissionRequest).toHaveBeenCalledTimes(1));
    expect(permissionRequest).toHaveBeenCalledWith({ origins: ["http://127.0.0.1:5173/*"] });
    expect(sendMessage).not.toHaveBeenCalled();
    expect(status.textContent).toBe("GMI permission denied. Nothing was captured or sent.");
  });

  it("relays exactly one Send action and displays only the safe result", async () => {
    const { button, status } = installPopupDom();
    permissionRequest.mockResolvedValue(true);
    sendMessage.mockResolvedValue({
      ok: true,
      code: "sent",
      message: "The current Steam page was sent to the exact paired GMI tab."
    });
    await import("../src/popup/main");
    button.click();
    await vi.waitFor(() => expect(sendMessage).toHaveBeenCalledTimes(1));
    expect(sendMessage).toHaveBeenCalledWith({ action: "gmi.send-current-steam-page.v1" });
    expect(status.textContent).toBe("The current Steam page was sent to the exact paired GMI tab.");
    expect(button.disabled).toBe(false);
  });

  it("requires another explicit action after a worker interruption", async () => {
    const { button, status } = installPopupDom();
    permissionRequest.mockResolvedValue(true);
    sendMessage.mockRejectedValue(new Error("worker stopped"));
    await import("../src/popup/main");
    button.click();
    await vi.waitFor(() => expect(status.textContent).toContain("interrupted"));
    expect(sendMessage).toHaveBeenCalledTimes(1);
    expect(button.disabled).toBe(false);
  });
});