import { expect, it } from "vitest";
import { audienceCoverage, audienceSlot } from "./audienceWire";
import { commercialSelection, validCommercialSelection } from "./commercialSelection";
import { commercialGuard } from "./commercialWire";
import fixture from "./test/audienceReportFixture.json";

const fresh = () => structuredClone(fixture);
const guard = commercialGuard(fixture.report_id, fixture.original_sha256);
it("accepts the protected Python projection before later models and binds it to PDF selection", () => {
  const input: unknown = fresh();
  if (!guard(input) || !input.commercial) throw Error("Invalid public fixture");
  expect(input.commercial.phases.every(p => p.state === "not_saved")).toBe(true);
  expect(input.commercial.audience?.state).toBe("saved");
  const seal = commercialSelection(input.commercial);
  expect(seal).toBe("commercial_target:not_saved,commercial_comparisons:not_saved,audience:" +
    fixture.commercial.audience.material.bundle_sha256);
  expect(validCommercialSelection(seal)).toBe(true);
  expect(validCommercialSelection(seal + ",audience:not_saved")).toBe(false);
});

it.each(["not_returned", "null", "empty", "invalid_shape", "too_many_relations", "projection_too_large"])(
  "retains explicit %s without inventing unsupported languages", reason => {
    const value = fresh(), subject = value.commercial.audience.material.subjects[0];
    subject.state = subject.coverage.state = "unavailable";
    Object.assign(subject.coverage, { rows: [], reason,
      returned_count: reason === "empty" ? 0 : reason === "projection_too_large" ? 192 : null });
    expect(guard(value)).toBe(true);
  });

it("retains full 192-row coverage and explicit unknown type names", () => {
  const value = fresh(), subject = value.commercial.audience.material.subjects[0];
  const original = subject.coverage.rows[0];
  subject.coverage.rows = Array.from({ length: 192 }, (_, index) => ({
    ...structuredClone(original), id: index + 1, source_index: index,
    language: { ...original.language, id: index + 1 },
    language_support_type: { id: 99, name: "Source specific type" }
  }));
  subject.coverage.returned_count = 192;
  expect(guard(value)).toBe(true);
  subject.coverage.rows.push({ ...original, id: 999, source_index: 192 });
  subject.coverage.returned_count = 193;
  expect(guard(value)).toBe(false);
});

it.each(["game", "source", "url", "timestamp", "row_id", "position", "language", "support_type", "absence", "extra"])(
  "rejects changed %s facts or bindings", change => {
    const value = fresh(), subject = value.commercial.audience.material.subjects[0], coverage = subject.coverage;
    const second = { ...structuredClone(coverage.rows[0]), id: 2, source_index: 1 };
    coverage.rows.push(second); coverage.returned_count = 2;
    if (change === "game") second.game++;
    if (change === "source") subject.source.igdb_id++;
    if (change === "url") subject.source.url = "https://www.igdb.com.evil.example/games/game";
    if (change === "timestamp") second.updated_at = "2099-01-01T00:00:00Z";
    if (change === "row_id") second.id = 1;
    if (change === "position") second.source_index = 0;
    if (change === "language") second.language.name = "Conflicting label";
    if (change === "support_type") second.language_support_type.name = "Audio";
    if (change === "absence") coverage.absence = "unsupported";
    if (change === "extra") Object.assign(subject.source, { owner_user_id: "private" });
    expect(guard(value)).toBe(false);
  });

it("accounts for omitted rows and never turns partial coverage into a complete list", () => {
  const value = fresh(), subject = value.commercial.audience.material.subjects[0];
  subject.state = subject.coverage.state = "partial";
  Object.assign(subject.coverage, { returned_count: 2, omissions: [{ source_index: 1, reason: "foreign_game" }] });
  expect(guard(value)).toBe(true);
  subject.state = subject.coverage.state = "available";
  expect(guard(value)).toBe(false);
});

it("allows explicit missing/withheld states only without source content", () => {
  expect(audienceSlot({ state: "not_saved", material: null })).toBe(true);
  expect(audienceSlot({ state: "not_saved", material: fixture.commercial.audience.material })).toBe(false);
  for (const state of ["not_saved", "withheld"]) {
    const value = fresh(), subject = value.commercial.audience.material.subjects[0];
    subject.state = state;
    expect(guard(value)).toBe(false);
    Object.assign(subject, { source: null, coverage: null });
    expect(guard(value)).toBe(true);
  }
  const coverage = fresh().commercial.audience.material.subjects[0].coverage;
  Object.assign(coverage.rows[0].language, { name: null, native_name: null, locale: null });
  expect(audienceCoverage(coverage)).toBe(false);
});
