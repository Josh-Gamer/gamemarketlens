import { describe, expect, it } from "vitest";
import { bffReportDetailGuard } from "./bffWire";
import { isJointReport, isJointRun, type JointReportExport } from "./jointReport";
import { jointSchema } from "./jointSchema";
import { jointDetail, jointFixture, jointRun } from "./test/jointFixture";

function offerTime(value: JointReportExport, timestamp: string, expiry: string | null = null): void {
  const offer = value.pricing!.offers[0];
  offer.timestamp = timestamp;
  offer.expiry = expiry;
  const fact = value.report.structured_facts.find((f) => f.kind === "offer" && f.locator === "/offers/0")!;
  const previous = fact.statement;
  fact.statement = JSON.stringify({ country: value.descriptor.scope.country, ...offer });
  for (const claim of value.report.report_claims) if (claim.statement === previous) claim.statement = fact.statement;
  for (const section of value.report.sections) if (section.summary === previous) section.summary = fact.statement;
}
function offset(instant: string, hours: number): string {
  const local = new Date(Date.parse(instant) + hours * 3600000).toISOString().replace("Z", "");
  return local + (hours >= 0 ? "+" : "-") + String(Math.abs(hours)).padStart(2, "0") + ":00";
}

describe("joint supplier quote timezone compatibility", () => {
  it.each([8, -7, 0])("accepts supplier offset %s without normalizing retained facts", (hours) => {
    const value = jointFixture();
    const timestamp = offset(value.pricing!.offers[0].timestamp, hours);
    const expiry = offset(new Date(Date.parse(value.pricing!.retrieved_at) + 86400000).toISOString(), hours);
    offerTime(value, timestamp, expiry);
    expect(jointSchema(value)).toBe(true);
    expect(isJointReport(value)).toBe(true);
    expect(isJointRun(jointRun(value))).toBe(true);
    const detail = jointDetail(value);
    expect(bffReportDetailGuard(detail.summary.report_id)(detail)).toBe(true);
    expect(value.pricing!.offers[0].timestamp).toBe(timestamp);
    expect(value.pricing!.offers[0].expiry).toBe(expiry);
  });
  it.each(["2026-07-01T12:00:00", "2026-07-01T12:00:00+24:00", "not-a-date"])("rejects invalid supplier time %s", (time) => {
    const value = jointFixture();
    offerTime(value, time);
    expect(jointSchema(value)).toBe(false);
    expect(isJointReport(value)).toBe(false);
  });
  it("keeps expired and future offers rejected by the price semantics", () => {
    const expired = jointFixture(), future = jointFixture();
    offerTime(expired, expired.pricing!.offers[0].timestamp, offset(new Date(Date.parse(expired.pricing!.retrieved_at) - 1).toISOString(), 8));
    offerTime(future, offset(new Date(Date.parse(future.pricing!.retrieved_at) + 3600000).toISOString(), -7));
    expect(isJointReport(expired)).toBe(false);
    expect(isJointReport(future)).toBe(false);
  });
  it("rejects an offer whose retained fact disagrees with its timestamp", () => {
    const value = jointFixture();
    value.pricing!.offers[0].timestamp = offset(value.pricing!.offers[0].timestamp, 8);
    expect(jointSchema(value)).toBe(true);
    expect(isJointReport(value)).toBe(false);
  });
  it.each(["generated", "retrieved", "retention", "attempt"])("preserves UTC-only %s timestamps", (field) => {
    const value = jointFixture();
    if (field === "generated") value.report.generated_at = offset(value.report.generated_at, 8);
    if (field === "retrieved") value.pricing!.retrieved_at = offset(value.pricing!.retrieved_at, 8);
    if (field === "retention") value.descriptor.scope.use_versions[0].retention_until = offset(value.descriptor.scope.use_versions[0].retention_until!, 8);
    if (field === "attempt") value.outcomes[0].attempt_at = offset(value.outcomes[0].attempt_at!, 8);
    expect(jointSchema(value)).toBe(false);
    expect(isJointReport(value)).toBe(false);
  });
});
