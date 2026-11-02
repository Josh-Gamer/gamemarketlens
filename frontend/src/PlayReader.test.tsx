import { fireEvent, render, screen, within } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { PlaySection, PlayEvidence, playTitle } from "./PlayReader";
import { playCoverage, playGroups } from "./playWire";
import { commercialGuard } from "./commercialWire";
import { playReaderFixture } from "./test/playReaderFixture";

it.each(["en", "zh-CN", "zh-TW"] as const)("makes %s mode, co-op and total ceilings readable without merging platforms", language => {
  const data = playReaderFixture(), inspect = vi.fn();
  render(<PlaySection value={data.commercial!} language={language} onInspect={inspect} />);
  expect(screen.getByRole("heading", { name: playTitle(language) })).toBeVisible();
  const table = within(screen.getByRole("table", { name: "PC" }));
  const rows = table.getAllByRole("row");
  expect(rows).toHaveLength(3);
  expect(rows[1].textContent).toContain(language === "en" ? "2 players" : "2 人");
  expect(rows[1].textContent).toContain(language === "en" ? "4 players" : "4 人");
  expect(rows[2].textContent).toContain(language === "en" ? "8 players" : "8 人");
  expect(rows[2].textContent).toContain(language === "en" ? "16 players" : "16 人");
  const other = screen.getByRole("table", { name: "PlayStation 4" });
  expect(other.textContent).toContain(language === "en" ? "Not supplied" : "未提供");
  expect(other.textContent).not.toMatch(/0 players|0 人/);
  fireEvent.click(screen.getByRole("button", { name: /\[L1\]/ }));
  expect(inspect).toHaveBeenCalledWith("subject-0");
  expect(screen.queryByText("/multiplayer_modes/0")).toBeNull();
});

it("retains exact zero and false fields, omissions and positions only in expandable evidence", () => {
  const play = playReaderFixture().commercial!.audience!.material!.subjects[0].multiplayer!;
  play.state = "partial"; play.returned_count = 3;
  play.omissions = [{ source_index: 2, reason: "conflicting_platform" }];
  render(<PlayEvidence value={play} language="en" />);
  expect(screen.getByText("/multiplayer_modes/1")).not.toBeVisible();
  fireEvent.click(screen.getByText("Exact saved play records"));
  const row = screen.getByText("/multiplayer_modes/1").closest("li")!;
  expect(within(row).getByText("offlinecoopmax").parentElement?.nextElementSibling?.textContent).toBe("0");
  expect(within(row).getByText("offlinecoop").parentElement?.nextElementSibling?.textContent).toBe("false");
  expect(screen.getByText(/Conflicting platform records/)).toBeVisible();
});

it("groups only equal platform IDs and keeps unknown platforms and duplicate labels separate", () => {
  const p = playReaderFixture().commercial!.audience!.material!.subjects[0].multiplayer!;
  p.rows.push({ ...structuredClone(p.rows[0]), id: 73, source_index: 2,
    platform: { id: 99, name: "PC" } });
  p.rows.push({ ...structuredClone(p.rows[0]), id: 74, source_index: 3, platform: null });
  p.rows.push({ ...structuredClone(p.rows[0]), id: 75, source_index: 4, platform: null });
  p.returned_count = 5;
  expect(playCoverage(p)).toBe(true);
  expect(playGroups(p)).toHaveLength(5);
  p.rows[2].platform!.id = 6;
  expect(playCoverage(p)).toBe(true);
  expect(playGroups(p)).toHaveLength(4);
  p.rows[2].features.onlinecoopmax = 9;
  expect(playCoverage(p)).toBe(false);
});

it.each(["version", "owner", "time", "withheld", "unknown", "count", "cross-row"] as const)(
  "rejects %s tampering without broadening the saved-reader boundary", scenario => {
    const data = playReaderFixture(), s = data.commercial!.audience!.material!.subjects[0], p = s.multiplayer!;
    if (scenario === "version") data.commercial!.audience!.material!.version = "audience-language-reader-v1";
    if (scenario === "owner") p.igdb_id++;
    if (scenario === "time") p.retrieved_at = "2026-10-29T12:00:00Z";
    if (scenario === "withheld") Object.assign(s, { state: "withheld", source: null, coverage: null });
    if (scenario === "unknown") Object.assign(p.rows[0].features, { extra: true });
    if (scenario === "count") p.rows[0].features.offlinecoopmax = 5;
    if (scenario === "cross-row") {
      p.rows[1].platform = structuredClone(p.rows[0].platform);
      p.rows[1].features.offlinecoop = false;
    }
    expect(commercialGuard(data.report_id, data.original_sha256)(data)).toBe(false);
  });

it("has no new section for historical reports and never equates missing rows with single-player-only", () => {
  const data = playReaderFixture(), value = data.commercial!;
  const view = render(<PlaySection value={value} language="en" onInspect={vi.fn()} />);
  const p = value.audience!.material!.subjects[0].multiplayer!;
  Object.assign(p, { state: "unavailable", rows: [], reason: "not_returned", returned_count: null });
  view.rerender(<PlaySection value={value} language="en" onInspect={vi.fn()} />);
  expect(screen.getByText(/does not establish single-player-only/)).toBeVisible();
  delete value.audience!.material!.subjects[0].multiplayer;
  value.audience!.material!.version = "audience-language-reader-v1";
  view.rerender(<PlaySection value={value} language="en" onInspect={vi.fn()} />);
  expect(view.container).toBeEmptyDOMElement();
});