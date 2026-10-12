import { fireEvent, render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { LibraryReportRow } from "./components/LibraryReportRow";
import { InterfaceLanguageProvider, useInterfaceLanguage } from "./i18n/InterfaceLanguage";
import { libraryTimeLabel } from "./presentation/format";
import { protectedReportSummary } from "./reportWorkflow";
import { jointDetail, jointFixture } from "./test/jointFixture";

it.each([
  ["2026-10-12T04:37:22.897687Z", "Asia/Shanghai", "Oct 12, 2026", "12:37:22", "GMT+8"],
  ["2026-10-12T04:37:22.897687Z", "America/Los_Angeles", "Oct 11, 2026", "21:37:22", "GMT-7"],
  ["2026-01-12T04:37:22Z", "America/Los_Angeles", "Jan 11, 2026", "20:37:22", "GMT-8"],
  ["2026-10-12T04:37:22Z", "Asia/Kathmandu", "Oct 12, 2026", "10:22:22", "GMT+5:45"]
])("preserves a saved instant across date, DST and fractional offsets: %s / %s", (value, zone, date, clock, offset) => {
  const text = libraryTimeLabel(value, "en", true, zone);
  expect(text).toContain(date); expect(text).toContain(clock); expect(text).toContain(offset);
  expect(libraryTimeLabel(value, "en", false, zone)).not.toContain(clock);
});

it("retains an invalid timestamp instead of inventing a time", () => {
  expect(libraryTimeLabel("unknown", "en")).toBe("unknown");
});

it("updates library display language while preserving exact UTC values and making no report operation", () => {
  const report = { ...protectedReportSummary(jointDetail(jointFixture()).summary),
    savedAt: "2026-10-12T04:37:22.897687Z", generatedAt: "2026-10-12T04:36:56.395700Z" };
  const onOpen = vi.fn(), onDelete = vi.fn();
  function Languages() {
    const { setLanguage } = useInterfaceLanguage();
    return <>{(["en", "zh-CN", "zh-TW"] as const).map(language =>
      <button key={language} onClick={() => setLanguage(language)}>{language}</button>)}</>;
  }
  const view = render(<InterfaceLanguageProvider initialLanguage="en"><Languages />
    <LibraryReportRow report={report} selected={false} disabled={false} visualsActive={false}
      onOpen={onOpen} onDelete={onDelete} registerOpener={() => undefined} />
  </InterfaceLanguageProvider>);
  fireEvent.click(screen.getByText("Dates & report lineage"));
  for (const language of ["en", "zh-CN", "zh-TW"] as const) {
    fireEvent.click(screen.getByRole("button", { name: language }));
    const times = view.container.querySelectorAll("time");
    expect(times).toHaveLength(3);
    [report.savedAt, report.savedAt, report.generatedAt].forEach((value, index) => {
      expect(times[index]).toBeVisible();
      expect(times[index]).toHaveAttribute("datetime", value);
      expect(times[index]).toHaveAttribute("title", value);
      expect(times[index]).toHaveTextContent(libraryTimeLabel(value, language, index > 0));
    });
  }
  expect(onOpen).not.toHaveBeenCalled(); expect(onDelete).not.toHaveBeenCalled();
});
