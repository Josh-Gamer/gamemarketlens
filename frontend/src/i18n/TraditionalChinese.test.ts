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
    expect(key, "Catalog keys must match the normalized lookup").toBe(key.replace(/\s+/g, " ").trim());
    expect(placeholders(value), key).toEqual(placeholders(simplified[key]));
  }
});
it("uses reviewed Traditional interface terminology and leaves source values unchanged", () => {
  expect(translateUi("Sign in", "zh-TW")).toBe("登入");
  expect(translateUi("Menu", "zh-TW")).toBe("選單");
  expect(translateUi("Search games", "zh-TW")).toBe("搜尋遊戲");
  const notice = " Library thumbnails are off for this visit.";
  expect(translateUi(notice, "zh-CN")).toBe(" 本次浏览不加载报告库缩略图。");
  expect(translateUi(notice, "zh-TW")).toBe(" 本次瀏覽不載入報告庫縮圖。");
  expect(formatUi("Open saved report: {value1}", "zh-TW", {value1:"游戏 Game 遊戲"}))
    .toBe("打開已儲存報告：游戏 Game 遊戲");
  expect(translateUi("An original quotation 游戏 遊戲", "zh-TW")).toBe("An original quotation 游戏 遊戲");
  expect(translateUi("constructor", "zh-TW")).toBe("constructor");
  expect(translateUi("Original language: ", "zh-CN")).toBe("原文语言： ");
  expect(translateUi("Original language: ", "zh-TW")).toBe("原文語言： ");
  expect(translateUi(" Reduce saved reports to fewer than five before creating a new one.", "zh-CN"))
    .toBe(" 请将已保存的报告减少至五份以下，再创建新报告。");
});
