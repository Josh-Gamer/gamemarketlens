import { render, screen } from "@testing-library/react";
import { expect, it } from "vitest";
import { InterfaceLanguageProvider, UiText, type InterfaceLanguage } from "./i18n/InterfaceLanguage";

const wikiDirection = "One Wikidata record links multiple IGDB game IDs; a unique game or edition match has not been verified.";
const igdbDirection = "One IGDB record carries multiple incompatible Wikidata QID edges.";

it.each([
  ["en", wikiDirection, igdbDirection],
  ["zh-CN", "同一 Wikidata 记录关联了多个 IGDB 游戏编号，尚未核实唯一的游戏或版本匹配。", "IGDB 记录关联了多个相互冲突的 Wikidata 编号。"],
  ["zh-TW", "同一 Wikidata 記錄關聯了多個 IGDB 遊戲編號，尚未核實唯一的遊戲或版本匹配。", "IGDB 記錄關聯了多個相互衝突的 Wikidata 編號。"]
] as const)("keeps both identity conflict directions distinct in %s", (language, wiki, igdb) => {
  render(<InterfaceLanguageProvider initialLanguage={language as InterfaceLanguage}>
    <p><UiText text={wikiDirection} /></p>
    <p><UiText text={igdbDirection} /></p>
  </InterfaceLanguageProvider>);
  expect(screen.getByText(wiki)).toBeVisible();
  expect(screen.getByText(igdb)).toBeVisible();
});
