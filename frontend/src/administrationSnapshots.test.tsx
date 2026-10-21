import { render, cleanup, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { isOperationState, operationEnvelope } from "./administrationOperationWire";
import { isAdmissionState } from "./administrationAdmissionWire";
import { isIncidentAttention } from "./administrationAttentionWire";
import { isTimeline, timelineEnvelope } from "./administrationTimelineWire";
import { AdministrationOperationView } from "./AdministrationOperationView";
import { AdministrationMoney } from "./AdministrationValues";
import { ADMIN_INCIDENT, ADMIN_OWNER, adminAdmission, adminAttention, adminOperation, adminTimeline } from "./test/administrationFixtures";

afterEach(cleanup);
describe("closed administration snapshots", () => {
  it("keeps execution release separate from unresolved money", () => {
    expect(isOperationState(adminOperation)).toBe(true);
    render(<AdministrationOperationView value={adminOperation} />);
    expect(screen.getByText("Released")).toBeInTheDocument();
    expect(screen.getByText("Unknown — not zero")).toBeInTheDocument();
    expect(screen.getAllByText("USD 0.287076")).toHaveLength(3);
  });
  it("renders exact nano amounts without rounding a nonzero cost to zero", () => {
    render(<><AdministrationMoney value={1} /><AdministrationMoney value={9_000_000_000_000_000} /></>);
    expect(screen.getByText("USD 0.000000001")).toBeInTheDocument();
    expect(screen.getByText("USD 9000000.00")).toBeInTheDocument();
  });
  it.each(["underheld", "false settlement", "wrong stage", "duplicate observation", "future observation", "unsafe integer", "private field"])(
    "refuses inconsistent operation projection: %s", fault => {
      const value = structuredClone(adminOperation);
      const operation = value.operations[0], stage = operation.ledger!.stages[0];
      if (fault === "underheld") stage.held_units = 0;
      if (fault === "false settlement") stage.state = "settled";
      if (fault === "wrong stage") stage.stage = "extraction";
      if (fault === "duplicate observation") operation.remote.push(operation.remote[0]);
      if (fault === "future observation") operation.remote[0].updated_at = "2026-10-12T00:00:00Z";
      if (fault === "unsafe integer") stage.reserved_units = Number.MAX_SAFE_INTEGER + 1;
      if (fault === "private field") Object.assign(value, { report_body: "unadmitted" });
      expect(isOperationState(value)).toBe(false);
    });
  it("refuses foreign owner data even when otherwise structurally valid", () => {
    const guard = operationEnvelope(ADMIN_INCIDENT, ADMIN_OWNER);
    expect(guard({ data: { ...adminOperation, owner_user_id: ADMIN_INCIDENT }, warnings: [], errors: [] })).toBe(false);
  });
  it("accepts absence without inventing zero-cost or daily usage receipts", () => {
    expect(isAdmissionState(adminAdmission)).toBe(true);
    const value = structuredClone(adminOperation);
    value.operations[0].ledger = null; value.operations[0].queue = null;
    expect(isOperationState(value)).toBe(true);
    render(<AdministrationOperationView value={value} />);
    expect(screen.getByText("Fee records are unavailable. No zero-cost conclusion can be made.")).toBeInTheDocument();
  });
  it.each(["dispatch authority", "foreign day", "exempt cooldown", "unbounded cooldown", "overspent"])(
    "rejects invalid admission snapshot: %s", fault => {
      const value = structuredClone(adminAdmission);
      if (fault === "dispatch authority") Object.assign(value, { dispatch_authorized: true });
      if (fault === "foreign day") value.daily.window.day = "2026-10-10";
      if (fault === "exempt cooldown") value.cooldown.personal_until = "2026-10-11T02:00:00Z";
      if (fault === "unbounded cooldown") value.cooldown.short_isolation_until = "2026-10-11T01:01:01Z";
      if (fault === "overspent") value.platform_budget!.spent_units = 10_000_000_000;
      expect(isAdmissionState(value)).toBe(false);
    });
  it("observes four model permits without widening unresolved-risk protection", () => {
    const risk = { enabled: false, max_active: 4, max_unresolved: 4, max_held_units: 10_000_000_000, recent_unresolved: 1 };
    expect(isAdmissionState({ ...adminAdmission, risk })).toBe(true);
    expect(isAdmissionState({ ...adminAdmission, risk: { ...risk, max_active: 5, max_unresolved: 5 } })).toBe(false);
    expect(isAdmissionState({ ...adminAdmission, risk: { ...risk, max_unresolved: 3 } })).toBe(false);
    expect(isAdmissionState({ ...adminAdmission, risk: { ...risk, max_active: true } })).toBe(false);
  });
  it("validates escalation and read marks independently from pending cost", () => {
    expect(isIncidentAttention(adminAttention)).toBe(true);
    expect(isIncidentAttention({ ...adminAttention, acknowledged_revision: 1, acknowledged_mask: 3, unread: false })).toBe(true);
    expect(isIncidentAttention({ ...adminAttention, unread: false })).toBe(false);
    expect(isIncidentAttention({ ...adminAttention, attention_mask: 0 })).toBe(false);
    expect(isIncidentAttention({ ...adminAttention, cost_state: "no_pending_cost" })).toBe(false);
  });
  it("rejects missing events and mismatched frozen timeline cursors", () => {
    expect(isTimeline(adminTimeline)).toBe(true);
    expect(isTimeline({ ...adminTimeline, through_revision: 2, incident: { ...adminTimeline.incident, revision: 2 } })).toBe(false);
    expect(timelineEnvelope(ADMIN_INCIDENT, ADMIN_OWNER, 0, 2)({
      data: adminTimeline, warnings: [], errors: []
    })).toBe(false);
  });
});
