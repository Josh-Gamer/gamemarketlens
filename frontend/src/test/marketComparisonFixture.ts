import competition from "./competition-reader.json";
import { jointFixture, jointDetail } from "./jointFixture";
import { newsFixture } from "./newsFixture";

export const baselineId = "report-0000000000d1", updateId = "report-0000000000d2";
const firstAt = "2026-10-01T00:00:00Z", laterAt = "2026-10-08T00:00:00Z";

export function chartComparisonFixture() {
  const { comparison, ...pair } = priceComparisonFixture();
  const figure = competition.history_figures[0];
  const after = { ...comparison.after, snapshot_sha256: figure.snapshot_sha256,
    window_start: figure.window_start, window_end: figure.window_end };
  return { ...pair, scope: "price_chart", comparison: { method: "saved-price-chart-v1",
    baseline: comparison.baseline, update: comparison.update, before: comparison.before, after,
    baseline_specification_sha256: "f".repeat(64), status: "compared", figure,
    changes: { geometry: true, observations: true, preceding_observation: false, source_rows: false },
  } };
}

export function priceRefreshFixture(state: "offered" | "sent_unconfirmed" | "saved") {
  const { comparison } = chartComparisonFixture();
  const updated = comparison.figure;
  const before = { ...comparison.before, retrieved_at: updated.window_end, window_start: updated.window_start, window_end: updated.window_end };
  const baseline = { ...updated, snapshot_sha256: before.snapshot_sha256, specification_sha256: "e".repeat(64) };
  const base = { operation: "01234567-1234-4123-b123-123456789012", scope: "chart",
    original: comparison.baseline.original_sha256, state };
  if (state !== "saved") return { refresh: { ...base, snapshot: null, version: null } };
  return { refresh: { ...base, snapshot: updated.snapshot_sha256, version: updated.specification_sha256,
    reading: { report_id: baselineId, original: base.original, run_id: comparison.baseline.selection.run_id,
      analysis: comparison.baseline.artifact_sha256, before_source: before, after_source: comparison.after,
      baseline, updated, changes: comparison.changes } } };
}

export function marketLibrary(): ReturnType<typeof jointDetail>[] {
  return [updateId, baselineId].map(id => {
    const report = jointFixture();
    report.report.report_id = id;
    report.report.generated_at = id === updateId ? laterAt : firstAt;
    return jointDetail(report);
  });
}

export function eventComparisonFixture() {
  const saved = newsFixture(), { event, evidence_ids, review_status } = saved.events[0];
  const coverage = (id: string, generated_at: string) => ({
    state: "reviewed", generated_at, review_coverage: "complete_for_retained_input",
    version: { report_id: id, original_sha256: "b".repeat(64), events_sha256: saved.saved_sha256 },
  });
  return { baseline_id: baselineId, update_id: updateId, scope: "events", state: "ready", comparison: {
    method: "reviewed-target-statements-v1", channel: "web", status: "compared",
    baseline: coverage(baselineId, firstAt), update: coverage(updateId, laterAt),
    revisions: [], statements: [{ status: "newly_included", before: null,
      after: { event_id: event.event_id, title: event.title, evidence_ids, review_status } }],
  } };
}

export function priceComparisonFixture() {
  const run_id = "11111111-1234-4123-a123-123456789000";
  const version = (report_id: string) => ({ selection: { report_id, run_id },
    original_sha256: "b".repeat(64), artifact_sha256: "d".repeat(64) });
  const source = (retrieved_at: string, digit: string) => ({
    retrieved_at, window_start: "2026-09-01T00:00:00Z", window_end: retrieved_at,
    snapshot_sha256: digit.repeat(64), response_sha256: "c".repeat(64),
    itad_id: "11111111-1234-4123-a123-123456789001", country: "US", currency: "USD", platform: "Windows", shop: 61,
  });
  const money = (amount: string, amountInt: number) => ({ amount, amountInt, currency: "USD" });
  return { baseline_id: baselineId, update_id: updateId, scope: "prices", state: "ready", comparison: {
    method: "itad-observed-change-log-v1", status: "compared", baseline: version(baselineId), update: version(updateId),
    before: source(firstAt, "a"), after: source(laterAt, "b"), observations: [{
      observed_at: "2026-10-03T00:00:00Z", status: "added", before: null,
      after: { locator: "/events/0", deal: { price: money("4.9900", 499), regular: money("9.99", 999), cut: 50 } },
    }],
  } };
}
