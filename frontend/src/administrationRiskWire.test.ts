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
});
