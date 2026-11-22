import { fireEvent, render, screen, within } from "@testing-library/react";
import { expect, it } from "vitest";
import { isJointReport, type JointReportExport } from "../jointReport";
import root from "../test/joint-root.json";
import { InterfaceLanguageProvider } from "../i18n/InterfaceLanguage";
import { SectionNotes } from "./JointSectionNotes";
import { hasBaseObservationGap, sectionNotes, sectionStatus } from "./sectionNotes";

function fixture(): JointReportExport {
  const value: unknown = structuredClone(root);
  if (!isJointReport(value)) throw new Error("Invalid strict fixture");
  return value;
}
it("keeps all original notes unchanged and discloses retained versus cited samples", () => {
  const value = fixture(), before = JSON.stringify(value);
  const section = { ...value.report.sections.find(s => s.section_id === "player_feedback_themes")!, limitation: "Exact original note." };
  const notes = sectionNotes(value, section);
  const english = notes.find(note => note.text.startsWith("English positive:"))!;
  const retained = value.report.structured_facts.filter(f => f.stream === "steam_reviews" && f.language === "english" && f.polarity === "positive");
  const cited = new Set(value.report.report_claims.flatMap(c => c.fact_ids));
  expect(english.values).toEqual({ retained: retained.length, cited: retained.filter(f => cited.has(f.fact_id)).length });
  expect(notes.map(n => n.text).join(" ")).toContain("not an overall approval rate");
  expect(JSON.stringify(value)).toBe(before);
  expect(sectionStatus({ ...section, status: "available" })).toBe("Evidence available");
  expect(sectionStatus({ ...section, status: "insufficient_evidence" })).toBe("insufficient evidence");
});
it.each(["zh-CN", "zh-TW"] as const)("starts collapsed and keeps exact original text accessible in %s", language => {
  const value = fixture();
  const section = { ...value.report.sections.find(s => s.section_id === "professional_critic_evaluation")!, limitation: "Original untouched note: precision and unknowns." };
  const { container } = render(<InterfaceLanguageProvider initialLanguage={language}><SectionNotes value={value} section={section} /></InterfaceLanguageProvider>);
  const outer = container.querySelector("details")!;
  expect(outer.open).toBe(false);
  const summary = within(outer).getByText(language === "zh-CN" ? "证据限制与待核查事项" : "證據限制與待查證事項");
  fireEvent.click(summary);
  expect(outer.open).toBe(true);
  const original = within(outer).getByText(language === "zh-CN" ? "查看原始保存说明" : "查看原始儲存說明");
  fireEvent.click(original);
  expect(screen.getByText(section.limitation)).toBeVisible();
  expect(within(outer).getByText(/百分制/)).toBeVisible();
});
it.each([
  ["en", "The findings above cite their sources. The original report recorded no separate observations for this chapter."],
  ["zh-CN", "本章分析的依据见结论旁的引用。原始报告没有为本章单列来源观察。"],
  ["zh-TW", "本章分析的依據見結論旁的引用。原始報告沒有為本章單列來源觀察。"],
] as const)("keeps a base coverage gap distinct from cited analysis in %s", (language, explanation) => {
  const value = fixture(), section = value.report.sections.find(s => s.section_id === "competitor_comparison")!;
  expect(hasBaseObservationGap(section)).toBe(true);
  expect(hasBaseObservationGap({ ...section, status: "source_unavailable" })).toBe(false);
  expect(hasBaseObservationGap({ ...section, limitation: "Other saved limit." })).toBe(false);
  expect(hasBaseObservationGap({ ...section, claim_ids: ["claim-1"] })).toBe(false);
  const view = (citedBaseGap: boolean) => <InterfaceLanguageProvider initialLanguage={language}>
    <SectionNotes value={value} section={section} citedBaseGap={citedBaseGap} />
  </InterfaceLanguageProvider>;
  const { rerender } = render(view(true));
  expect(screen.getByText(explanation)).toBeInTheDocument();
  expect(screen.getByText(section.limitation!).closest("details")?.parentElement?.closest("details")).toBeTruthy();
  rerender(view(false));
  expect(screen.queryByText(explanation)).toBeNull();
  expect(screen.getByText(section.limitation!)).toBeInTheDocument();
});
it("does not replace unavailable or unrecognized notes with invented sample details", () => {
  const value = fixture();
  const section = { ...value.report.sections.find(s => s.section_id === "game_profile")!, limitation: "No date evidence." };
  expect(sectionNotes(value, section)).toEqual([]);
  render(<SectionNotes value={value} section={section} />);
  expect(screen.getByText("No date evidence.")).toBeInTheDocument();
  expect(sectionNotes(value, { ...section, limitation: null })).toEqual([]);
});
