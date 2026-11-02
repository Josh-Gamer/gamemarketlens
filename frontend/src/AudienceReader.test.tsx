import { fireEvent, render, screen, within } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { AudienceSection, AudienceEvidenceSection, audienceSubjects } from "./AudienceReader";
import { AudienceLanguageTable, languageGroups, languageTitle } from "./AudienceLanguageTable";
import { audienceReaderFixture } from "./test/audienceReaderFixture";
import { CommercialSection } from "./CommercialReader";

it.each(["en", "zh-CN", "zh-TW"] as const)("pairs %s geography with explicit support types and source evidence", language => {
  const data = audienceReaderFixture(), inspect = vi.fn(), country = vi.fn();
  render(<AudienceSection value={data.commercial!} language={language} onInspect={inspect} onCountry={country} />);
  const table = within(screen.getByRole("article")).getByRole("table", { name: languageTitle(language) });
  expect(within(table).getAllByRole("row")).toHaveLength(4);
  const english = within(table).getByRole("rowheader", { name: /English/ }).closest("tr")!;
  expect(within(english).getAllByRole("cell").map(cell => cell.textContent)).toEqual(
    language === "en" ? ["Listed", "Listed", "Not listed"] : ["已列出", "已列出", "未列出"]);
  const french = within(table).getByRole("rowheader", { name: /French/ }).closest("tr")!;
  expect(french.textContent).toContain("Voice");
  expect(within(french).getAllByRole("cell").map(cell => cell.textContent)).toEqual(
    Array(3).fill(language === "en" ? "Not listed" : "未列出"));
  expect(screen.getByText("20.13%")).toBeVisible();
  expect(screen.getByText("0%")).toBeVisible();
  expect(screen.getByText(language === "en" ? /Excluded source entries: 1/ :
    language === "zh-CN" ? /1 条来源记录未收录/ : /1 條來源紀錄未收錄/)).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: /\[L1\]/ }));
  expect(inspect).toHaveBeenCalledWith("subject-0");
  fireEvent.click(screen.getByRole("button", { name: /\[G/ }));
  expect(country).toHaveBeenCalledWith(data.commercial!.phases[0].material!.subjects[0].countries!.evidence_id);
});

it("preserves independent language evidence when commercial collection is absent", () => {
  const data = audienceReaderFixture(), value = data.commercial!;
  value.phases = value.phases.map(phase => ({ ...phase, state: "not_saved", material: null }));
  render(<AudienceSection value={value} language="en" onInspect={vi.fn()} onCountry={vi.fn()} />);
  expect(within(screen.getByRole("article")).getByRole("table", { name: "Listed language support" })).toBeVisible();
  expect(screen.getAllByText(/No usable saved distribution/)[0]).toBeVisible();
  expect(screen.queryByRole("button", { name: /Read country evidence/ })).toBeNull();
});

it("withholds language material without hiding independent country values or leaking a false negative", () => {
  const data = audienceReaderFixture(), value = data.commercial!;
  const subject = value.audience!.material!.subjects[0];
  Object.assign(subject, { state: "withheld", source: null, coverage: null });
  render(<AudienceSection value={value} language="en" onInspect={vi.fn()} onCountry={vi.fn()} />);
  expect(screen.getByText("20.13%")).toBeVisible();
  expect(screen.getByText(/not available for this reading use/)).toBeVisible();
  const target = within(screen.getByRole("article"));
  expect(target.queryByRole("button", { name: /Read language evidence/ })).toBeNull();
  expect(target.queryByRole("table", { name: "Listed language support" })).toBeNull();
});

it("does not duplicate country tables in the commercial chapter of a paired report", () => {
  const data = audienceReaderFixture();
  render(<CommercialSection state={{ data, busy: false, unconfirmed: false, canRead: true,
    refresh: async () => undefined }} language="en" onInspect={vi.fn()} />);
  expect(screen.queryByText("20.13%")).toBeNull();
  expect(screen.getByText(/1.25 hours/)).toBeVisible();
});

it("keeps exact relation positions, identities and exclusions in the evidence appendix", () => {
  const value = audienceReaderFixture().commercial!, back = vi.fn();
  const page = render(<AudienceEvidenceSection value={value} language="en" prefix="reader" onReturn={back} />);
  const evidence = within(page.container.querySelector("#reader-audience-evidence-subject-0") as HTMLElement);
  fireEvent.click(evidence.getByText("Exact saved relations and excluded entries"));
  expect(evidence.getByText("/language_supports/3")).toBeVisible();
  expect(evidence.getByText("/language_supports/4")).toBeVisible();
  expect(evidence.getByText(/Different game/)).toBeVisible();
  expect(evidence.getByRole("link")).toHaveAttribute("href", value.audience!.material!.subjects[0].source!.url);
  expect(evidence.getByText(/Voice · ID 99/)).toBeVisible();
  fireEvent.click(evidence.getByRole("button", { name: "Return to audience and languages" }));
  expect(back).toHaveBeenCalledOnce();
});

it("retains all 192 relations as 64 complete language rows without grouping distinct language IDs by name", () => {
  const coverage = audienceReaderFixture().commercial!.audience!.material!.subjects[0].coverage!;
  const base = coverage.rows[0];
  coverage.rows = Array.from({ length: 192 }, (_, index) => ({
    ...base, id: index + 1, source_index: index,
    language: { id: Math.floor(index / 3) + 1, name: "Same source name", native_name: null, locale: null },
    language_support_type: { id: index % 3 + 1, name: ["Interface", "Subtitles", "Audio"][index % 3] }
  }));
  coverage.state = "available"; coverage.omissions = []; coverage.returned_count = 192;
  expect(languageGroups(coverage.rows)).toHaveLength(64);
  render(<AudienceLanguageTable coverage={coverage} language="en" />);
  expect(within(screen.getByRole("table")).getAllByRole("row")).toHaveLength(65);
  expect(screen.getAllByRole("cell")).toHaveLength(192);
  expect(screen.getAllByRole("cell").every(cell => cell.textContent === "Listed")).toBe(true);
});

it("reads explicit support labels regardless of letter case without rewriting retained rows", () => {
  const coverage = audienceReaderFixture().commercial!.audience!.material!.subjects[0].coverage!;
  coverage.rows.forEach(row => { row.language_support_type.name = row.language_support_type.name.toLowerCase(); });
  const before = JSON.stringify(coverage);
  render(<AudienceLanguageTable coverage={coverage} language="en" />);
  const table = within(screen.getByRole("table"));
  const english = table.getByRole("rowheader", { name: /English/ }).closest("tr")!;
  expect(within(english).getAllByRole("cell").map(cell => cell.textContent)).toEqual(["Listed", "Listed", "Not listed"]);
  expect(table.getByRole("rowheader", { name: /French/ })).toHaveTextContent("voice");
  expect(JSON.stringify(coverage)).toBe(before);
});

it("joins matching subject IDs, never matching titles or array positions", () => {
  const value = audienceReaderFixture().commercial!;
  value.audience!.material!.subjects.reverse();
  const rows = audienceSubjects(value);
  expect(rows.find(row => row.id === "subject-0")?.commercial?.countries).toBeDefined();
  expect(rows.filter(row => row.id !== "subject-0").every(row => !row.commercial)).toBe(true);
});

it.each(["not_returned", "projection_too_large", "no_valid_rows"] as const)("explains %s without unsupported marks", reason => {
  const coverage = audienceReaderFixture().commercial!.audience!.material!.subjects[0].coverage!;
  Object.assign(coverage, { state: "unavailable", rows: [], omissions: [], reason });
  render(<AudienceLanguageTable coverage={coverage} language="en" />);
  expect(screen.queryByRole("table")).toBeNull();
  expect(screen.getByText(reason === "not_returned" ? /supplied no language list/ :
    reason === "projection_too_large" ? /no shortened list is presented/ : /No usable language entries/)).toBeVisible();
});
