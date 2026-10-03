import { render, screen } from "@testing-library/react";
import { expect, it } from "vitest";
import { InterfaceLanguageProvider } from "./i18n/InterfaceLanguage";
import { JointReaderClaim } from "./presentation/JointReaderClaim";
import { jointFixture } from "./test/jointFixture";

it.each(["en", "zh-CN"] as const)("projects typed summaries without changing originals in %s", language => {
  const value = jointFixture();
  const before = JSON.stringify(value);
  const { container } = render(<InterfaceLanguageProvider initialLanguage={language}>
    {value.report.report_claims.map(claim => <div key={claim.claim_id}>
      <JointReaderClaim value={value} claim={claim} />
    </div>)}
  </InterfaceLanguageProvider>);
  for (const fact of value.report.structured_facts) {
    if (["critic_entry", "offer"].includes(fact.kind)) expect(container.textContent).not.toContain(fact.statement);
  }
  const opinion = value.report.report_claims.find(claim => claim.classification === "analysis_inference")!;
  expect(screen.getByText(opinion.statement)).toBeInTheDocument();
  expect(container.textContent).toContain("USD 89.12");
  expect(container.textContent).not.toContain("89.123456789012");
  expect(container.textContent).toContain(language === "en" ? "No checkout guarantee" : "不保证结算价");
  expect(container.textContent).toContain(language === "en" ? "High/low are score order" : "高／低指评分顺序");
  expect(JSON.stringify(value)).toBe(before);
});

it("uses the original score format and a bounded fallback without parsing prose", () => {
  const value = jointFixture();
  const fact = value.report.structured_facts.find(row => row.kind === "critic_entry")!;
  const claim = value.report.report_claims.find(row => row.fact_ids[0] === fact.fact_id)!;
  const index = value.critic_evidence!.projection.reviews.findIndex((_, i) => fact.locator === `/reviews/${i}`);
  // Isolated reader boundary: a typed five-point row, never a reparsed claim string.
  Object.assign(value.critic_evidence!.projection.reviews[index], {
    original_numeric_score: "4", normalized_score: "80", score_base: "20",
    score_format_short_name: "x / 5", score_format_name: "Five-point"
  });
  const wrap = () => <InterfaceLanguageProvider initialLanguage="en">
    <JointReaderClaim value={value} claim={claim} />
  </InterfaceLanguageProvider>;
  const { container, rerender } = render(wrap());
  expect(container.textContent).toContain("4 / 5");
  expect(container.textContent).not.toContain("4 x / 5");
  expect(container.textContent).not.toContain("4 / 20");
  fact.locator = "/reviews/999";
  rerender(wrap());
  expect(container.textContent).toContain("Reader presentation is limited");
  expect(container.textContent).toContain(fact.fact_id);
  expect(container.textContent).not.toContain(claim.statement);
});
