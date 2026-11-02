import { expect, it } from "vitest";
import fixture from "./test/commercialReportFixture.json";
import { commercialGuard } from "./commercialWire";

const fresh = () => structuredClone(fixture);
const guard = commercialGuard(fixture.report_id, fixture.original_sha256);
it("accepts the isolated worker projection and legacy absence without implying zero values", () => {
  expect(guard(fresh())).toBe(true);
  expect(guard({ ...fresh(), commercial: null })).toBe(true);
  const missing = fresh(); missing.commercial.phases[1] = {
    phase: "commercial_comparisons", state: "not_saved", material: null
  } as unknown as typeof missing.commercial.phases[number];
  expect(guard(missing)).toBe(true);
});
it.each(["owner", "original", "units", "currency", "duplicate", "source", "order", "microseconds", "extra"])(
  "rejects changed %s binding or evidence semantics", kind => {
    const changed = fresh(), subject = changed.commercial.phases[0].material.subjects[0];
    if (kind === "owner") changed.report_id = "report-aaaaaaaaaaaa";
    if (kind === "original") changed.original_sha256 = "a".repeat(64);
    if (kind === "units") subject.metrics[0].unit = "players";
    if (kind === "currency") subject.metrics[0].estimate.field = "revenue";
    if (kind === "duplicate") subject.field_gaps[0].field = subject.metrics[0].estimate.field;
    if (kind === "source") subject.metrics[0].source_id = "s-gamalytic-999";
    if (kind === "order") changed.commercial.phases.reverse();
    if (kind === "microseconds") {
      changed.commercial.phases[0].material.completed_at = "2026-10-28T18:51:57.000001Z";
      subject.source.retrieved_at = "2026-10-28T18:51:57.000002Z";
    }
    if (kind === "extra") Object.assign(changed, { account_id: "private" });
    expect(guard(changed)).toBe(false);
  });
it("accepts explicit failure/withholding without fabricated metrics and rejects leaked values", () => {
  for (const state of ["failed", "not_collected", "withheld"]) {
    const value = fresh(), original = value.commercial.phases[0].material.subjects[0];
    Object.assign(original, { state, reason: "collection_result_unknown", source: null,
      description: null, metrics: [], field_gaps: [] });
    expect(guard(value)).toBe(true);
    Object.assign(original, { source: fixture.commercial.phases[0].material.subjects[0].source });
    expect(guard(value)).toBe(false);
  }
});
it("preserves decimal precision, zero and scientific notation without interpreting absence as zero", () => {
  for (const amount of ["0", "0.000000000000000001", "1E-18", "1000000000000000"]) {
    const value = fresh(); value.commercial.phases[0].material.subjects[0].metrics[0].estimate.value = amount;
    expect(guard(value)).toBe(true);
  }
  for (const amount of ["NaN", "-1", "1000000000000001"]) {
    const value = fresh(); value.commercial.phases[0].material.subjects[0].metrics[0].estimate.value = amount;
    expect(guard(value)).toBe(false);
  }
});
