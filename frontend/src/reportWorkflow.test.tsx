/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { webcrypto } from "node:crypto";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AccountSession } from "./accountSession";
import { withEmptyCapacity } from "./test/capacityFetchFixture";
import { syntheticJob } from "./test/researchProductJobFixture";
import { InterfaceLanguageProvider, formatUi } from "./i18n/InterfaceLanguage";
import { AccountSessionBoundary } from "./AccountSessionBoundary";
import { AutomaticResearchReportWorkspace } from "./AutomaticResearchReportWorkspace";
import {
  AutomaticReportRegenerationWorkspace
} from "./AutomaticReportRegenerationWorkspace";
import { JointReportWorkspace } from "./JointReportWorkspace";
import { jointDetail, jointFixture, jointRun } from "./test/jointFixture";
import childFixture from "./test/joint-child.json";
import { RecentReportsWorkspace } from "./RecentReportsWorkspace";
import { BffTransport } from "./bffTransport";
import { CAPTURE_STATUSES, type BffReportDetail } from "./bffWire";
import { createReportWorkflow, protectedReportSummary, useReportWorkflow, useReportDownload, type ReportHistoryDetail } from "./reportWorkflow";
import { AUTOMATIC_REPORT_OPERATION_FAMILY, publishedAutomaticReportInner } from "./automaticReportHistory";
import { type SelectedReportCore } from "./automaticResearchReport";
import { createSelectedIgdbResearchReportRunData, createSelectedWikidataResearchReportRunData,
  createSelectedIgdbWikidataResearchReportRunData, createSelectedIgdbSteamResearchReportRunData,
  createSelectedIgdbSteamBrowserResearchReportRunData, createSelectedIgdbSteamPlayerFeedbackResearchReportRunData,
  createSelectedIgdbSteamPlayerFeedbackBrowserResearchReportRunData, selectedIgdbResearchObject,
  selectedWikidataResearchObject, selectedIgdbWikidataResearchObject, selectedIgdbSteamResearchObject } from "./test/automaticResearchReportFixture";

const active = { authenticated: true, csrf_token: "c1.test." + "a".repeat(43), session: {
  session_id: "00000000-0000-0000-0000-000000000001", created_at: "2026-09-11T00:00:00Z",
  last_seen_at: "2026-09-11T01:00:00Z", idle_expires_at: "2026-09-11T02:00:00Z", absolute_expires_at: "2026-09-12T00:00:00Z" } };
const json = (data: unknown, errors: unknown[] = [], status = 200) => new Response(JSON.stringify({ data, warnings: [], errors }),
  { status, headers: { "Content-Type": "application/json" } });
function deferred<T>() { let resolve!: (value: T) => void; const promise = new Promise<T>((yes) => { resolve = yes; }); return { promise, resolve }; }
const accounts: AccountSession[] = [];
function createAccount() {
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: window.location.origin }));
  accounts.push(account); return account;
}
async function ready(next: () => Promise<Response>) {
  const fetcher = vi.fn().mockResolvedValueOnce(json(active)).mockImplementation(next);
  vi.stubGlobal("fetch", withEmptyCapacity(fetcher));
  const account = createAccount(); await account.check();
  const workflow = createReportWorkflow(account); await workflow.listReports();
  return { account, workflow, fetcher };
}
function capture(result: SelectedReportCore, status: typeof CAPTURE_STATUSES[number] = "saved") {
  return { status, report_id: result.run_metadata.report_id,
    detail_path: status === "saved" ? "/api/v1/reports/" + result.run_metadata.report_id : null };
}
function publicDetail(result: SelectedReportCore): BffReportDetail {
  const report = publishedAutomaticReportInner(result.json_export);
  const id = report.report_id;
  return { summary: { report_id: id, operation: result.operation, report_family: AUTOMATIC_REPORT_OPERATION_FAMILY[result.operation],
    saved_at: "2026-09-11T00:00:00Z", generated_at: report.generated_at, root_report_id: id, parent_report_id: null,
    generation_number: 0, research_object_id: report.research_object.research_object_id, research_object_title: report.research_object.title },
    metadata_version: 2, lineage_version: 2, refinement_kind: "initial", refinement_note: null, parent_snapshot: null,
    markdown: result.rendered_markdown, json_export: result.json_export,
    artifacts: {
      markdown: { byte_count: new TextEncoder().encode(result.rendered_markdown).length, sha256: "a".repeat(64), download_path: "/api/v1/reports/" + id + "/artifacts/markdown" },
      json: { byte_count: 123, sha256: "b".repeat(64), download_path: "/api/v1/reports/" + id + "/artifacts/json" }
    } };
}
const pairing = { pairingId: "B".repeat(22), pairingToken: "C".repeat(43), bridgeNonce: "D".repeat(22) };
const page = { pageUrl: "https://store.steampowered.com/app/10/", pageHtml: "<html>Synthetic capture</html>" };
const cases = [
  { create: createSelectedIgdbResearchReportRunData, path: "igdb-game-profile",
    run: (w: ReturnType<typeof createReportWorkflow>) => w.runIgdbGameProfileResearchReport(selectedIgdbResearchObject) },
  { create: createSelectedWikidataResearchReportRunData, path: "wikidata-game-profile",
    run: (w: ReturnType<typeof createReportWorkflow>) => w.runWikidataGameProfileResearchReport(selectedWikidataResearchObject) },
  { create: createSelectedIgdbWikidataResearchReportRunData, path: "igdb-wikidata-game-profile",
    run: (w: ReturnType<typeof createReportWorkflow>) => w.runIgdbWikidataGameProfileResearchReport(selectedIgdbWikidataResearchObject) },
  { create: createSelectedIgdbSteamResearchReportRunData, path: "igdb-steam-store-profile",
    run: (w: ReturnType<typeof createReportWorkflow>) => w.runIgdbSteamStoreResearchReport(selectedIgdbSteamResearchObject) },
  { create: createSelectedIgdbSteamPlayerFeedbackResearchReportRunData, path: "igdb-steam-store-player-feedback",
    run: (w: ReturnType<typeof createReportWorkflow>) => w.runIgdbSteamPlayerFeedbackResearchReport(selectedIgdbSteamResearchObject) },
  { create: createSelectedIgdbSteamBrowserResearchReportRunData, path: "igdb-steam-store-profile/user-page",
    run: (w: ReturnType<typeof createReportWorkflow>) => w.submitSteamBrowserPageHandoff(selectedIgdbSteamResearchObject, pairing, page) },
  { create: createSelectedIgdbSteamPlayerFeedbackBrowserResearchReportRunData, path: "igdb-steam-store-player-feedback/user-page",
    run: (w: ReturnType<typeof createReportWorkflow>) => w.submitSteamPlayerFeedbackBrowserPageHandoff(selectedIgdbSteamResearchObject, pairing, page) }
];
afterEach(() => {
  act(() => { accounts.forEach((account) => account.dispose()); }); accounts.length = 0;
  // Each fixture owns a separate browser lifetime; production recovery keeps only opaque IDs.
  sessionStorage.removeItem("gml.product-requests.v1");
  vi.restoreAllMocks(); vi.useRealTimers();
});

describe("shared report workflow using the actual bounded BFF transport", () => {
  it("preserves a definite daily refusal and its reset without starting recovery reads", async () => {
    const reset = "2026-10-09T00:00:00Z";
    const { workflow, fetcher } = await ready(async () => json(null, [
      { code: "research_daily_reports", resets_at: reset }
    ], 429));
    const result = await workflow.runIgdbGameProfileResearchReport(selectedIgdbResearchObject);
    expect(result.data).toBeNull();
    expect(result.errors).toEqual([expect.objectContaining({
      category: "research_daily_reports", resets_at: reset,
      message: "Today's report allowance is fully used or reserved. This request did not start. Saved reports and PDFs remain available."
    })]);
    expect(result.errors[0].check_library).not.toBe(true);
    expect(workflow.products.snapshot()).toEqual([]);
    expect(fetcher.mock.calls.filter(([, init]) => init?.method === "POST")).toHaveLength(1);
    expect(fetcher.mock.calls.filter(([path]) => String(path).startsWith("/api/v1/research-products/"))).toHaveLength(0);
  });
  it("checks only the original paid request after an unclassified 403 and a valid login", async () => {
    const { workflow, fetcher, account } = await ready(async () => json(null, [], 503));
    const epoch = account.snapshot().epoch;
    let id = "";
    fetcher.mockImplementation(async (path: string, init: RequestInit) => {
      if (path === "/api/v1/session") return json(active);
      if (init.method === "POST") {
        id = new Headers(init.headers).get("Idempotency-Key")!;
        return json(null, [{ code: "forbidden", message: "The research request was not authorized." }], 403);
      }
      return json(null, [{ code: "service_unavailable" }], 503);
    });
    const refused = await workflow.runIgdbGameProfileResearchReport(selectedIgdbResearchObject);
    expect(refused.data).toBeNull();
    expect(refused.errors[0]).toMatchObject({ category: "forbidden", message: expect.stringContaining("refused") });
    expect(account.snapshot()).toMatchObject({ status: "authenticated", epoch });
    await waitFor(() => expect(workflow.products.snapshot()[0]?.phase).toBe("unavailable"));
    const duplicate = await workflow.runIgdbGameProfileResearchReport(selectedIgdbResearchObject);
    expect(duplicate.errors[0]).toMatchObject({ category: "research_product_pending", recovery_request_id: id });
    expect(fetcher.mock.calls.map(([path, init]) => [path, init.method])).toEqual([
      ["/api/v1/session", "GET"], ["/api/v1/research-reports/igdb-game-profile", "POST"],
      ["/api/v1/session", "GET"], ["/api/v1/research-products/" + id, "GET"]
    ]);
  });
  it("binds only the uncertain paid response to its exact product recovery", async () => {
    const { workflow, fetcher } = await ready(async () => { throw new TypeError("Offline test interruption"); });
    let requestId = "";
    fetcher.mockImplementation(async (path: string, init?: RequestInit) => {
      if (init?.method === "POST") {
        requestId = new Headers(init.headers).get("Idempotency-Key") ?? "";
        throw new TypeError("Offline test interruption");
      }
      expect(path).toBe("/api/v1/research-products/" + requestId);
      return json(null, [{ code: "service_unavailable" }], 503);
    });
    const reply = await workflow.runIgdbGameProfileResearchReport(selectedIgdbResearchObject);
    expect(reply.errors[0]).toMatchObject({ category: "network_unavailable",
      recovery_request_id: requestId, check_library: true });
    await waitFor(() => expect(workflow.products.snapshot()[0]?.phase).toBe("unavailable"));
    expect(fetcher.mock.calls.filter(([, init]) => init?.method === "POST")).toHaveLength(1);
    expect(fetcher.mock.calls.filter(([path]) => path === "/api/v1/research-products/" + requestId)).toHaveLength(1);
  });
  it("binds one POST then recovers the same product using only GETs", async () => {
    const pending = deferred<Response>(), { workflow, fetcher } = await ready(() => pending.promise);
    let requestId = "", complete = false;
    fetcher.mockImplementation((path: string, init?: RequestInit) => {
      if (init?.method === "POST") {
        requestId = new Headers(init.headers).get("Idempotency-Key") ?? "";
        return pending.promise;
      }
      expect(path).toBe("/api/v1/research-products/" + requestId);
      return Promise.resolve(json({ operation: "research_product_status", request_id: requestId,
        state: complete ? "completed" : "running", report_id: complete ? "report-0123456789ab" : null,
        created_at: "2026-10-08T12:00:00Z", closed_at: complete ? "2026-10-08T12:10:00Z" : null,
        stages: [{ stage: "extraction", state: complete ? "complete" : "output_received" },
          { stage: "synthesis", state: complete ? "complete" : "running" }] }, [], complete ? 200 : 202));
    });
    const first = workflow.runIgdbGameProfileResearchReport(selectedIgdbResearchObject);
    const duplicate = await workflow.runIgdbGameProfileResearchReport(selectedIgdbResearchObject);
    expect(duplicate.errors[0]).toMatchObject({ category: "research_product_pending",
      recovery_request_id: requestId,
      message: "This request has already been submitted. Its existing status will be checked; no duplicate was started." });
    pending.resolve(json(null, [{ code: "service_unavailable" }], 503));
    await first;
    await waitFor(() => expect(workflow.products.snapshot()[0]?.status?.state).toBe("running"));
    complete = true; await workflow.products.refresh(requestId);
    expect(workflow.products.snapshot()[0]).toMatchObject({ phase: "finished",
      status: { state: "completed", report_id: "report-0123456789ab" } });
    const again = await workflow.runIgdbGameProfileResearchReport(selectedIgdbResearchObject);
    expect(again.errors[0]).toMatchObject({ category: "research_product_completed",
      message: "Request completed. Saved results are available." });
    expect(fetcher.mock.calls.filter(([, init]) => init?.method === "POST")).toHaveLength(1);
    expect(fetcher.mock.calls.filter(([path]) => path === "/api/v1/research-products/" + requestId)).toHaveLength(2);
  });
  it.each(CAPTURE_STATUSES.flatMap((status) => ["result first", "check first"].map((order) => ({ status, order }))))(
    "releases the original generation once with $status, $order", async ({ status, order }) => {
      const report = deferred<Response>(), fresh = deferred<Response>(), held = deferred<void>();
      const { account, workflow, fetcher } = await ready(() => report.promise);
      const originalLease = account.lease.bind(account);
      vi.spyOn(account, "lease").mockImplementation(() => {
        const lease = originalLease();
        return { ...lease, confirmed: (signal) => { held.resolve(); return lease.confirmed!(signal); } };
      });
      const controller = new AbortController(), accepted = vi.fn();
      const request = workflow.runIgdbGameProfileResearchReport(selectedIgdbResearchObject, controller.signal).then((reply) => { accepted(reply); return reply; });
      fetcher.mockReturnValueOnce(fresh.promise);
      const checking = account.check();
      expect(fetcher.mock.calls[1][1].signal.aborted).toBe(false);
      await expect(workflow.listReports()).rejects.toHaveProperty("name", "AbortError");
      const { history_capture: omitted, ...result } = createSelectedIgdbResearchReportRunData();
      expect(omitted).toBe("not_configured");
      if (order === "result first") {
        report.resolve(json({ result, history_capture: capture(result, status) }));
        await held.promise; expect(accepted).not.toHaveBeenCalled();
        fresh.resolve(json(active)); await checking;
      } else {
        fresh.resolve(json(active)); await checking;
        report.resolve(json({ result, history_capture: capture(result, status) }));
      }
      const reply = await request;
      expect(reply.data).toEqual(result); expect(reply.capture).toEqual({ kind: "protected", value: capture(result, status) });
      expect(accepted).toHaveBeenCalledTimes(1); expect(fetcher).toHaveBeenCalledTimes(3);
      expect(workflow.current()).toBe(true);
    }
  );
  it.each(["cancel", "new credentials", "401", "403"] as const)(
    "does not accept a generation interleaved with checking after %s", async (event) => {
      const report = deferred<Response>(), fresh = deferred<Response>(), held = deferred<void>();
      const { account, workflow, fetcher } = await ready(() => report.promise);
      const originalLease = account.lease.bind(account);
      vi.spyOn(account, "lease").mockImplementation(() => {
        const lease = originalLease();
        return { ...lease, confirmed: (signal) => { held.resolve(); return lease.confirmed!(signal); } };
      });
      const controller = new AbortController();
      const request = workflow.runIgdbGameProfileResearchReport(selectedIgdbResearchObject, controller.signal);
      const rejected = expect(request).rejects.toHaveProperty("name", "AbortError");
      fetcher.mockReturnValueOnce(fresh.promise);
      const checking = account.check();
      const epoch = account.snapshot().epoch;
      if (event === "401" || event === "403") {
        const review = deferred<Response>();
        if (event === "403") fetcher.mockReturnValueOnce(review.promise);
        report.resolve(new Response("malformed", { status: Number(event) }));
        if (event === "403") {
          await held.promise;
          expect(account.snapshot().reviewingAccess).toBe(true);
          fresh.resolve(json(active));
          await waitFor(() => expect(fetcher.mock.calls.filter(([path]) => path === "/api/v1/session")).toHaveLength(3));
          expect(account.snapshot().status).toBe("checking");
          review.resolve(json({ authenticated: false, csrf_token: null, session: null }));
        }
        await rejected;
        expect(account.snapshot().epoch).toBeGreaterThan(epoch);
      } else {
        const { history_capture: omitted, ...result } = createSelectedIgdbResearchReportRunData();
        expect(omitted).toBe("not_configured");
        report.resolve(json({ result, history_capture: capture(result) })); await held.promise;
        if (event === "cancel") controller.abort();
      }
      fresh.resolve(json(event === "new credentials" ? { ...active, csrf_token: "c1.next." + "b".repeat(43) } : active));
      await checking; await rejected;
      expect(fetcher.mock.calls.filter(([url]) => String(url).endsWith("/igdb-game-profile"))).toHaveLength(1);
      if (event === "cancel") expect(workflow.current()).toBe(true);
      else expect(workflow.current()).toBe(false);
    }
  );
  it.each(cases)("accepts the actual generation wrapper for $path without adding legacy metadata", async ({ create, path, run }) => {
    const { history_capture: omitted, ...result } = create();
    expect(omitted).toBe("not_configured");
    const { workflow, fetcher } = await ready(() => Promise.resolve(json({ result, history_capture: capture(result) })));
    const reply = await run(workflow);
    expect(reply.data).toEqual(result);
    expect(reply.capture).toEqual({ kind: "protected", value: capture(result) });
    expect(reply.data).not.toHaveProperty("history_capture");
    expect(fetcher.mock.calls[1][0]).toBe("/api/v1/research-reports/" + path);
    expect(fetcher.mock.calls[1][1].headers["X-GMI-CSRF"]).toBe(active.csrf_token);
    const headers = new Headers(fetcher.mock.calls[1][1].headers);
    expect(headers.get("Idempotency-Key")).toMatch(/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/);
    expect(headers.get("Idempotency-Key")).not.toBe(headers.get("X-GML-Request-ID"));
    expect(JSON.parse(fetcher.mock.calls[1][1].body)).not.toHaveProperty("owner");
    if (path.endsWith("/user-page")) expect(JSON.parse(fetcher.mock.calls[1][1].body)).toMatchObject({
      handoff_stage: "submit", pairing_id: pairing.pairingId, pairing_token: pairing.pairingToken, page_html: page.pageHtml
    });
  });
  it.each(CAPTURE_STATUSES)("keeps %s distinct and never replays generation", async (status) => {
    const { history_capture: omitted, ...result } = createSelectedIgdbResearchReportRunData();
    const { workflow, fetcher } = await ready(() => Promise.resolve(json({ result, history_capture: capture(result, status) })));
    const reply = await workflow.runIgdbGameProfileResearchReport(selectedIgdbResearchObject);
    expect(reply.capture).toEqual({ kind: "protected", value: capture(result, status) });
    expect(reply.data).toEqual(result); expect(fetcher).toHaveBeenCalledTimes(2);
  });
  it("keeps BFF history detail tagged and validates a fresh server intent against its public parent", async () => {
    const detail = publicDetail(createSelectedIgdbResearchReportRunData());
    const intent = { operation: "research_report_regeneration_intent_create", regeneration_intent_id: "A".repeat(43),
      parent_report_id: detail.summary.report_id, generation_operation: detail.summary.operation, report_family: detail.summary.report_family,
      execution_kind: "direct", expires_at: new Date(Date.now() + 600_000).toISOString(),
      research_object: { research_object_id: detail.summary.research_object_id, title: detail.summary.research_object_title } };
    let next: unknown = detail;
    const { workflow, fetcher } = await ready(() => Promise.resolve(json(next)));
    const opened = await workflow.readReport(detail.summary.report_id);
    expect(opened.data?.kind).toBe("protected");
    expect(opened.data?.value).toEqual(detail);
    expect(opened.data?.value).not.toHaveProperty("operation_metadata");
    const parent: ReportHistoryDetail = { kind: "protected", value: detail, summary: protectedReportSummary(detail.summary) };
    next = intent;
    expect((await workflow.createReportRegenerationIntent(parent)).data).toEqual(intent);
    expect(fetcher.mock.calls[2][0]).toBe("/api/v1/reports/" + detail.summary.report_id + "/regeneration-intents");
    expect(fetcher.mock.calls[2][1].body).toBe("{}");
    for (const bad of [{ ...intent, parent_report_id: "report-ffffffffffff" }, { ...intent, execution_kind: "browser_assisted" },
      { ...intent, expires_at: "2020-01-01T00:00:00Z" }, { ...intent, research_object: { ...intent.research_object, title: "Another game" } }]) {
      next = bad; expect((await workflow.createReportRegenerationIntent(parent)).data).toBeNull();
    }
  });
  it("does not let a malformed current 401 remain authenticated or let a late old 401 replace a new observation", async () => {
    let pending = deferred<Response>();
    const { account, workflow, fetcher } = await ready(() => pending.promise);
    vi.stubGlobal("fetch", fetcher);
    const old = workflow.listReports();
    const rejected = expect(old).rejects.toHaveProperty("name", "AbortError");
    account.invalidate();
    fetcher.mockResolvedValueOnce(json(active));
    await account.check();
    pending.resolve(new Response("untrusted", { status: 401 }));
    await rejected;
    expect(account.snapshot().status).toBe("authenticated");
    pending = deferred<Response>();
    const current = createReportWorkflow(account).listReports();
    const currentRejected = expect(current).rejects.toHaveProperty("name", "AbortError");
    pending.resolve(new Response("untrusted", { status: 401 }));
    await currentRejected;
    expect(account.snapshot()).toMatchObject({ status: "anonymous", session: null, revocationIntent: null });
    expect(account.snapshot().note).toContain("Sign in");
    await expect(workflow.listReports()).rejects.toHaveProperty("name", "AbortError");
  });
});

function DownloadProbe({ detail, enabled = true }: { detail: BffReportDetail; enabled?: boolean }) {
  const download = useReportDownload(detail, enabled);
  return <><button disabled={download.busy} onClick={() => void download.start("json", "safe-report.json", "must not be saved", detail)}>Save exact artifact</button>
    <p role="status">{download.note}</p></>;
}
async function downloadSetup(waitEntered?: () => void) {
  vi.stubGlobal("crypto", webcrypto);
  const bytes = new TextEncoder().encode('{  "exact" : "saved bytes" }\n');
  const digest = await webcrypto.subtle.digest("SHA-256", bytes);
  const detail = publicDetail(createSelectedIgdbResearchReportRunData());
  detail.artifacts.json.byte_count = bytes.length;
  detail.artifacts.json.sha256 = Array.from(new Uint8Array(digest), (value) => value.toString(16).padStart(2, "0")).join("");
  const urls = vi.fn((_blob: Blob) => "blob:task-artifact"), revoke = vi.fn(), click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => undefined);
  Object.defineProperty(URL, "createObjectURL", { configurable: true, value: urls });
  Object.defineProperty(URL, "revokeObjectURL", { configurable: true, value: revoke });
  const read = deferred<Response>();
  const fetcher = vi.fn().mockResolvedValueOnce(json(active)).mockReturnValueOnce(read.promise);
  vi.stubGlobal("fetch", fetcher); const account = createAccount();
  if (waitEntered) {
    const lease = account.lease.bind(account);
    vi.spyOn(account, "lease").mockImplementation(() => {
      const permit = lease();
      return { ...permit, confirmed: (signal) => { waitEntered(); return permit.confirmed!(signal); } };
    });
  }
  const view = render(<AccountSessionBoundary account={account}><DownloadProbe detail={detail} /></AccountSessionBoundary>);
  await screen.findByRole("button", { name: "Save exact artifact" });
  fireEvent.click(screen.getByRole("button", { name: "Save exact artifact" }));
  return { account, bytes, detail, urls, revoke, click, read, fetcher, view };
}
describe("saved download ownership", () => {
  it.each(["same session", "new credentials", "changed detail"] as const)(
    "gates the one pending saved artifact through a foreground check: %s", async (outcome) => {
      const fresh = deferred<Response>(), held = deferred<void>();
      const task = await downloadSetup(() => held.resolve());
      task.fetcher.mockReturnValueOnce(fresh.promise);
      let checking!: Promise<void>;
      act(() => { checking = task.account.check(); });
      await act(async () => {
        task.read.resolve(new Response(task.bytes, { headers: { "Content-Type": "application/json" } }));
        await held.promise;
      });
      expect(task.urls).not.toHaveBeenCalled(); expect(task.click).not.toHaveBeenCalled();
      if (outcome === "changed detail") task.view.rerender(<AccountSessionBoundary account={task.account}>
        <DownloadProbe detail={{ ...task.detail }} />
      </AccountSessionBoundary>);
      await act(async () => {
        fresh.resolve(json(outcome === "new credentials" ? { ...active, csrf_token: "c1.next." + "b".repeat(43) } : active));
        await checking;
      });
      expect(task.click).toHaveBeenCalledTimes(outcome === "same session" ? 1 : 0);
      expect(task.fetcher).toHaveBeenCalledTimes(3);
      if (outcome === "same session") {
        const blob: Blob = task.urls.mock.calls[0][0];
        const actual = await new Promise<ArrayBuffer>((resolve) => {
          const reader = new FileReader(); reader.onload = () => resolve(reader.result as ArrayBuffer); reader.readAsArrayBuffer(blob);
        });
        expect(Array.from(new Uint8Array(actual))).toEqual(Array.from(task.bytes));
        act(() => task.account.invalidate());
        expect(task.revoke).toHaveBeenCalledExactlyOnceWith("blob:task-artifact");
      }
    }
  );
  it("hands the exact verified bytes to Blob and revokes its URL on session invalidation", async () => {
    const task = await downloadSetup();
    await act(async () => { task.read.resolve(new Response(task.bytes, { headers: { "Content-Type": "application/json" } })); });
    await waitFor(() => expect(task.click).toHaveBeenCalledTimes(1));
    expect(screen.getByText(
      "Original verified. Download requested; check your browser's download list to confirm it was saved."
    )).toHaveAttribute("role", "status");
    const blob: Blob = task.urls.mock.calls[0][0];
    const actual = await new Promise<ArrayBuffer>((resolve, reject) => {
      const reader = new FileReader(); reader.onload = () => resolve(reader.result as ArrayBuffer); reader.onerror = reject; reader.readAsArrayBuffer(blob);
    });
    expect(Array.from(new Uint8Array(actual))).toEqual(Array.from(task.bytes));
    expect(document.querySelector("a[download]")).toBeNull();
    act(() => { task.account.invalidate(); });
    expect(task.revoke).toHaveBeenCalledWith("blob:task-artifact");
  });
  it.each(["epoch", "detail", "hidden", "unmount", "wrong hash", "401"])("prevents a pending artifact from being delivered after %s", async (change) => {
    const task = await downloadSetup();
    if (change === "epoch") act(() => { task.account.invalidate(); });
    if (change === "detail" || change === "hidden") task.view.rerender(<AccountSessionBoundary account={task.account}>
      <DownloadProbe detail={change === "detail" ? { ...task.detail } : task.detail} enabled={change !== "hidden"} />
    </AccountSessionBoundary>);
    if (change === "unmount") task.view.unmount();
    await act(async () => { task.read.resolve(change === "401" ? new Response("not JSON", { status: 401 })
      : new Response(change === "wrong hash" ? new Uint8Array(task.bytes.length) : task.bytes, { headers: { "Content-Type": "application/json" } })); });
    expect(task.urls).not.toHaveBeenCalled(); expect(task.click).not.toHaveBeenCalled();
    if (change === "401") {
      expect(task.account.snapshot()).toMatchObject({ status: "anonymous", session: null, revocationIntent: null });
      expect(task.account.snapshot().note).toContain("Sign in");
    }
  });
});

function parentDetail(result: SelectedReportCore, id = "report-222222222222"): BffReportDetail {
  const copy = structuredClone(result);
  copy.run_metadata.report_id = id;
  publishedAutomaticReportInner(copy.json_export).report_id = id;
  return publicDetail(copy);
}
function tag(detail: BffReportDetail): ReportHistoryDetail {
  return { kind: "protected", value: detail, summary: protectedReportSummary(detail.summary) };
}
function regenerationIntent(detail: BffReportDetail, browser = false) {
  return { operation: "research_report_regeneration_intent_create", regeneration_intent_id: "A".repeat(43),
    parent_report_id: detail.summary.report_id, generation_operation: detail.summary.operation,
    report_family: detail.summary.report_family, execution_kind: browser ? "browser_assisted" : "direct",
    expires_at: new Date(Date.now() + 600_000).toISOString(),
    research_object: { research_object_id: detail.summary.research_object_id, title: detail.summary.research_object_title } };
}

describe("protected foreground and shared workspace integration", () => {
  it("keeps a trusted unknown outcome linked to the original report request", async () => {
    const { workflow, fetcher } = await ready(async () => json(null, [], 503));
    let id = "";
    fetcher.mockImplementation(async (_url: string, init: RequestInit) => {
      if (init.method !== "POST") return json(null, [{ code: "service_unavailable" }], 503);
      const headers = new Headers(init.headers);
      id = headers.get("Idempotency-Key")!;
      const response = json(null, [{ code: "service_unavailable", message: "The research service is unavailable." }], 503);
      response.headers.set("X-GML-Request-ID", headers.get("X-GML-Request-ID")!);
      response.headers.set("X-GML-Error-Class", "outcome_unknown");
      return response;
    });
    const result = await workflow.runIgdbGameProfileResearchReport(selectedIgdbResearchObject);
    expect(result.errors[0]).toMatchObject({ recovery_request_id: id, check_library: true,
      message: expect.stringContaining("outcome is unknown") });
    expect(fetcher.mock.calls.filter(([, init]) => init?.method === "POST")).toHaveLength(1);
  });

  it.each(["ordinary", "regeneration"])("does not label an accepted %s task as failed", async kind => {
    const detail = publicDetail(createSelectedIgdbResearchReportRunData()), parent = tag(detail);
    const fetcher = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url === "/api/v1/session") return json(active);
      if (url.endsWith("/regeneration-intents")) return json(regenerationIntent(detail));
      if (init?.method !== "POST") return json(null, [], 503);
      const id = new Headers(init.headers).get("Idempotency-Key")!;
      return json({ ...syntheticJob(), request_id: id, status_url: "/api/v1/research-products/" + id }, [], 202);
    });
    vi.stubGlobal("fetch", withEmptyCapacity(fetcher));
    const account = createAccount();
    render(<AccountSessionBoundary account={account}>{kind === "ordinary"
      ? <AutomaticResearchReportWorkspace active surface="selected" selectedResearchObject={selectedIgdbResearchObject}
          selectedIgdbSteamResearchObject={selectedIgdbSteamResearchObject} />
      : <AutomaticReportRegenerationWorkspace parent={parent} selectedParentId={parent.summary.id} />
    }</AccountSessionBoundary>);
    if (kind === "ordinary") {
      fireEvent.click(await screen.findByRole("button", { name: "Generate Steam Store report" }));
    } else {
      fireEvent.click(await screen.findByRole("button", { name: "Regenerate same scope" }));
      fireEvent.click(await screen.findByRole("button", { name: "Confirm regeneration" }));
    }
    await screen.findByText("Request accepted. Waiting for its turn; processing has not started.");
    expect(screen.queryByText(/Latest attempt failed|Same-scope regeneration failed safely/)).toBeNull();
  });

  it.each(["en", "zh-CN", "zh-TW"] as const)("keeps the previous result distinct from an unknown outcome in %s", async language => {
    const { history_capture: omitted, ...result } = createSelectedIgdbSteamResearchReportRunData();
    expect(omitted).toBe("not_configured");
    let submissions = 0;
    const fetcher = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url === "/api/v1/session") return json(active);
      if (!url.endsWith("/igdb-steam-store-profile")) return json(null, [{ code: "service_unavailable" }], 503);
      if (++submissions === 1) return json({ result, history_capture: capture(result) });
      const response = json(null, [{ code: "service_unavailable", message: "The research service is unavailable." }], 503);
      response.headers.set("X-GML-Request-ID", new Headers(init?.headers).get("X-GML-Request-ID")!);
      response.headers.set("X-GML-Error-Class", "outcome_unknown");
      return response;
    });
    vi.stubGlobal("fetch", withEmptyCapacity(fetcher));
    const t = (text: string) => formatUi(text, language);
    render(<InterfaceLanguageProvider initialLanguage={language}><AccountSessionBoundary account={createAccount()}>
      <AutomaticResearchReportWorkspace active surface="selected" selectedResearchObject={selectedIgdbResearchObject}
        selectedIgdbSteamResearchObject={selectedIgdbSteamResearchObject} />
    </AccountSessionBoundary></InterfaceLanguageProvider>);
    const generate = await screen.findByRole("button", { name: t("Generate Steam Store report") });
    await waitFor(() => expect(generate).toBeEnabled());
    await act(async () => { fireEvent.click(generate); });
    await waitFor(() => expect(generate).toBeEnabled());
    await act(async () => { fireEvent.click(generate); });
    expect(screen.getByText(t("The outcome is unknown. Check the record before taking any further action."))).toBeVisible();
    expect(screen.queryByText(t("Latest attempt failed"))).toBeNull();
    expect(screen.getByText(t("Previous successful result"), { selector: "h2" })).toBeVisible();
    expect(submissions).toBe(2);
  });

  describe.each(["ordinary", "joint"] as const)("%s regeneration", kind => {
    it.each(["accepted", "lost"])("keeps a single parent request while the receipt is %s", async outcome => {
      const detail = kind === "ordinary" ? publicDetail(createSelectedIgdbResearchReportRunData()) : jointDetail(jointFixture());
      const parent = { kind: "protected" as const, value: detail, summary: protectedReportSummary(detail.summary) };
      const account = createAccount(), posts: string[] = [], ids: string[] = [];
      let terminal = false, workflow!: ReturnType<typeof useReportWorkflow>;
      function Workspace() {
        workflow = useReportWorkflow();
        return kind === "ordinary" ? <AutomaticReportRegenerationWorkspace parent={parent} selectedParentId={parent.summary.id} />
          : <JointReportWorkspace parent={parent} />;
      }
      vi.stubGlobal("fetch", withEmptyCapacity(async (input, init) => {
        const path = String(input);
        if (path === "/api/v1/session") return json(active);
        if (init?.method === "POST") {
          if (path.endsWith("/regeneration-intents")) {
            posts.push("intent");
            return json({ ...regenerationIntent(detail), regeneration_intent_id: (posts.length === 1 ? "A" : "B").repeat(43) });
          }
          posts.push("run");
          ids.push(new Headers(init.headers).get("Idempotency-Key")!);
          if (outcome === "lost") throw new TypeError("Synthetic interruption");
        } else if (!terminal) return json(null, [{ code: "service_unavailable" }], 503);
        const id = ids[0];
        return json({ ...syntheticJob(terminal ? "cancelled" : "queued"), revision: terminal ? 7 : 6,
          request_id: id, status_url: "/api/v1/research-products/" + id }, [], terminal ? 200 : 202);
      }));
      const mount = (key: string) => <AccountSessionBoundary account={account}><Workspace key={key} /></AccountSessionBoundary>;
      const view = render(mount("first"));
      const open = () => screen.getByText(kind === "ordinary" ? "Regenerate same scope" : "Create same-scope report", { selector: "button" });
      const confirm = kind === "ordinary" ? "Confirm regeneration" : "Confirm new report";
      async function submit() {
        fireEvent.click(open());
        const button = await screen.findByText(confirm, { selector: "button" });
        await act(async () => { fireEvent.click(button); });
      }
      await waitFor(() => expect(open()).toBeEnabled());
      await submit();
      await waitFor(() => expect(workflow.products.snapshot()[0]?.phase).toBe(outcome === "lost" ? "unavailable" : "waiting"));
      view.rerender(mount("reopened"));
      if (!open().hasAttribute("disabled")) await submit();
      expect(posts).toEqual(["intent", "run"]);
      expect(open()).toBeDisabled();
      expect((await workflow.createReportRegenerationIntent(parent)).errors[0].recovery_request_id).toBe(ids[0]);
      const duplicate = kind === "ordinary" ? await workflow.runReportRegenerationIntent(parent, "B".repeat(43))
        : await workflow.runJointContinuation(detail, "B".repeat(43));
      expect(duplicate.errors[0].recovery_request_id).toBe(ids[0]);
      expect(posts).toEqual(["intent", "run"]);
      terminal = true;
      await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Refresh status" })); });
      expect(workflow.products.snapshot()[0]).toMatchObject({ requestId: ids[0], phase: "finished" });
      expect(open()).toBeEnabled();
      await submit();
      expect(posts).toEqual(["intent", "run", "intent", "run"]);
      expect(new Set(ids).size).toBe(2);
    });
  });

  it("keeps regeneration isolated by immutable parent and permits a new intent after confirmed non-admission", async () => {
    const first = tag(parentDetail(createSelectedIgdbResearchReportRunData()));
    const second = tag(parentDetail(createSelectedIgdbResearchReportRunData(), "report-333333333333"));
    const { workflow, fetcher } = await ready(async () => json(null, [], 503));
    const posts: string[] = [];
    fetcher.mockImplementation(async (url: string, init: RequestInit) => {
      posts.push(url);
      if (url.endsWith("/regeneration-intents")) {
        return json(regenerationIntent(parentDetail(createSelectedIgdbResearchReportRunData(), second.summary.id)));
      }
      if (posts.length === 1) {
        const id = new Headers(init.headers).get("Idempotency-Key")!;
        return json({ ...syntheticJob(), request_id: id, status_url: "/api/v1/research-products/" + id }, [], 202);
      }
      return json(null, [{ code: "research_daily_reports", resets_at: "2026-10-09T00:00:00Z" }], 429);
    });
    await workflow.runReportRegenerationIntent(first, "A".repeat(43));
    expect(workflow.pendingRegeneration(first)?.phase).toBe("waiting");
    expect(workflow.pendingRegeneration(second)).toBeUndefined();
    expect((await workflow.createReportRegenerationIntent(second)).data).not.toBeNull();
    const refused = await workflow.runReportRegenerationIntent(second, "B".repeat(43));
    expect(refused.errors[0].category).toBe("research_daily_reports");
    expect(workflow.pendingRegeneration(second)).toBeUndefined();
    expect((await workflow.createReportRegenerationIntent(second)).data).not.toBeNull();
    expect(workflow.pendingRegeneration(first)?.phase).toBe("waiting");
    expect(posts).toHaveLength(4);
  });

  it.each(["503", "commit_uncertain", "save_unavailable"])(
    "keeps the original joint regeneration pending after unconfirmed publication (%s)", async outcome => {
      const detail = jointDetail(jointFixture()), parent = tag(detail), child = jointRun(jointFixture(childFixture));
      const { workflow, fetcher } = await ready(async () => json(null, [], 503));
      let id = "", finished = false;
      fetcher.mockImplementation(async (path: string, init: RequestInit) => {
        if (init.method === "POST") {
          id = new Headers(init.headers).get("Idempotency-Key")!;
          if (outcome === "503") return json(null, [{ code: "report_publication_response_unavailable",
            message: "Publication was attempted, but its response is unavailable. Saving is not confirmed by this response." }], 503);
          // An inconsistent 200 must not release the original task either.
          return json({ result: child, history_capture: { status: outcome, report_id: child.run_metadata.report_id, detail_path: null } });
        }
        if (!finished) return json(null, [{ code: "service_unavailable" }], 503);
        return json({ ...syntheticJob("completed"), request_id: id, status_url: path, report_id: child.run_metadata.report_id });
      });
      const first = await workflow.runJointContinuation(detail, "A".repeat(43));
      expect(first.data).toBeNull();
      expect(first.errors[0]).toMatchObject({ recovery_request_id: id, check_library: true,
        category: outcome === "503" ? "report_publication_response_unavailable" : "invalid_response" });
      await waitFor(() => expect(workflow.pendingRegeneration(parent)?.phase).toBe("unavailable"));
      expect((await workflow.createReportRegenerationIntent(parent)).errors[0].recovery_request_id).toBe(id);
      expect((await workflow.runJointContinuation(detail, "B".repeat(43))).errors[0].recovery_request_id).toBe(id);
      finished = true;
      await workflow.products.refresh(id);
      expect(workflow.pendingRegeneration(parent)).toBeUndefined();
      expect(fetcher.mock.calls.slice(1).map(([path, init]) => [path, init.method])).toEqual([
        ["/api/v1/research-reports/regeneration-intents/run", "POST"],
        ["/api/v1/research-products/" + id, "GET"], ["/api/v1/research-products/" + id, "GET"]
      ]);
    }
  );

  it.each(cases.filter(({ path }) => path.endsWith("/user-page")))(
    "ignores an already queued pairing expiry after regeneration capture: $path", async ({ create, path }) => {
      Object.defineProperty(HTMLElement.prototype, "scrollIntoView", { configurable: true, value: vi.fn() });
      vi.useFakeTimers({ toFake: ["Date", "setTimeout", "clearTimeout"] });
      const start = Date.now(), response = deferred<Response>();
      const { history_capture: omitted, ...result } = create();
      expect(omitted).toBe("not_configured");
      const detail = parentDetail(result), parent = tag(detail);
      const paired = {
        operation: path.includes("player-feedback") ? "research_report_regeneration_igdb_steam_store_player_feedback_browser_page_pairing"
          : "research_report_regeneration_igdb_steam_store_browser_page_pairing",
        pairing_id: pairing.pairingId, pairing_token: pairing.pairingToken, bridge_nonce: pairing.bridgeNonce,
        expires_at: new Date(start + 1000).toISOString(), capture_protocol: "steam_store_browser_parser_capsule_v1",
        research_object: { igdb_id: selectedIgdbSteamResearchObject.igdbId,
          selected_title: selectedIgdbSteamResearchObject.selectedTitle, steam_app_id: selectedIgdbSteamResearchObject.steamAppId,
          steam_expected_title: selectedIgdbSteamResearchObject.steamExpectedTitle,
          research_object_revision: selectedIgdbSteamResearchObject.researchObjectRevision }
      };
      const fetcher = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input), body = typeof init?.body === "string" ? JSON.parse(init.body) : {};
        if (url === "/api/v1/session") return Promise.resolve(json(active));
        if (url.endsWith("/regeneration-intents")) return Promise.resolve(json(regenerationIntent(detail, true)));
        if (body.handoff_stage === "begin") return Promise.resolve(json(paired));
        return response.promise;
      });
      vi.stubGlobal("fetch", withEmptyCapacity(fetcher));
      const account = createAccount();
      await act(async () => { render(<AccountSessionBoundary account={account}><AutomaticReportRegenerationWorkspace
        parent={parent} selectedParentId={parent.summary.id} /></AccountSessionBoundary>); });
      let queuedExpiry!: () => void;
      const schedule = setTimeout;
      const expirySpy = vi.spyOn(window, "setTimeout").mockImplementation((handler, delay, ...args) => {
        if (delay === 1000 && typeof handler === "function") queuedExpiry = () => handler(...args);
        return schedule(handler, delay, ...args);
      });
      try {
        fireEvent.click(screen.getByText("Regenerate same scope", { selector: "button" }));
        await act(async () => { fireEvent.click(screen.getByText("Confirm regeneration", { selector: "button" })); });
      } finally { expirySpy.mockRestore(); }
      expect(document.getElementById("gmi-steam-page-handoff-marker")).not.toBeNull();
      expect(queuedExpiry).toBeTypeOf("function");
      const message = { type: "gmi.steam-page-handoff.capture.v1", handoff_protocol: "gmi_steam_page_handoff_v1",
        capture_protocol: paired.capture_protocol, pairing_id: paired.pairing_id, bridge_nonce: paired.bridge_nonce,
        steam_app_id: paired.research_object.steam_app_id, research_object_revision: paired.research_object.research_object_revision,
        page_url: "https://store.steampowered.com/app/" + paired.research_object.steam_app_id + "/",
        page_html: "<html>Synthetic regeneration capture</html>" };
      const send = () => window.dispatchEvent(new MessageEvent("message", { data: message, origin: window.location.origin, source: window }));
      act(() => { vi.setSystemTime(start + 999); send(); send(); vi.setSystemTime(start + 1001); queuedExpiry(); });
      const submitted = fetcher.mock.calls.filter(([, init]) => init?.body && JSON.parse(String(init.body)).handoff_stage === "submit");
      expect(submitted).toHaveLength(1);
      expect.soft(submitted[0][1]!.signal!.aborted).toBe(false);
      expect.soft(screen.queryByText("The intent or browser pairing expired. Start a new regeneration attempt.")).toBeNull();
      await act(async () => { response.resolve(json({ result, history_capture: capture(result) })); });
      expect.soft(screen.queryByText("Same-scope regeneration completed.")).not.toBeNull();
      expect(document.getElementById("gmi-steam-page-handoff-marker")).toBeNull();
      expect(fetcher).toHaveBeenCalledTimes(4);
    }
  );
  it.each(["continuous", "expired", "changed scope"] as const)(
    "keeps the initial pairing single-use across checking: %s", async (outcome) => {
      Object.defineProperty(HTMLElement.prototype, "scrollIntoView", { configurable: true, value: vi.fn() });
      const fresh = deferred<Response>();
      const expires = new Date(Date.now() + 600_000).toISOString();
      const paired = {
        operation: "research_report_igdb_steam_store_player_feedback_browser_page_pairing",
        pairing_id: pairing.pairingId, pairing_token: pairing.pairingToken, bridge_nonce: pairing.bridgeNonce,
        expires_at: expires, capture_protocol: "steam_store_browser_parser_capsule_v1",
        research_object: { igdb_id: selectedIgdbSteamResearchObject.igdbId,
          selected_title: selectedIgdbSteamResearchObject.selectedTitle,
          steam_app_id: selectedIgdbSteamResearchObject.steamAppId,
          steam_expected_title: selectedIgdbSteamResearchObject.steamExpectedTitle,
          research_object_revision: selectedIgdbSteamResearchObject.researchObjectRevision }
      };
      const { history_capture: omitted, ...result } = createSelectedIgdbSteamPlayerFeedbackBrowserResearchReportRunData();
      expect(omitted).toBe("not_configured");
      const fetcher = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
        if (String(input) === "/api/v1/session") return Promise.resolve(json(active));
        const body = JSON.parse(String(init?.body));
        if (body.handoff_stage === "begin") return Promise.resolve(json(paired));
        if (body.handoff_stage === "submit") return Promise.resolve(json({ result, history_capture: capture(result) }));
        return Promise.resolve(json(null, [{ code: "source_age_gate_required",
          message: "Steam requires an age-gate action. Explicitly begin browser continuation in this application session." }], 409));
      });
      vi.stubGlobal("fetch", withEmptyCapacity(fetcher)); const account = createAccount();
      const content = (revision = selectedIgdbSteamResearchObject.researchObjectRevision) => <AccountSessionBoundary account={account}>
        <AutomaticResearchReportWorkspace active surface="selected" selectedResearchObject={selectedIgdbResearchObject}
          selectedIgdbSteamResearchObject={{ ...selectedIgdbSteamResearchObject, researchObjectRevision: revision }} />
      </AccountSessionBoundary>;
      const view = render(content());
      fireEvent.click(await screen.findByRole("button", { name: "Generate report" }));
      fireEvent.click(await screen.findByRole("button", { name: "Prepare browser handoff" }));
      await screen.findByText(/Extension not yet confirmed/);
      const original = document.getElementById("gmi-steam-page-handoff-marker")!;
      expect(original).toHaveAttribute("data-pairing-id", pairing.pairingId);
      expect(original).toHaveAttribute("data-expires-at", expires);
      const message = { type: "gmi.steam-page-handoff.capture.v1", handoff_protocol: "gmi_steam_page_handoff_v1",
        capture_protocol: paired.capture_protocol, pairing_id: paired.pairing_id, bridge_nonce: paired.bridge_nonce,
        steam_app_id: paired.research_object.steam_app_id, research_object_revision: paired.research_object.research_object_revision,
        page_url: "https://store.steampowered.com/app/" + paired.research_object.steam_app_id + "/",
        page_html: "<html>Synthetic initial capture</html>" };
      const send = () => window.dispatchEvent(new MessageEvent("message", { data: message, origin: window.location.origin, source: window }));
      fetcher.mockReturnValueOnce(fresh.promise);
      let checking!: Promise<void>;
      act(() => { checking = account.check(); });
      expect(document.getElementById("gmi-steam-page-handoff-marker")).toBeNull();
      act(send); expect(fetcher).toHaveBeenCalledTimes(4);
      if (outcome === "expired") vi.spyOn(Date, "now").mockReturnValue(Date.parse(expires) + 1);
      if (outcome === "changed scope") view.rerender(content(paired.research_object.research_object_revision + 1));
      await act(async () => { fresh.resolve(json(active)); await checking; });
      if (outcome === "continuous") {
        expect(document.getElementById("gmi-steam-page-handoff-marker")).toHaveAttribute("data-expires-at", expires);
        act(() => { send(); send(); });
        await screen.findByText("Report generated and saved to your history");
        await act(async () => { await account.check(); });
        expect(document.getElementById("gmi-steam-page-handoff-marker")).toBeNull();
        act(send);
      } else {
        expect(document.getElementById("gmi-steam-page-handoff-marker")).toBeNull();
        act(send);
      }
      const bodies = fetcher.mock.calls.filter(([url]) => String(url) !== "/api/v1/session").map(([, init]) => JSON.parse(String(init?.body)));
      expect(bodies.filter((body) => body.handoff_stage === "begin")).toHaveLength(1);
      expect(bodies.filter((body) => body.handoff_stage === "submit")).toHaveLength(outcome === "continuous" ? 1 : 0);
    }
  );
  it("preserves the selected saved report but expires its delete confirmation through a fresh check", async () => {
    const detail = publicDetail(createSelectedIgdbResearchReportRunData()), fresh = deferred<Response>();
    const fetcher = vi.fn((input: RequestInfo | URL) => Promise.resolve(json(String(input) === "/api/v1/session" ? active :
      String(input) === "/api/v1/reports" ? { reports: [detail.summary], active_count: 1, next_cursor: null,
        retention: { policy: "per_user_five_explicit_delete", retention_limit: 5, secure_erase_guaranteed: false } } : detail)));
    vi.stubGlobal("fetch", fetcher); const account = createAccount();
    render(<AccountSessionBoundary account={account}><RecentReportsWorkspace /></AccountSessionBoundary>);
    const openerName = "Open saved report: " + detail.summary.research_object_title;
    const open = await screen.findByLabelText(openerName);
    expect(open).toHaveRole("button"); expect(open).toHaveAccessibleName(openerName); expect(open).toBeVisible();
    await act(async () => { fireEvent.click(open); });
    const remove = screen.getByText("Delete saved report", { selector: "button" });
    expect(remove).toHaveRole("button"); expect(remove).toHaveAccessibleName("Delete saved report"); expect(remove).toBeVisible();
    fireEvent.click(remove);
    const confirm = within(screen.getByRole("dialog")).getByRole("button", { name: "Confirm delete" });
    fetcher.mockReturnValueOnce(fresh.promise); let checking!: Promise<void>;
    act(() => { checking = account.check(); });
    expect(remove).not.toBeVisible(); expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    fireEvent.click(confirm); expect(fetcher).toHaveBeenCalledTimes(4);
    await act(async () => { fresh.resolve(json(active)); await checking; });
    expect(remove).toBeInTheDocument();
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    fireEvent.click(confirm);
    expect(fetcher).toHaveBeenCalledTimes(4);
    fireEvent.click(remove);
    const dialog = screen.getByRole("dialog");
    expect(within(dialog).getByRole("button", { name: "Confirm delete" })).toBeVisible();
    fireEvent.click(within(dialog).getByRole("button", { name: "Cancel" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    expect(screen.getByText("Delete saved report", { selector: "button" })).toBe(remove);
    expect(remove).toBeVisible();
    expect(fetcher).toHaveBeenCalledTimes(4);
  });
  it.each(cases)("regenerates $path through one fresh intent and the original workflow", async ({ create, path }) => {
    Object.defineProperty(HTMLElement.prototype, "scrollIntoView", { configurable: true, value: vi.fn() });
    const { history_capture: omitted, ...result } = create();
    expect(omitted).toBe("not_configured");
    const detail = parentDetail(result), parent = tag(detail);
    const browser = path.endsWith("/user-page"), feedback = path.includes("player-feedback");
    const freshPairing = {
      operation: feedback ? "research_report_regeneration_igdb_steam_store_player_feedback_browser_page_pairing"
        : "research_report_regeneration_igdb_steam_store_browser_page_pairing",
      pairing_id: pairing.pairingId, pairing_token: pairing.pairingToken, bridge_nonce: pairing.bridgeNonce,
      expires_at: new Date(Date.now() + 600_000).toISOString(), capture_protocol: "steam_store_browser_parser_capsule_v1",
      research_object: { igdb_id: selectedIgdbSteamResearchObject.igdbId,
        selected_title: selectedIgdbSteamResearchObject.selectedTitle, steam_app_id: selectedIgdbSteamResearchObject.steamAppId,
        steam_expected_title: selectedIgdbSteamResearchObject.steamExpectedTitle,
        research_object_revision: selectedIgdbSteamResearchObject.researchObjectRevision }
    };
    const fetcher = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input), body = typeof init?.body === "string" ? JSON.parse(init.body) : {};
      if (url === "/api/v1/session") return Promise.resolve(json(active));
      if (url.endsWith("/regeneration-intents")) return Promise.resolve(json(regenerationIntent(detail, browser)));
      if (body.handoff_stage === "begin") return Promise.resolve(json(freshPairing));
      return Promise.resolve(json({ result, history_capture: capture(result) }));
    });
    vi.stubGlobal("fetch", withEmptyCapacity(fetcher));
    const account = createAccount();
    render(<AccountSessionBoundary account={account}><AutomaticReportRegenerationWorkspace
      parent={parent} selectedParentId={parent.summary.id} /></AccountSessionBoundary>);
    fireEvent.click(await screen.findByRole("button", { name: "Regenerate same scope" }));
    const confirm = screen.getByRole("button", { name: "Confirm regeneration" });
    act(() => { fireEvent.click(confirm); fireEvent.click(confirm); });
    if (browser) {
      await screen.findByText(/Waiting for the WebExtension/);
      const marker = document.getElementById("gmi-steam-page-handoff-marker");
      expect(marker).toHaveAttribute("data-pairing-id", pairing.pairingId);
      expect(marker).not.toHaveAttribute("data-pairing-token");
      const message = { type: "gmi.steam-page-handoff.capture.v1", handoff_protocol: "gmi_steam_page_handoff_v1",
        capture_protocol: "steam_store_browser_parser_capsule_v1", pairing_id: pairing.pairingId,
        bridge_nonce: pairing.bridgeNonce, steam_app_id: freshPairing.research_object.steam_app_id,
        research_object_revision: freshPairing.research_object.research_object_revision,
        page_url: `https://store.steampowered.com/app/${freshPairing.research_object.steam_app_id}/`,
        page_html: "<html><title>Checked-in synthetic page</title></html>" };
      const expiry = marker!.getAttribute("data-expires-at");
      const fresh = deferred<Response>();
      fetcher.mockReturnValueOnce(fresh.promise);
      let checking!: Promise<void>;
      act(() => {
        vi.spyOn(document, "visibilityState", "get").mockReturnValue("hidden");
        document.dispatchEvent(new Event("visibilitychange"));
        vi.spyOn(document, "visibilityState", "get").mockReturnValue("visible");
        document.dispatchEvent(new Event("visibilitychange"));
        checking = account.check();
      });
      expect(document.getElementById("gmi-steam-page-handoff-marker")).toBeNull();
      expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
      act(() => {
        window.dispatchEvent(new MessageEvent("message", { data: message, origin: window.location.origin, source: window }));
      });
      expect(fetcher).toHaveBeenCalledTimes(4);
      await act(async () => { fresh.resolve(json(active)); await checking; });
      const restored = document.getElementById("gmi-steam-page-handoff-marker");
      expect(restored).toHaveAttribute("data-pairing-id", pairing.pairingId);
      expect(restored!.getAttribute("data-expires-at")).toBe(expiry);
      act(() => {
        window.dispatchEvent(new MessageEvent("message", { data: message, origin: "https://wrong.invalid", source: window }));
      });
      expect(fetcher).toHaveBeenCalledTimes(4);
      act(() => {
        window.dispatchEvent(new MessageEvent("message", { data: message, origin: window.location.origin, source: window }));
        window.dispatchEvent(new MessageEvent("message", { data: message, origin: window.location.origin, source: window }));
      });
    }
    await screen.findByText("Same-scope regeneration completed.");
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    if (browser) {
      await act(async () => { await account.check(); });
      expect(document.getElementById("gmi-steam-page-handoff-marker")).toBeNull();
    }
    expect(fetcher).toHaveBeenCalledTimes(browser ? 6 : 3);
    const calls = fetcher.mock.calls.filter(([url]) => String(url) !== "/api/v1/session");
    expect(calls[0][0]).toBe("/api/v1/reports/" + detail.summary.report_id + "/regeneration-intents");
    expect(calls[0][1]?.body).toBe("{}");
    expect(calls.every(([, init]) => (init?.headers as Record<string, string>)["X-GMI-CSRF"] === active.csrf_token)).toBe(true);
    const expectedRun = browser ? "/api/v1/research-reports/regeneration-intents/" +
      (feedback ? "igdb-steam-store-player-feedback/user-page" : "igdb-steam-store-profile/user-page")
      : "/api/v1/research-reports/regeneration-intents/run";
    expect(calls.at(-1)?.[0]).toBe(expectedRun);
    const finalBody = JSON.parse(String(calls.at(-1)?.[1]?.body));
    if (browser) {
      expect(finalBody).toMatchObject({ handoff_stage: "submit", pairing_token: pairing.pairingToken });
      expect(finalBody).not.toHaveProperty("regeneration_intent_id");
    } else expect(finalBody).toEqual({ regeneration_intent_id: "A".repeat(43) });
    expect(document.getElementById("gmi-steam-page-handoff-marker")).toBeNull();
    expect(document.body).not.toHaveTextContent(active.csrf_token);
    expect(document.body).not.toHaveTextContent(pairing.pairingToken);
    expect(document.body).not.toHaveTextContent("A".repeat(43));
    expect(localStorage.length).toBe(0); expect(sessionStorage.length).toBe(0);
    expect(detail.summary.report_id).toBe("report-222222222222");
  });

  it.each(["epoch", "parent", "hidden"])("discards an old regeneration intent after %s changes", async (change) => {
    const detail = parentDetail(createSelectedIgdbResearchReportRunData()), parent = tag(detail);
    const pending = deferred<Response>();
    const fetcher = vi.fn((input: RequestInfo | URL) => String(input) === "/api/v1/session"
      ? Promise.resolve(json(active)) : pending.promise);
    vi.stubGlobal("fetch", withEmptyCapacity(fetcher)); const account = createAccount();
    const content = (next: ReportHistoryDetail, activeWorkspace = true) => <AccountSessionBoundary account={account}>
      <AutomaticReportRegenerationWorkspace parent={next} selectedParentId={next.summary.id} active={activeWorkspace} />
    </AccountSessionBoundary>;
    const view = render(content(parent));
    fireEvent.click(await screen.findByRole("button", { name: "Regenerate same scope" }));
    fireEvent.click(screen.getByRole("button", { name: "Confirm regeneration" }));
    if (change === "epoch") await act(async () => { await account.revalidate(); });
    else view.rerender(content(change === "parent" ? tag(parentDetail(createSelectedIgdbResearchReportRunData(), "report-333333333333")) : parent, change !== "hidden"));
    await act(async () => { pending.resolve(json(regenerationIntent(detail))); });
    expect(fetcher.mock.calls.filter(([input]) => String(input).endsWith("/regeneration-intents"))).toHaveLength(1);
    expect(fetcher.mock.calls.some(([input]) => String(input).endsWith("/run"))).toBe(false);
    expect(screen.queryByText("Same-scope regeneration completed.")).not.toBeInTheDocument();
    expect(document.getElementById("gmi-steam-page-handoff-marker")).toBeNull();
  });

  it("serializes history deletion and discards its old response after account revalidation", { timeout: 15_000 }, async () => {
    const detail = publicDetail(createSelectedIgdbResearchReportRunData());
    const pending = deferred<Response>();
    const fetcher = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const path = String(input);
      if (path === "/api/v1/session") return Promise.resolve(json(active));
      if (init?.method === "DELETE") return pending.promise;
      if (path === "/api/v1/reports") return Promise.resolve(json({ reports: [detail.summary], active_count: 1, next_cursor: null,
        retention: { policy: "per_user_five_explicit_delete", retention_limit: 5, secure_erase_guaranteed: false } }));
      return Promise.resolve(json(detail));
    });
    vi.stubGlobal("fetch", fetcher); const account = createAccount();
    render(<AccountSessionBoundary account={account}><RecentReportsWorkspace /></AccountSessionBoundary>);
    fireEvent.click(await screen.findByRole("button", { name: "Open saved report: " + detail.summary.research_object_title }));
    fireEvent.click(await screen.findByRole("button", { name: "Delete saved report" }));
    const confirm = screen.getByRole("button", { name: "Confirm delete" });
    act(() => { fireEvent.click(confirm); fireEvent.click(confirm); });
    expect(fetcher.mock.calls.filter(([, init]) => init?.method === "DELETE")).toHaveLength(1);
    await act(async () => { await account.revalidate(); });
    await screen.findByRole("button", { name: "Open saved report: " + detail.summary.research_object_title });
    await act(async () => { pending.resolve(json({ outcome: "completed", operation: "delete", report_id: detail.summary.report_id })); });
    expect(screen.getByText("1 of 5 active reports")).toBeInTheDocument();
    expect(screen.queryByText(/was deleted from active automatic-report history/)).not.toBeInTheDocument();
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(fetcher.mock.calls.filter(([input, init]) => String(input) === "/api/v1/reports" && init?.method !== "DELETE")).toHaveLength(2);
  });
});
