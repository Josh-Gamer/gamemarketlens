import { describe, expect, it } from "vitest";
import { AUTH_ERRORS, CAPTURE_STATUSES, SESSION_ERRORS, envelopeGuard, instant, generationGuard,
  researchEnvelopeGuard, bffReportDetailGuard, isBffReportList, isBffReportSummary, type BffReportDetail,
  isAuthorizationData, isHistoryCapture, isInventoryData, isSessionData } from "./bffWire";
import { AUTOMATIC_REPORT_OPERATION_FAMILY, publishedAutomaticReportInner } from "./automaticReportHistory";
import { isSelectedIgdbAutomaticResearchReportRunData, isSelectedWikidataAutomaticResearchReportRunData,
  isSelectedIgdbWikidataAutomaticResearchReportRunData, isSelectedIgdbSteamAutomaticResearchReportRunData,
  isSelectedIgdbSteamBrowserAutomaticResearchReportRunData, isSelectedIgdbSteamPlayerFeedbackResearchReportRunData,
  isSelectedIgdbSteamPlayerFeedbackBrowserResearchReportRunData, type SelectedReportCore } from "./automaticResearchReport";
import { createSelectedIgdbResearchReportRunData, createSelectedWikidataResearchReportRunData,
  createSelectedIgdbWikidataResearchReportRunData, createSelectedIgdbSteamResearchReportRunData,
  createSelectedIgdbSteamBrowserResearchReportRunData, createSelectedIgdbSteamPlayerFeedbackResearchReportRunData,
  createSelectedIgdbSteamPlayerFeedbackBrowserResearchReportRunData, selectedIgdbResearchObject,
  selectedWikidataResearchObject, selectedIgdbWikidataResearchObject, selectedIgdbSteamResearchObject } from "./test/automaticResearchReportFixture";

const reportCases = [
  { create: createSelectedIgdbResearchReportRunData,
    guard: (v: unknown): v is SelectedReportCore => isSelectedIgdbAutomaticResearchReportRunData(v, selectedIgdbResearchObject, "bff") },
  { create: createSelectedWikidataResearchReportRunData,
    guard: (v: unknown): v is SelectedReportCore => isSelectedWikidataAutomaticResearchReportRunData(v, selectedWikidataResearchObject, "bff") },
  { create: createSelectedIgdbWikidataResearchReportRunData,
    guard: (v: unknown): v is SelectedReportCore => isSelectedIgdbWikidataAutomaticResearchReportRunData(v, selectedIgdbWikidataResearchObject, "bff") },
  { create: createSelectedIgdbSteamResearchReportRunData,
    guard: (v: unknown): v is SelectedReportCore => isSelectedIgdbSteamAutomaticResearchReportRunData(v, selectedIgdbSteamResearchObject, "bff") },
  { create: createSelectedIgdbSteamBrowserResearchReportRunData,
    guard: (v: unknown): v is SelectedReportCore => isSelectedIgdbSteamBrowserAutomaticResearchReportRunData(v, selectedIgdbSteamResearchObject, "bff") },
  { create: createSelectedIgdbSteamPlayerFeedbackResearchReportRunData,
    guard: (v: unknown): v is SelectedReportCore => isSelectedIgdbSteamPlayerFeedbackResearchReportRunData(v, selectedIgdbSteamResearchObject, "bff") },
  { create: createSelectedIgdbSteamPlayerFeedbackBrowserResearchReportRunData,
    guard: (v: unknown): v is SelectedReportCore => isSelectedIgdbSteamPlayerFeedbackBrowserResearchReportRunData(v, selectedIgdbSteamResearchObject, "bff") }
];
function reverseKeys(value: unknown): unknown {
  if (Array.isArray(value)) return value.map(reverseKeys);
  if (typeof value === "object" && value !== null) return Object.fromEntries(
    Object.entries(value).reverse().map(([key, item]) => [key, reverseKeys(item)])
  );
  return value;
}
function detailFor(result: SelectedReportCore): BffReportDetail {
  const report = publishedAutomaticReportInner(result.json_export);
  const id = report.report_id;
  return {
    summary: { report_id: id, operation: result.operation, report_family: AUTOMATIC_REPORT_OPERATION_FAMILY[result.operation],
      saved_at: "2026-09-11T00:00:00Z", generated_at: report.generated_at, root_report_id: id, parent_report_id: null,
      generation_number: 0, research_object_id: report.research_object.research_object_id, research_object_title: report.research_object.title },
    metadata_version: 2, lineage_version: 2, refinement_kind: "initial", refinement_note: null, parent_snapshot: null,
    markdown: result.rendered_markdown, json_export: result.json_export,
    artifacts: {
      markdown: { byte_count: new TextEncoder().encode(result.rendered_markdown).length, sha256: "a".repeat(64), download_path: `/api/v1/reports/${id}/artifacts/markdown` },
      json: { byte_count: 12345, sha256: "b".repeat(64), download_path: `/api/v1/reports/${id}/artifacts/json` }
    }
  };
}
describe("actual protected report contracts", () => {
  it.each(reportCases)("validates reordered seven-family results and public history %#", ({ create, guard }) => {
    const local = create();
    const { history_capture: omitted, ...result } = local;
    expect(omitted).toBe("not_configured");
    expect(guard(result)).toBe(true);
    expect(guard(reverseKeys(result))).toBe(true);
    expect(guard(local)).toBe(false);
    expect(guard({ ...result, research_object: {} })).toBe(false);
    const capture = { status: "saved", report_id: result.run_metadata.report_id,
      detail_path: "/api/v1/reports/" + result.run_metadata.report_id };
    const generated = generationGuard(guard);
    expect(generated({ result, history_capture: capture })).toBe(true);
    expect(generated({ result, history_capture: { ...capture, report_id: "report-ffffffffffff", detail_path: "/api/v1/reports/report-ffffffffffff" } })).toBe(false);
    expect(generated({ result: { ...result, run_metadata: { ...result.run_metadata, report_id: "report-ffffffffffff" } }, history_capture: capture })).toBe(false);
    const detail = detailFor(result);
    expect(bffReportDetailGuard(detail.summary.report_id)(reverseKeys(detail))).toBe(true);
    expect(bffReportDetailGuard("report-ffffffffffff")(detail)).toBe(false);
    expect(bffReportDetailGuard(detail.summary.report_id)({ ...detail, cleanup_pending: false })).toBe(false);
    expect(bffReportDetailGuard(detail.summary.report_id)({ ...detail, lineage_version: 1 })).toBe(false);
    expect(bffReportDetailGuard(detail.summary.report_id)({ ...detail, metadata_version: 1, lineage_version: 1 })).toBe(true);
    expect(bffReportDetailGuard(detail.summary.report_id)({ ...detail, artifacts: { ...detail.artifacts,
      markdown: { ...detail.artifacts.markdown, byte_count: detail.artifacts.markdown.byte_count + 1 } } })).toBe(false);
    expect(bffReportDetailGuard(detail.summary.report_id)({ ...detail, summary: { ...detail.summary, research_object_title: "Another game" } })).toBe(false);
    expect(bffReportDetailGuard(detail.summary.report_id)({ ...detail, artifacts: { ...detail.artifacts,
      json: { ...detail.artifacts.json, download_path: "https://other.test/file" } } })).toBe(false);
  });
  it("requires current capacity policy, microsecond sorting, unique IDs and real parent bindings", () => {
    const first = detailFor(createSelectedIgdbResearchReportRunData()).summary;
    const second = { ...first, report_id: "report-000000000002", root_report_id: "report-000000000002", saved_at: "2026-09-11T00:00:00.000001Z" };
    const retention = { policy: "per_user_five_explicit_delete", retention_limit: 5, secure_erase_guaranteed: false };
    const capacity = { active_count: 2, next_cursor: null };
    expect(isBffReportList({ reports: [second, first], retention, ...capacity })).toBe(true);
    expect(isBffReportList({ reports: [first, second], retention, ...capacity })).toBe(false);
    expect(isBffReportList({ reports: [first, first], retention, ...capacity })).toBe(false);
    expect(isBffReportList({ reports: [], ...capacity, retention: { ...retention, policy: "per_user_latest_five" } })).toBe(false);
    expect(isBffReportList({ reports: [], ...capacity, retention: { ...retention, secure_erase_guaranteed: true } })).toBe(false);
    expect(isBffReportSummary({ ...first, generation_number: 1 })).toBe(false);
    expect(isBffReportSummary({ ...first, operation: "unknown" })).toBe(false);
  });
  it("accepts only source-owned warning/error messages and separates control envelopes", () => {
    const guard = researchEnvelopeGuard(isSessionData);
    const age = { code: "source_age_gate_required", message: "Steam requires an age-gate action. Explicitly begin browser continuation in this application session." };
    expect(guard({ data: null, warnings: [], errors: [age] })).toBe(true);
    for (const [code, message] of [
      ["research_cost_unavailable", "The service could not verify the model execution allowance. Share the diagnostic ID with the site operator. Do not repeatedly submit this request."],
      ["research_cost_recovery_required", "A previous model task has unconfirmed usage and is holding the execution slot. The site operator must reconcile it before research can resume. Repeated clicks will not clear it. Share the diagnostic ID."],
      ["research_execution_busy", "A model task is already using the execution slot. Wait for it to finish. If this persists, share the diagnostic ID with the site operator."],
      ["research_execution_paused", "Model execution is paused for this service or account. Ask the site operator to review admission; repeated clicks will not enable it."],
      ["search_recovery_required", "A source request did not finish safely. Game search requires operator recovery; repeated searches will not resolve this. Share the diagnostic ID with the site operator."],
      ["research_attempt_uncertain", "The research attempt started, but its result or cost is uncertain. A new attempt may incur additional cost."],
      ["report_capacity_full", "Saved reports: 5/5. Delete a saved report before creating a new one."]
    ]) {
      expect(guard({ data: null, warnings: [], errors: [{ code, message }] })).toBe(true);
      expect(guard({ data: null, warnings: [], errors: [{ code, message: "Automatically refunded." }] })).toBe(false);
      expect(guard({ data: null, warnings: [], errors: [{ code, message, remaining_balance: 100 }] })).toBe(false);
    }
    expect(guard({ data: null, warnings: [], errors: [{ ...age, continuation_token: "private" }] })).toBe(false);
    expect(guard({ data: null, warnings: [], errors: [{ ...age, message: "Untrusted server detail" }] })).toBe(false);
    expect(guard({ data: null, warnings: [], errors: [{ category: age.code, message: age.message, field: null }] })).toBe(false);
    const data = { authenticated: false, session: null, csrf_token: null };
    const capacityWarning = { code: "report_capacity_full", message: "The report was generated, but was not saved because saved report capacity is full. Completed research usage still applies. Delete a saved report before creating another report." };
    expect(guard({ data, warnings: [capacityWarning], errors: [] })).toBe(true);
    expect(guard({ data, warnings: [{ ...capacityWarning, message: "Automatically refunded." }], errors: [] })).toBe(false);
    const warning = { code: "identity_partial", message: "The result contains partial provider identity coverage." };
    expect(guard({ data, errors: [], warnings: [warning] })).toBe(true);
    expect(guard({ data, warnings: [{ ...warning, message: "arbitrary" }], errors: [] })).toBe(false);
    expect(guard({ data, warnings: Array.from({ length: 17 }, () => warning), errors: [] })).toBe(false);
    expect(guard({ data: null, warnings: [warning], errors: [age] })).toBe(false);
    expect(envelopeGuard(isSessionData, SESSION_ERRORS)({ data, warnings: [warning], errors: [] })).toBe(false);
  });
});

const session = {
  session_id: "00000000-0000-0000-0000-000000000001", created_at: "2026-09-11T00:00:00Z",
  last_seen_at: "2026-09-11T01:00:00.000001Z", idle_expires_at: "2026-09-11T02:00:00Z", absolute_expires_at: "2026-09-12T00:00:00Z" };
const active = { authenticated: true, session, csrf_token: "c1.test." + "a".repeat(43) };
describe("separate closed BFF wire contracts", () => {
  it("accepts reordered object keys without accepting extra fields or legacy errors", () => {
    const reordered = Object.fromEntries(Object.entries(active).reverse());
    const guard = envelopeGuard(isSessionData, SESSION_ERRORS);
    expect(guard({ errors: [], warnings: [], data: reordered })).toBe(true);
    expect(guard({ data: { ...active, account_id: "not-public" }, warnings: [], errors: [] })).toBe(false);
    expect(guard({ data: null, warnings: [], errors: [{ category: "forbidden", message: "legacy" }] })).toBe(false);
    expect(guard({ data: null, warnings: [], errors: [{ code: "forbidden", secret: "no" }] })).toBe(false);
    expect(guard({ data: active, warnings: [], errors: [{ code: "forbidden" }] })).toBe(false);
  });
  it.each([
    { ...active, authenticated: false }, { ...active, csrf_token: "s1.not-a-csrf" },
    { ...active, session: { ...session, idle_expires_at: session.last_seen_at } },
    { ...active, session: { ...session, created_at: "2026-02-30T00:00:00Z" } },
    { ...active, session: { ...session, absolute_expires_at: "2026-09-11T01:00:00Z" } }
  ])("rejects inconsistent session projection %#", (value) => expect(isSessionData(value)).toBe(false));
  it("recognizes only a fully anonymous session", () => {
    expect(isSessionData({ authenticated: false, session: null, csrf_token: null })).toBe(true);
    expect(isSessionData({ authenticated: false, session: null, csrf_token: "" })).toBe(false);
  });
  it("preserves microsecond ordering and timezone identity", () => {
    expect(instant("2026-09-11T01:00:00.000002Z")! - instant(session.last_seen_at)!).toBe(1n);
    expect(instant("2026-09-11T09:00:00.000001+08:00")).toBe(instant(session.last_seen_at));
    const first = { ...session, browser_family: "chrome", operating_system_family: "windows", is_current: true };
    const newer = { ...first, session_id: "00000000-0000-0000-0000-000000000002", is_current: false, last_seen_at: "2026-09-11T01:00:00.000002Z" };
    expect(isInventoryData({ sessions: [newer, first] })).toBe(true);
    expect(isInventoryData({ sessions: [first, newer] })).toBe(false);
    expect(isInventoryData({ sessions: [first, first] })).toBe(false);
    expect(isInventoryData({ sessions: [{ ...first, is_current: false }] })).toBe(false);
    expect(isInventoryData({ sessions: [{ ...first, browser_family: "Unknown" }] })).toBe(false);
  });
  it.each(["http://issuer.test/authorize?state=a", "https://u:p@issuer.test/?state=a",
    "https://issuer.test/?state=a#fragment", "https://issuer.test/", "javascript:alert(1)"])("rejects unsafe navigation %s", (url) => {
    expect(isAuthorizationData({ outcome: "authorization_started", authorization_url: url })).toBe(false);
  });
  it("preserves a complete valid server authorization URL", () => {
    const data = { outcome: "authorization_started", authorization_url: "https://issuer.test/authorize?state=A%2fB&nonce=opaque" };
    expect(envelopeGuard(isAuthorizationData, AUTH_ERRORS)({ data, warnings: [], errors: [] })).toBe(true);
  });
  it.each(CAPTURE_STATUSES)("binds %s capture to the exact permitted detail path", (status) => {
    const report_id = "report-0123456789ab";
    const value = { status, report_id, detail_path: status === "saved" ? "/api/v1/reports/" + report_id : null };
    expect(isHistoryCapture(value)).toBe(true);
    expect(isHistoryCapture({ ...value, detail_path: "https://other.test/" })).toBe(false);
  });
});
