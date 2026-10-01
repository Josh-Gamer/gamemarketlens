// @vitest-environment jsdom
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

import { beforeEach, describe, expect, it, vi } from "vitest";
import { popupLocale } from "../src/popup/copy";

const contains = vi.fn();
const request = vi.fn();
const sendMessage = vi.fn();

function control<T extends HTMLElement>(id: string): T {
  return document.getElementById(id) as T;
}
function changeLanguage(value: string): void {
  const language = control<HTMLSelectElement>("popup-language");
  language.value = value;
  language.dispatchEvent(new Event("change"));
}

beforeEach(() => {
  vi.resetModules();
  contains.mockReset().mockResolvedValue(true);
  request.mockReset();
  sendMessage.mockReset();
  vi.stubGlobal("chrome", { permissions: { contains, request }, runtime: { sendMessage } });
  vi.spyOn(navigator, "languages", "get").mockReturnValue(["en-US"]);
  const popup = new DOMParser().parseFromString(readFileSync(resolve(process.cwd(), "popup.html"), "utf8"), "text/html");
  document.body.replaceChildren(...Array.from(popup.body.children));
});

describe("popup languages and bounded actions", () => {
  it.each([
    [["zh-TW"], "zh-TW"], [["zh-HK"], "zh-TW"], [["zh-Hant"], "zh-TW"],
    [["zh-Hans-HK"], "zh-CN"], [["zh-CN"], "zh-CN"], [["ja", "zh-MO"], "zh-TW"],
    [["en-GB", "zh-TW"], "en"], [["fr"], "en"], [[], "en"]
  ] as const)("resolves browser preference %j without provider work", (languages, expected) => {
    expect(popupLocale(languages)).toBe(expected);
  });

  it("uses browser Traditional preference without checking permissions or capturing", async () => {
    vi.spyOn(navigator, "languages", "get").mockReturnValue(["zh-HK"]);
    await import("../src/popup/main");
    expect(document.documentElement.lang).toBe("zh-TW");
    expect(control("send-page").textContent).toBe("傳送 Steam 商品頁");
    expect(control<HTMLSelectElement>("gmi-target").value).toBe("hosted");
    expect(contains).not.toHaveBeenCalled();
    expect(request).not.toHaveBeenCalled();
    expect(sendMessage).not.toHaveBeenCalled();
  });

  it("keeps the chosen destination, focus and receipt when changing language", async () => {
    sendMessage.mockResolvedValue({ ok: true, code: "sent", message: "untrusted response text" });
    await import("../src/popup/main");
    control<HTMLInputElement>("enable-local-targets").click();
    control<HTMLSelectElement>("gmi-target").value = "local";
    changeLanguage("zh-CN");
    expect(control<HTMLSelectElement>("gmi-target").value).toBe("local");
    expect(sendMessage).not.toHaveBeenCalled();
    control("send-page").click();
    await vi.waitFor(() => expect(control("status").textContent).toContain("已收到"));
    expect(control("status").textContent).toContain("不代表已经生成或保存");
    expect(control("status").textContent).not.toContain("untrusted response text");
    const language = control<HTMLSelectElement>("popup-language");
    language.focus();
    changeLanguage("zh-TW");
    expect(document.activeElement).toBe(language);
    expect(control("status").textContent).toContain("不代表已經產生或儲存");
    expect(control<HTMLSelectElement>("gmi-target").value).toBe("local");
    expect(contains).toHaveBeenCalledExactlyOnceWith({ origins: ["http://127.0.0.1:5173/*"] });
    expect(request).not.toHaveBeenCalled();
    expect(sendMessage).toHaveBeenCalledExactlyOnceWith({ action: "gmi.send-current-steam-page.v1", target: "local" });
  });

  it("disables mutable controls and refuses duplicate actions while checking", async () => {
    let settle: (value: unknown) => void = () => {};
    sendMessage.mockImplementation(() => new Promise(resolveResult => { settle = resolveResult; }));
    await import("../src/popup/main");
    const check = control<HTMLButtonElement>("check-page");
    const send = control<HTMLButtonElement>("send-page");
    const language = control<HTMLSelectElement>("popup-language");
    check.click();
    await vi.waitFor(() => expect(sendMessage).toHaveBeenCalledTimes(1));
    for (const id of ["check-page", "send-page", "popup-language", "gmi-target", "enable-local-targets"]) {
      expect(control<HTMLButtonElement>(id).disabled).toBe(true);
    }
    check.click(); send.click(); changeLanguage("zh-CN");
    expect(language.value).toBe("en");
    expect(sendMessage).toHaveBeenCalledExactlyOnceWith({ action: "gmi.check-current-steam-page.v1", target: "hosted" });
    settle({ ok: true, code: "ready" });
    await vi.waitFor(() => expect(check.disabled).toBe(false));
    expect(language.disabled).toBe(false);
    expect(control("status").textContent).toContain("No age confirmation is needed");
    changeLanguage("zh-CN");
    expect(control("status").textContent).toContain("无需年龄验证");
  });

  it.each(["check-page", "send-page"])("returns keyboard focus after %s without overriding a new focus target", async id => {
    let settle: (value: unknown) => void = () => {};
    sendMessage.mockImplementation(() => new Promise(resolveResult => { settle = resolveResult; }));
    await import("../src/popup/main");
    const action = control<HTMLButtonElement>(id);
    action.focus();
    action.click();
    // jsdom keeps disabled buttons focused; reproduce Chrome returning focus to the body.
    document.body.tabIndex = -1;
    document.body.focus();
    document.body.removeAttribute("tabindex");
    await vi.waitFor(() => expect(sendMessage).toHaveBeenCalledTimes(1));
    expect(document.activeElement).toBe(document.body);
    settle({ ok: false, code: "age_check_incomplete" });
    await vi.waitFor(() => expect(action.disabled).toBe(false));
    expect(document.activeElement).toBe(action);
    action.click();
    const advanced = document.querySelector("summary")!;
    advanced.focus();
    await vi.waitFor(() => expect(sendMessage).toHaveBeenCalledTimes(2));
    settle({ ok: true, code: id === "check-page" ? "ready" : "sent" });
    await vi.waitFor(() => expect(action.disabled).toBe(false));
    expect(document.activeElement).toBe(advanced);
  });

  it.each([
    ["age_check_incomplete", "年龄验证", "年齡驗證"],
    ["page_not_english", "English", "English"],
    ["pairing_expired", "配对已过期", "配對已過期"],
    ["delivery_unconfirmed", "尚未确认接收", "尚未確認接收"],
    ["wrong_app_id", "不是正在研究的游戏", "不是正在研究的遊戲"]
  ])("translates %s without a second action or lost outcome", async (code, simplified, traditional) => {
    sendMessage.mockResolvedValue({ ok: false, code, message: "<b>untrusted</b>" });
    await import("../src/popup/main");
    changeLanguage("zh-CN");
    control("check-page").click();
    await vi.waitFor(() => expect(control("status").textContent).toContain(simplified));
    changeLanguage("zh-TW");
    expect(control("status").textContent).toContain(traditional);
    expect(control("status").dataset.tone).toBe("attention");
    expect(control("status").childElementCount).toBe(0);
    expect(sendMessage).toHaveBeenCalledTimes(1);
  });

  it.each([null, { code: "new_code", ok: false }, { code: "__proto__", ok: true },
    { code: "initial", ok: false }, { code: "sent", ok: false }, { code: "sent", ok: "true" }])(
    "does not present a malformed response as success: %j", async response => {
      sendMessage.mockResolvedValue(response);
      await import("../src/popup/main");
      control("send-page").click();
      await vi.waitFor(() => expect(control("status").textContent).toContain("interrupted"));
      expect(control("status").dataset.tone).toBe("attention");
      expect(sendMessage).toHaveBeenCalledTimes(1);
    }
  );

  it("reports permission refusal in the selected language without calling the worker", async () => {
    contains.mockResolvedValue(false); request.mockResolvedValue(false);
    await import("../src/popup/main");
    changeLanguage("zh-TW");
    control("send-page").click();
    await vi.waitFor(() => expect(control("status").textContent).toContain("未取得"));
    expect(control("status").textContent).toContain("未擷取或傳送任何內容");
    expect(sendMessage).not.toHaveBeenCalled();
    expect(request).toHaveBeenCalledExactlyOnceWith({ origins: ["https://gamemarketlens.com/*"] });
  });
});
