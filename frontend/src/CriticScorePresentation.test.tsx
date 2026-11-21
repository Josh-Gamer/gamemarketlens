import { render } from "@testing-library/react";
import { expect, it } from "vitest";
import { InterfaceLanguageProvider } from "./i18n/InterfaceLanguage";
import { JointCritic } from "./JointEvidence";
import { JointReaderClaim } from "./presentation/JointReaderClaim";
import { OpenCriticEvidence } from "./ProfessionalCriticEvidence";
import { isOpenCriticRunData } from "./opencriticEvidence";
import { jointFixture } from "./test/jointFixture";
import legacyFixture from "./test/opencritic_root_synthetic.json";

it.each(["en", "zh-CN", "zh-TW"] as const)("describes only dated saved reviews in %s", language => {
  const value = jointFixture();
  const evidence = value.critic_evidence!;
  evidence.selection.high = [];
  evidence.selection.low = [];
  const row = evidence.projection.reviews[0];
  const content = () => <InterfaceLanguageProvider initialLanguage={language}>
    <JointCritic value={value} />
  </InterfaceLanguageProvider>;
  const { container, rerender } = render(content());
  const datesIn = (dates: (string | null)[]) => {
    evidence.projection.reviews = dates.map(published_date => ({ ...row, published_date }));
    const before = JSON.stringify(evidence);
    rerender(content());
    expect(JSON.stringify(evidence)).toBe(before);
    return container.textContent!;
  };
  const span = datesIn(["2024-01-02", null, "2021-05-06"]);
  expect(span).toContain("2021-05-06 – 2024-01-02");
  expect(span).toContain({ en: "2/3 dated", "zh-CN": "3 条中有 2 条", "zh-TW": "3 則中有 2 則" }[language]);
  const sameDay = datesIn(["2024-01-02", "2024-01-02"]);
  expect(sameDay).toContain("2024-01-02");
  expect(sameDay).not.toContain("2024-01-02 –");
  const undated = { en: "no recorded publication dates", "zh-CN": "均未注明发布日期", "zh-TW": "均未註明發表日期" }[language];
  expect(datesIn([null])).toContain(undated);
  expect(datesIn([])).not.toContain(undated);
});

it.each(["en", "zh-CN", "zh-TW"] as const)("renders supplier scores consistently in %s without changing saved evidence", language => {
  const value = jointFixture();
  const fact = value.report.structured_facts.find(row => row.kind === "critic_entry")!;
  const claim = value.report.report_claims.find(row => row.fact_ids[0] === fact.fact_id)!;
  const row = value.critic_evidence!.projection.reviews[Number(fact.locator.split("/")[2])];
  Object.assign(row, { original_numeric_score: "87", normalized_score: "87", score_base: "1",
    score_format_short_name: "x%", score_format_name: "Percent" });
  const legacy: unknown = structuredClone(legacyFixture);
  if (!isOpenCriticRunData(legacy)) throw new Error("Invalid synthetic legacy report");
  const evidence = legacy.json_export.critic_evidence;
  const quote = evidence.facts.find(item => item.classification === "quotation")!;
  if (quote.classification !== "quotation") throw new Error("Missing quotation");
  Object.assign(evidence.source.projection.reviews[Number(quote.pointer.split("/")[2])], {
    original_numeric_score: "87", normalized_score: "87", score_base: "1",
    score_decimals: 0, score_format_short_name: "x%", score_format_name: "Percent"
  });
  const before = JSON.stringify({ value, evidence });
  const { container } = render(<InterfaceLanguageProvider initialLanguage={language}>
    <section data-testid="reader"><JointReaderClaim value={value} claim={claim} /></section>
    <section data-testid="critic"><JointCritic value={value} /></section>
    <section data-testid="legacy"><OpenCriticEvidence evidence={evidence} /></section>
  </InterfaceLanguageProvider>);
  for (const testId of ["reader", "critic", "legacy"]) {
    const text = container.querySelector(`[data-testid="${testId}"]`)!.textContent;
    expect(text).toContain("87%");
    expect(text).not.toContain("87 x%");
    expect(text).not.toContain("87 / 1");
  }
  expect(JSON.stringify({ value, evidence })).toBe(before);
});
