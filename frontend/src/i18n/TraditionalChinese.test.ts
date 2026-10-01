import { expect, it } from "vitest";
import zhCN from "./zh-CN.json";
import zhTW from "./zh-TW.json";
import { formatUi, translateUi } from "./InterfaceLanguage";

it("keeps complete case-sensitive catalog keys and interpolation placeholders", () => {
  const simplified = zhCN as Record<string, string>;
  const traditional = zhTW as Record<string, string>;
  expect(Object.keys(traditional).sort()).toEqual(Object.keys(simplified).sort());
  const placeholders = (value: string) => [...value.matchAll(/\{([a-zA-Z][a-zA-Z0-9]*)\}/g)].map(match => match[1]).sort();
  for (const [key, value] of Object.entries(traditional)) {
    expect(value.length, key).toBeGreaterThan(0);
    expect(placeholders(value), key).toEqual(placeholders(simplified[key]));
  }
});
it("uses reviewed Traditional interface terminology and leaves source values unchanged", () => {
  expect(translateUi("Sign in", "zh-TW")).toBe("登入");
  expect(translateUi("Menu", "zh-TW")).toBe("選單");
  expect(translateUi("Search games", "zh-TW")).toBe("搜尋遊戲");
  expect(formatUi("Open saved report: {value1}", "zh-TW", {value1:"游戏 Game 遊戲"}))
    .toBe("打開已儲存報告：游戏 Game 遊戲");
  expect(translateUi("An original quotation 游戏 遊戲", "zh-TW")).toBe("An original quotation 游戏 遊戲");
  expect(translateUi("constructor", "zh-TW")).toBe("constructor");
});
