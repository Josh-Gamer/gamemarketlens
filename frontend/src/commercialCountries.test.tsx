import { fireEvent, render, screen, within } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import fixture from "./test/commercialCountriesFixture.json";
import { commercialGuard } from "./commercialWire";
import { countryOutcome } from "./commercialCountries";
import { CommercialCountryReader, countryTitle } from "./CommercialCountryReader";
import { CommercialEvidenceSection, CommercialSection } from "./CommercialReader";
import type { ReportLanguage } from "./reportLanguage";

const fresh = () => {
  const value: unknown = structuredClone(fixture);
  const guard = commercialGuard(fixture.report_id, fixture.original_sha256);
  if (!guard(value) || !value.commercial) throw new Error("Backend country fixture rejected");
  return value.commercial;
};
it("accepts the typed backend fixture and retains exact decimals and true zero", () => {
  const countries = fresh().phases[0].material!.subjects[0].countries!;
  expect(countries.outcome.rows[0].percentage).toBe("20.125");
  expect(countries.outcome.rows[1].percentage).toBe("0");
});
it.each(["total", "source", "duplicate", "meaning", "index", "count", "precision"])(
  "rejects malformed country %s without relaxing the reader boundary", change => {
    const value = fresh(), subject = value.phases[0].material!.subjects[0], countries = subject.countries!;
    if (change === "total") countries.outcome.rows[0].percentage = "100";
    if (change === "source") countries.source_id = "s-gamalytic-999";
    if (change === "duplicate") countries.outcome.rows[1].source_code = "US";
    if (change === "meaning") Object.assign(countries.outcome, { population: "sales" });
    if (change === "index") countries.outcome.rows[0].source_index = 9;
    if (change === "count") countries.outcome.returned_count = 9;
    if (change === "precision") countries.outcome.rows[0].percentage = "1E-19";
    expect(commercialGuard(fixture.report_id)({ ...fixture, commercial: value })).toBe(false);
  });
it("does not round an excessive decimal total back to 100", () => {
  const value = fresh().phases[0].material!.subjects[0].countries!.outcome;
  value.rows = [{ source_index: 0, source_code: "US", percentage: "100" },
    { source_index: 1, source_code: "CN", percentage: "1E-18" }];
  value.returned_count = 2;
  expect(countryOutcome(value)).toBe(false);
  value.rows[0].percentage = "99.999999999999999999";
  expect(countryOutcome(value)).toBe(true);
});
it.each<ReportLanguage>(["en", "zh-CN", "zh-TW"])("reads %s country shares with exact evidence and return", language => {
  const value = fresh(), inspect = vi.fn(), back = vi.fn();
  const countries = value.phases[0].material!.subjects[0].countries!;
  const body = render(<CommercialSection state={{ data: { ...fixture, commercial: value }, busy: false, unconfirmed: false, canRead: true, refresh: async () => {} }} language={language} onInspect={inspect} />);
  fireEvent.click(screen.getByText(countryTitle(language), { selector: "summary" }));
  const table = screen.getByRole("table");
  expect(within(table).getAllByRole("row")).toHaveLength(11);
  expect(within(table).getByText("20.13%")).toBeVisible();
  expect(within(table).getByText("0%")).toBeVisible();
  const details = table.closest("details")!;
  fireEvent.click(within(details).getByRole("button"));
  expect(inspect).toHaveBeenCalledWith(countries.evidence_id);
  body.unmount();
  const evidence = render(<CommercialEvidenceSection value={value} language={language} prefix="test" onReturn={back} />);
  const exact = document.getElementById("test-commercial-evidence-" + countries.evidence_id)!;
  expect(within(exact).getByText("20.125%")).toBeVisible();
  fireEvent.click(within(exact).getByRole("button"));
  expect(back).toHaveBeenCalledOnce();
  evidence.unmount();
});
it("explains local exclusions and missing distribution without a false zero", () => {
  const value = fresh().phases[0].material!.subjects[0].countries!;
  value.outcome.rows = [value.outcome.rows[0]];
  value.outcome.omissions = [{ source_index: 1, reason: "invalid_percentage" }];
  value.outcome.state = "partial"; value.outcome.returned_count = 2;
  expect(countryOutcome(value.outcome)).toBe(true);
  const page = render(<CommercialCountryReader value={value} language="en" />);
  expect(screen.getByText(/Excluded country entries: 1/)).toBeVisible();
  page.unmount();
  value.outcome.rows = []; value.outcome.omissions = []; value.outcome.state = "unavailable";
  value.outcome.reason = "null"; value.outcome.returned_count = null;
  expect(countryOutcome(value.outcome)).toBe(true);
  render(<CommercialCountryReader value={value} language="en" />);
  expect(screen.queryByRole("table")).toBeNull();
  expect(screen.getByText("This snapshot contains no country distribution.")).toBeVisible();
});
