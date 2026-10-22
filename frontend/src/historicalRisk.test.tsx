import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, it } from "vitest";
import { AdministrationOperationView } from "./AdministrationOperationView";
import { isOperationState, type OperationState } from "./administrationOperationWire";
import { InterfaceLanguageProvider } from "./i18n/InterfaceLanguage";
import { adminOperation, ADMIN_INCIDENT } from "./test/administrationFixtures";

afterEach(cleanup);
export function historicalRiskFixture(): OperationState {
  const value = structuredClone(adminOperation);
  const operation = value.operations[0];
  operation.operation_kind = "research";
  operation.remote = [];
  operation.ledger = { slot_released: true, stages: [
    { stage: "extraction", state: "dispatched", reserved_units: 265_572_000,
      actual_units: null, held_units: 0, risk_disposition: {
        request_id: ADMIN_INCIDENT, revision: 1, action: "close", original_units: 265_572_000,
        changed_at: "2026-10-10T01:00:00Z"
      } },
    { stage: "synthesis", state: "released", reserved_units: 300_000_000,
      actual_units: null, held_units: 0, risk_disposition: null }
  ] };
  return value;
}
it.each([
  ["en", "Historical risk closed", "Actual cost remains unknown; releasing a hold is not a zero-cost settlement."],
  ["zh-CN", "历史风险已结案", "实际费用仍未知；释放预留不代表按零费用结算。"],
  ["zh-TW", "歷史風險已結案", "實際費用仍未知；釋放預留不代表按零費用結算。"]
] as const)("shows audited hold release separately from actual fees in %s", (language, title, explanation) => {
  const value = historicalRiskFixture();
  expect(isOperationState(value)).toBe(true);
  render(<InterfaceLanguageProvider initialLanguage={language}><AdministrationOperationView value={value} /></InterfaceLanguageProvider>);
  expect(screen.getByText(title)).toBeVisible();
  expect(screen.getByText(explanation)).toBeVisible();
  expect(screen.getByText("USD 0.265572")).toBeVisible();
  expect(screen.getByText(ADMIN_INCIDENT)).toBeVisible();
});
it.each(["receipt missing", "amount mismatch", "wrong kind", "execution active", "bad parity", "future", "extra field", "false known"])(
  "rejects unaudited or inconsistent risk release: %s", fault => {
    const value = historicalRiskFixture(), operation = value.operations[0];
    const stage = operation.ledger!.stages[0];
    if (fault === "receipt missing") delete stage.risk_disposition;
    if (fault === "amount mismatch") stage.risk_disposition!.original_units += 1;
    if (fault === "wrong kind") operation.operation_kind = "strategy";
    if (fault === "execution active") operation.ledger!.slot_released = false;
    if (fault === "bad parity") stage.risk_disposition!.revision = 2;
    if (fault === "future") stage.risk_disposition!.changed_at = "2026-10-12T01:00:00Z";
    if (fault === "extra field") Object.assign(stage.risk_disposition!, { actual_cost: 0 });
    if (fault === "false known") stage.actual_units = 0;
    expect(isOperationState(value)).toBe(false);
  });
it("admits an explicit hold reinstatement without making actual cost known", () => {
  const value = historicalRiskFixture(), stage = value.operations[0].ledger!.stages[0];
  stage.risk_disposition!.action = "reinstate"; stage.risk_disposition!.revision = 2;
  expect(isOperationState(value)).toBe(false);
  stage.held_units = stage.reserved_units;
  expect(isOperationState(value)).toBe(true);
});
it("keeps the historical closure when exact later usage settles without another release", () => {
  const value = historicalRiskFixture(), stage = value.operations[0].ledger!.stages[0];
  stage.state = "settled"; stage.actual_units = 123;
  expect(isOperationState(value)).toBe(true);
  render(<AdministrationOperationView value={value} />);
  expect(screen.getByText("Historical risk closed")).toBeVisible();
  expect(screen.getByText("USD 0.000000123")).toBeVisible();
  expect(screen.queryByText("Actual cost remains unknown; releasing a hold is not a zero-cost settlement.")).toBeNull();
});
it("keeps old and null-receipt projections compatible without relaxing old held rules", () => {
  expect(isOperationState(adminOperation)).toBe(true);
  const value = structuredClone(adminOperation), stage = value.operations[0].ledger!.stages[0];
  stage.risk_disposition = null;
  expect(isOperationState(value)).toBe(true);
  stage.held_units = 0;
  expect(isOperationState(value)).toBe(false);
});
