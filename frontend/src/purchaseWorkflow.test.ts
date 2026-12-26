/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { afterEach, expect, it, vi } from "vitest";
import { AccountSession } from "./accountSession";
import { BffTransport } from "./bffTransport";
import { createReportWorkflow } from "./reportWorkflow";
import { withEmptyCapacity } from "./test/capacityFetchFixture";
import { jointFixture } from "./test/jointFixture";
import { selectedPurchase } from "./steamPurchaseSelection";
import type { JointIdentity } from "./jointReport";
import original from "./test/steam-purchase-report.json";

const active = { authenticated: true, csrf_token: "c1.test." + "a".repeat(43), session: {
  session_id: "00000000-0000-0000-0000-000000000001", created_at: "2026-09-11T00:00:00Z",
  last_seen_at: "2026-09-11T01:00:00Z", idle_expires_at: "2026-09-11T02:00:00Z",
  absolute_expires_at: "2026-09-12T00:00:00Z" } };
const json = (data: unknown) => new Response(JSON.stringify({ data, errors: [], warnings: [] }),
  { headers: { "Content-Type": "application/json" } });
const report = jointFixture(original), catalog = report.steam_purchase!.catalog;
const identity: JointIdentity = {
  operation: "joint_game_identity_manifest",
  selection: { igdb_id: 1950, selected_title: "Clockwork Orchard", research_object_revision: 1 },
  requested_streams: ["steam_store"], bound_streams: ["igdb", "steam_store"], binding_exclusions: [],
  private_access: true, verified_at: "2030-10-02T06:00:00Z", expires_at: "2030-10-03T06:00:00Z",
  fresh_source_requests: 1, report_generated: false,
  steam_candidate: { title: "Clockwork Orchard",
    binding: report.descriptor.scope.bindings.find(b => b.stream === "steam_store")!,
    source_url: "https://store.steampowered.com/app/123456/" }
};
const product = { kind: "bundle", product_id: 700 } as const;
const choice = selectedPurchase(catalog, product)!;
const inspection = { operation: "steam_purchase_review", selection: identity.selection,
  catalog, requested_product: product, reviewed: choice, report_generated: false };
const confirmed = { ...identity, selection: { ...identity.selection, research_object_revision: 2 },
  purchase_selection: { ...choice, verified_at: "2030-10-02T06:01:00Z" } };
const accounts: AccountSession[] = [];
afterEach(() => { accounts.forEach(a => a.dispose()); accounts.length = 0; vi.unstubAllGlobals(); });

async function ready(confirmResult: unknown = confirmed) {
  const fetcher = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    if (String(input) === "/api/v1/session") return json(active);
    const body = JSON.parse(String(init?.body));
    return json(body.stage === "inspect" ? inspection : confirmResult);
  });
  vi.stubGlobal("fetch", withEmptyCapacity(fetcher));
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: window.location.origin }));
  accounts.push(account); await account.check();
  return { workflow: createReportWorkflow(account), fetcher };
}

it("sends inspection and confirmation through the protected bounded preparation endpoint", async () => {
  const { workflow, fetcher } = await ready();
  expect((await workflow.inspectPurchase(identity, product)).data).toEqual(inspection);
  expect((await workflow.confirmPurchase(identity, choice)).data).toEqual(confirmed);
  const calls = fetcher.mock.calls.filter(([input]) => String(input) !== "/api/v1/session");
  expect(calls).toHaveLength(2);
  for (const [input, init] of calls) {
    expect(input).toBe("/api/v1/game-identities/trial/prepare");
    expect(init?.method).toBe("POST");
    expect((init?.headers as Record<string, string>)["X-GMI-CSRF"]).toBe(active.csrf_token);
  }
  expect(JSON.parse(String(calls[0][1]?.body))).toEqual({
    action: "review_purchase", stage: "inspect", selection: identity.selection, product
  });
  expect(JSON.parse(String(calls[1][1]?.body))).toEqual({
    action: "review_purchase", stage: "confirm", selection: identity.selection, product, reviewed: choice
  });
  expect(localStorage.length).toBe(0); expect(sessionStorage.length).toBe(0);
});

it("rejects a Steam confirmation that drops the selected IGDB binding", async () => {
  const { workflow } = await ready({ ...confirmed, bound_streams: ["steam_store"] });
  const result = await workflow.confirmPurchase(identity, choice);
  expect(result.data).toBeNull();
  expect(result.errors).not.toHaveLength(0);
});

it("rejects a confirmation for a different game even when the server response is successful", async () => {
  const { workflow } = await ready({ ...confirmed, selection: { ...confirmed.selection, igdb_id: 999 } });
  const result = await workflow.confirmPurchase(identity, choice);
  expect(result.data).toBeNull();
  expect(result.errors).not.toHaveLength(0);
});
