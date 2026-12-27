import { expect, it } from "vitest";
import { riskInventoryEnvelope } from "./administrationRiskWire";

const when = "2026-11-02T08:00:00Z";
const item = {
  provider: "tavily", kind: "web", stage: "search", units: 8_000_000,
  operation_id: "10000000-0000-4000-8000-000000000001",
  owner_user_id: "20000000-0000-4000-8000-000000000001", attempt_id: null, ended: true,
  date_basis: "reservation", observed_from: when, case_id: null,
  reason: "source_assessment_needed", review_at: null,
};
const page = {
  observed_at: when, cap: 4_000_000_000, held: item.units,
  available: 4_000_000_000 - item.units, count: 1, item_total: item.units, balanced: true,
  oldest_observed: when, undated: 0, proxy_dates: 0, items: [item], has_more: false,
};
const wrap = (data: unknown) => ({ data, warnings: [], errors: [] });
const read = (data: unknown) => riskInventoryEnvelope(null)(wrap(data));

it("reconciles a closed source hold and detects omissions on a complete first page", () => {
  expect(read(page)).toBe(true);
  expect(read({ ...page, items: [] })).toBe(false);
  expect(read({ ...page, count: 2 })).toBe(false);
  expect(read({ ...page, available: page.cap })).toBe(false);
  expect(read({ ...page, held: 0, available: page.cap, balanced: false })).toBe(true);
});

it("retains unknown dates and distinguishes missing records from an empty ledger", () => {
  const noDates = { ...page, oldest_observed: null, undated: 1 };
  expect(read(noDates)).toBe(false);
  expect(read({ ...noDates, items: [{ ...item, observed_from: null, date_basis: "unknown" }] })).toBe(true);
  const empty = { ...page, items: [], count: 0, item_total: 0, oldest_observed: null, held: 0, available: page.cap };
  expect(read(empty)).toBe(true);
  expect(read({ ...empty, item_total: item.units, balanced: false })).toBe(false);
});

it("refuses repeated cursor rows and invalid provider, stage and reason combinations", () => {
  expect(riskInventoryEnvelope(item)(wrap(page))).toBe(false);
  for (const invalid of [{ provider: "openai" }, { stage: "review" }, { reason: "guessed" }]) {
    expect(read({ ...page, items: [{ ...item, ...invalid }] })).toBe(false);
  }
  expect(read({ ...page, has_more: true })).toBe(false);
  expect(read({ ...page, items: [{ ...item, reason: "evaluation_held" }] })).toBe(false);
});

const experimentDay = "2026-11-02T00:00:00Z";
const experiment = {
  ...item, provider: "openai", kind: "evaluation", stage: "reservation", reason: "evaluation_held",
  operation_id: "ea170000-0000-0000-0000-000000000001", observed_from: experimentDay,
  date_basis: "account_day", ended: null, units: 255_076_000,
};

it("counts a transferred experiment risk once alongside an ordinary reservation", () => {
  const held = page.held + experiment.units;
  const common = { ...page, count: 2, oldest_observed: experimentDay, available: page.cap - held };
  const before = { ...common, held, item_total: held, evaluation_assessed: 0, items: [experiment, item] };
  const assessed = { ...experiment, reason: "evaluation_assessed" };
  const after = { ...common, evaluation_assessed: experiment.units, items: [assessed, item] };
  expect(read(before)).toBe(true);
  expect(read(after)).toBe(true);
  expect(read({ ...after, available: page.available })).toBe(false);
  expect(read({ ...after, held, item_total: held, available: common.available - experiment.units })).toBe(false);
  expect(read({ ...after, evaluation_assessed: 0 })).toBe(false);
  expect(read({ ...after, evaluation_assessed: null })).toBe(false);
  expect(read({ ...after, items: [experiment, assessed] })).toBe(false);
  expect(read({ ...after, items: [assessed, { ...item, reason: "evaluation_held" }] })).toBe(false);
  for (const invalid of [{ ended: false }, { reason: "dispatch_evidence_needed" }, { observed_from: when },
    { attempt_id: item.operation_id }, { case_id: item.operation_id }, { review_at: when },
    { operation_id: item.operation_id }, { stage: "review" }, { ticket: "synthetic" }]) {
    expect(read({ ...before, items: [{ ...experiment, ...invalid }, item] })).toBe(false);
  }
});

it("keeps global totals stable across a cursor page of read-only experiment items", () => {
  const rows = Array.from({ length: 20 }, (_, i) => ({
    ...experiment, units: 3, operation_id: experiment.operation_id.slice(0, -2) + String(i).padStart(2, "0"),
  }));
  const held = page.held + 60;
  const first = { ...page, count: 21, has_more: true, oldest_observed: experimentDay,
    held, item_total: held, available: page.cap - held, evaluation_assessed: 0, items: rows };
  expect(read(first)).toBe(true);
  const next = riskInventoryEnvelope(rows[19]);
  expect(next(wrap({ ...first, items: [item], has_more: false }))).toBe(true);
  expect(next(wrap({ ...first, items: [rows[19]], has_more: false }))).toBe(false);
});
