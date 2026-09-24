import { expect, it } from "vitest";
import { isJointReport } from "./jointReport";
import { bffReportDetailGuard } from "./bffWire";
import { jointDetail, jointFixture } from "./test/jointFixture";
import original from "./test/c17-root.json";
import supplemented from "./test/c17-supplement.json";

it("accepts exact actual PG originals with an explicit new input root", () => {
  expect(isJointReport(original)).toBe(true);
  expect(isJointReport(supplemented)).toBe(true);
  const report = jointFixture(supplemented), detail = jointDetail(report);
  expect(report.descriptor.steam_supplement?.previous_report_id).toBe(original.report.report_id);
  expect(detail.summary.parent_report_id).toBeNull();
  expect(detail.summary.generation_number).toBe(0);
  expect(bffReportDetailGuard(detail.summary.report_id)(detail)).toBe(true);
});
it.each([
  ["missing provenance", (v: any) => { delete v.descriptor.steam_supplement; }],
  ["foreign AppID", (v: any) => { v.descriptor.steam_supplement.steam_app_id = 999; }],
  ["unsafe URL", (v: any) => { v.descriptor.steam_supplement.page_url += "?secret=bad"; }],
  ["invented digest", (v: any) => { v.descriptor.steam_supplement.content_sha256 = "a".repeat(64); }],
  ["invented receipt time", (v: any) => { v.descriptor.steam_supplement.received_at = "2000-01-01T00:00:00Z"; }],
  ["invented dispatch", (v: any) => { v.outcomes[2].attempt_count = 1; }]
])("rejects %s", (_name, mutate) => {
  const value = structuredClone(supplemented);
  (mutate as (value: unknown) => void)(value);
  expect(isJointReport(value)).toBe(false);
});
