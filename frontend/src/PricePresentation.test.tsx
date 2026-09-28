import { render, screen } from "@testing-library/react";
import { expect, it } from "vitest";
import { JointPrices, jointFactText } from "./JointEvidence";
import { InterfaceLanguageProvider } from "./i18n/InterfaceLanguage";
import { jointFixture } from "./test/jointFixture";

it.each(["en", "zh-CN"] as const)("formats all structured joint prices without changing evidence in %s", language => {
  const value = jointFixture();
  const before = JSON.stringify(value);
  render(<InterfaceLanguageProvider initialLanguage={language}><JointPrices value={value} /></InterfaceLanguageProvider>);
  expect(screen.getAllByText("USD 89.12")).toHaveLength(2);
  expect(screen.getAllByText("USD 100.00")).toHaveLength(2);
  expect(screen.queryByText(/89\.123456789012/)).not.toBeInTheDocument();
  const offer = value.report.structured_facts.find(fact => fact.kind === "offer")!;
  expect(jointFactText(offer)).toContain("USD 89.12; observed");
  expect(JSON.stringify(value)).toBe(before);
});
