import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { CapabilityRows, ProviderStatusRows } from "./GameMatchTechnicalPreviewWorkspace";
import { createGameIdentityMatchResolveData } from "./test/gameIdentityMatchFixture";
import type { ProviderStatus } from "./gameIdentityMatches";
import { InterfaceLanguageProvider, translateUi } from "./i18n/InterfaceLanguage";
import chip from "./styles/shared/chip.module.css";

const disabled: ProviderStatus & { message: string } = {
  provider: "wikidata", status: "unavailable", record_count: 0,
  warning_categories: [], error_category: "identity_configuration",
  message: "Wikidata is disabled for this source scope."
};

describe("source status meaning", () => {
  it("describes the active joint route instead of the retired profile route", () => {
    const data = createGameIdentityMatchResolveData();
    const match = data.matches[0]!;
    const records = data.provider_records.filter(record => match.member_record_ids.includes(record.record_id));
    const { rerender } = render(<CapabilityRows match={match} records={records} joint />);
    expect(screen.getByText("Select to verify this game's source identity. A report requires at least one substantive evidence stream.")).toBeVisible();
    expect(screen.queryByText(match.capabilities.runtime_report_explanation)).not.toBeInTheDocument();
    expect(screen.getByText("Current runtime report supported").closest("div")?.querySelector("strong")).toHaveTextContent("Pending verification");
    const wikiOnly = { ...match, capabilities: { ...match.capabilities,
      source_coverage_available: ["wikidata" as const] } };
    const wikiRecords = records.filter(record => record.provider === "wikidata");
    rerender(<CapabilityRows match={wikiOnly} records={wikiRecords} joint />);
    expect(screen.getByText("This result does not yet have a supported, verifiable game identity. A similar title alone is not enough.")).toBeVisible();
    expect(screen.getByText("Current runtime report supported").closest("div")?.querySelector("strong")).toHaveTextContent("No");
    rerender(<CapabilityRows match={wikiOnly} records={wikiRecords} canonicalSources={["Wikidata"]} joint />);
    expect(screen.getByText("Current runtime report supported").closest("div")?.querySelector("strong")).toHaveTextContent("Pending verification");
    expect(screen.getByText("Report generation ready").closest("div")?.querySelector("strong")).toHaveTextContent("No");
    rerender(<CapabilityRows match={wikiOnly} canonicalSources={["Wikidata"]} joint />);
    expect(screen.getByText("Current runtime report supported").closest("div")?.querySelector("strong")).toHaveTextContent("No");
  });

  it("renders an unqueried source as neutral configuration information in Chinese", () => {
    render(<InterfaceLanguageProvider initialLanguage="zh-CN">
      <ProviderStatusRows statuses={[disabled]} />
    </InterfaceLanguageProvider>);
    expect(screen.getByText("本次搜索未启用")).toHaveClass(chip.neutral);
    expect(screen.getByText("本次未查询该来源，仍可使用其他可用来源。")).toBeVisible();
    expect(screen.queryByText(disabled.message)).not.toBeInTheDocument();
  });

  it.each(["zh-CN", "zh-TW"] as const)("distinguishes empty matches from processing failure in %s", language => {
    const { rerender } = render(<InterfaceLanguageProvider initialLanguage={language}>
      <ProviderStatusRows statuses={[{ ...disabled, status: "empty", error_category: null }]} />
    </InterfaceLanguageProvider>);
    const empty = "No matches for this search term. This does not mean the source has no record of the game. Try another known name or alias.";
    const invalid = "This source returned data that could not be validated. This is a source-processing problem, not a restriction on this game. Results from other sources remain visible.";
    expect(screen.getByText(translateUi(empty, language))).toBeVisible();
    rerender(<InterfaceLanguageProvider initialLanguage={language}>
      <ProviderStatusRows statuses={[{ ...disabled, status: "failed", error_category: "identity_response_invalid" }]} />
    </InterfaceLanguageProvider>);
    expect(screen.getByText(translateUi(invalid, language))).toBeVisible();
    expect(screen.queryByText(translateUi(empty, language))).not.toBeInTheDocument();
  });

  it("preserves an actual provider failure and its explanation", () => {
    render(<ProviderStatusRows statuses={[{
      ...disabled, error_category: "identity_upstream",
      message: "Wikidata could not be reached."
    }]} />);
    expect(screen.getByText("unavailable")).toHaveClass(chip.error);
    expect(screen.getByText("Wikidata could not be reached.")).toBeVisible();
    expect(screen.queryByText("Not enabled for this search")).not.toBeInTheDocument();
  });

  it("does not announce a disabled source while a new search is still pending", () => {
    render(<ProviderStatusRows searching statuses={[disabled]} />);
    expect(screen.getByText("Searching")).toHaveClass(chip.neutral);
    expect(screen.queryByText("Not enabled for this search")).not.toBeInTheDocument();
    expect(screen.queryByText(disabled.message)).not.toBeInTheDocument();
  });

  it("translates preparation copy with the whitespace preserved by UiText", () => {
    expect(translateUi(" Game identity verified", "zh-CN")).toBe(" 游戏身份已核验");
    expect(translateUi("Save up to five reports per account, kept until you delete them.", "zh-CN")).toBe("每个账号最多保存 5 份报告，保留至手动删除。");
    expect(translateUi("Identity verification valid until", "zh-CN")).toBe("本次游戏身份核验有效至");
    expect(translateUi("No verified binding", "zh-CN")).toBe("未建立可核验关联");
  });
});
