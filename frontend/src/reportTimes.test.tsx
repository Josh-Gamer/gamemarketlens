import { render } from "@testing-library/react";
import { expect, it } from "vitest";
import { JointCoverage, JointPrices } from "./JointEvidence";
import { InterfaceLanguageProvider } from "./i18n/InterfaceLanguage";
import { ReportTime } from "./presentation/ReportTime";
import { utcNoteTimestamps, utcTimeLabel } from "./presentation/format";
import { jointFixture } from "./test/jointFixture";

it.each([
  ["2026-10-12T04:37:22.897687Z", "2026-10-12 04:37:22 UTC"],
  ["2026-10-12T00:37:22.897687-04:00", "2026-10-12 04:37:22 UTC"],
  ["2026-10-12T00:07:22+05:45", "2026-10-11 18:22:22 UTC"],
  ["2026-10-12", "2026-10-12"],
  ["2026-10-12T04:37:22", "2026-10-12T04:37:22"],
  ["unknown", "unknown"], ["2026-13-12T04:37:22Z", "2026-13-12T04:37:22Z"]
])("keeps source instants UTC without inventing a zone: %s", (value, expected) => {
  expect(utcTimeLabel(value)).toBe(expected);
});

it.each(["en", "zh-CN", "zh-TW"] as const)("retains original precision while rendering UTC in %s", language => {
  const value = "2026-10-12T04:37:22.897687Z";
  const view = render(<InterfaceLanguageProvider initialLanguage={language}><ReportTime value={value} /></InterfaceLanguageProvider>);
  const time = view.container.querySelector("time")!;
  expect(time).toHaveTextContent("2026-10-12 04:37:22 UTC");
  expect(time).toHaveAttribute("datetime", value);
  expect(time).toHaveAttribute("title", value);
});

it("formats owned figure scope but does not alter a locator or date-only value", () => {
  const note = "Windows / 2026-10-12T04:37:22.897687Z";
  expect(utcNoteTimestamps(note)).toBe("Windows / 2026-10-12 04:37:22 UTC");
  expect(utcNoteTimestamps("https://example.test/2026-10-12T04:37:22Z")).toBe("https://example.test/2026-10-12T04:37:22Z");
  expect(utcNoteTimestamps("Observed 2026-10-12")).toBe("Observed 2026-10-12");
});
it("formats collection and price source fields without mutating saved evidence", () => {
  const value = jointFixture(), before = JSON.stringify(value);
  const view = render(<><JointCoverage outcomes={value.outcomes} /><JointPrices value={value} /></>);
  const times = [...view.container.querySelectorAll("time")];
  expect(times.length).toBeGreaterThan(5);
  for (const time of times) {
    expect(time.textContent).toMatch(/ UTC$/);
    expect(time).toHaveAttribute("title", time.getAttribute("datetime"));
    expect(time.textContent).not.toMatch(/\.\d{3,}/);
  }
  expect(JSON.stringify(value)).toBe(before);
});
