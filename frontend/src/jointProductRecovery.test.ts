/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { afterEach, expect, it, vi } from "vitest";
import { AccountSession } from "./accountSession";
import { BffTransport } from "./bffTransport";
import { createReportWorkflow } from "./reportWorkflow";
import { PRODUCT_JOURNAL_KEY } from "./researchProductRequests";
import { JOINT_OPERATION, type JointIdentity } from "./jointReport";
import { jointFixture, jointRun } from "./test/jointFixture";
import { syntheticProductStatus } from "./test/researchProductStatusFixture";

const report = jointFixture(), id = report.report.report_id;
const steam = report.descriptor.scope.bindings.find(binding => binding.stream === "steam_store")!;
const identity: JointIdentity = {
  operation: "joint_game_identity_manifest",
  selection: { igdb_id: 1950, selected_title: report.report.research_object.title, research_object_revision: 1 },
  requested_streams: report.descriptor.scope.requested_streams,
  verified_at: "2026-09-24T06:00:00Z", expires_at: "2026-09-25T06:00:00Z",
  fresh_source_requests: 0, report_generated: false,
  steam_candidate: { title: report.report.research_object.title, binding: steam,
    source_url: "https://store.steampowered.com/app/" + steam.provider_id + "/" }
};
const choice = { operation: JOINT_OPERATION, status: "steam_access_required", selection: identity.selection,
  steam_app_id: Number(steam.provider_id), reason: "age_gate", provider_call_count: 0, report_generated: false };
const accounts: AccountSession[] = [];
afterEach(() => {
  accounts.forEach(account => account.dispose()); accounts.length = 0;
  sessionStorage.removeItem(PRODUCT_JOURNAL_KEY); vi.restoreAllMocks();
});
function json(data: unknown, headers: Record<string, string> = {}, status = 200) {
  return new Response(JSON.stringify({ data, warnings: [], errors: [] }),
    { status, headers: { "Content-Type": "application/json", ...headers } });
}
async function setup(responseChoice: unknown = choice, productState = "failed") {
  const requestIds: string[] = [], paths: string[] = [];
  const fetcher = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const path = String(input); paths.push(path);
    if (path === "/api/v1/session") {
      const now = Date.now();
      return json({ authenticated: true, csrf_token: "c1.test." + "a".repeat(43), session: {
        session_id: "00000000-0000-4000-8000-000000000001",
        created_at: new Date(now - 1000).toISOString(), last_seen_at: new Date(now).toISOString(),
        idle_expires_at: new Date(now + 1800000).toISOString(), absolute_expires_at: new Date(now + 14400000).toISOString()
      } });
    }
    if (path === "/api/v1/reports") return json({ reports: [], active_count: 0, next_cursor: null,
      retention: { policy: "per_user_five_explicit_delete", retention_limit: 5, secure_erase_guaranteed: false } });
    if (path.startsWith("/api/v1/research-products/"))
      return json(syntheticProductStatus(path.split("/").at(-1)!, id, productState, Date.now()), {},
        productState === "running" ? 202 : 200);
    expect(path).toBe("/api/v1/research-reports/available-sources");
    const requestId = new Headers(init?.headers).get("Idempotency-Key")!;
    expect(requestId).toMatch(/^[0-9a-f-]{36}$/);
    requestIds.push(requestId);
    const body = JSON.parse(String(init?.body));
    const continued = body.steam_access_decision === "continue_without_store";
    return json(continued ? { result: jointRun(report), history_capture: {
      status: "saved", report_id: id, detail_path: "/api/v1/reports/" + id
    } } : responseChoice, { "X-GML-Product-Request": requestId,
      "X-GML-Product-State": continued ? "completed" : productState });
  });
  vi.stubGlobal("fetch", fetcher);
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: window.location.origin }));
  accounts.push(account); await account.check();
  const workflow = createReportWorkflow(account); await workflow.listReports();
  return { workflow, paths, requestIds };
}

it("handles the HTTP 200 Steam decision without a failed notice, then saves one explicitly continued report", async () => {
  const { workflow, paths, requestIds } = await setup();
  expect((await workflow.runJointReport(identity)).data).toEqual(choice);
  expect(workflow.products.snapshot()).toEqual([]);
  expect(sessionStorage.getItem(PRODUCT_JOURNAL_KEY)).toBeNull();
  // Cancel and explicitly ask again: the old fingerprint must not block the choice.
  expect((await workflow.runJointReport(identity)).data).toEqual(choice);
  const saved = await workflow.runJointReport(identity, undefined, "continue_without_store");
  expect(saved.capture).toMatchObject({ kind: "protected", value: { status: "saved", report_id: id } });
  expect(workflow.products.snapshot()).toEqual([]);
  expect(new Set(requestIds).size).toBe(3);
  expect(paths.some(path => path.includes("/research-products/"))).toBe(false);
  expect(sessionStorage.getItem(PRODUCT_JOURNAL_KEY)).toBeNull();
});

it.each([
  { ...choice, provider_call_count: 1 },
  { ...choice, report_generated: true },
  { ...choice, steam_app_id: Number(steam.provider_id) + 1 },
  { ...choice, selection: { ...identity.selection, selected_title: "Different subject" } }
])("retains recovery for a malformed or mismatched choice %#", async invalid => {
  const { workflow, requestIds } = await setup(invalid);
  const result = await workflow.runJointReport(identity);
  expect(result.data).toBeNull();
  expect(result.errors[0].category).toBe("invalid_response");
  await workflow.products.refresh(requestIds[0]);
  expect(workflow.products.snapshot()[0].status?.state).toBe("failed");
});

it.each(["running", "partial"])("does not discard contradictory %s state even for a valid choice", async state => {
  const { workflow, requestIds } = await setup(choice, state);
  await workflow.runJointReport(identity);
  await workflow.products.refresh(requestIds[0]);
  expect(workflow.products.snapshot()[0].status?.state).toBe(state);
});
