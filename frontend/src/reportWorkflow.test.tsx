/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { webcrypto } from "node:crypto";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AccountSession } from "./accountSession";
import { AccountSessionBoundary } from "./AccountSessionBoundary";
import { AutomaticReportRegenerationWorkspace } from "./AutomaticReportRegenerationWorkspace";
import { RecentReportsWorkspace } from "./RecentReportsWorkspace";
import { BffTransport } from "./bffTransport";
import { CAPTURE_STATUSES, type BffReportDetail } from "./bffWire";
import { createReportWorkflow, protectedReportSummary, useReportDownload, type ReportHistoryDetail } from "./reportWorkflow";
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
  vi.stubGlobal("fetch", fetcher);
  const account = createAccount(); await account.check();
  return { account, workflow: createReportWorkflow(account), fetcher };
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
afterEach(() => { act(() => { accounts.forEach((account) => account.dispose()); }); accounts.length = 0; vi.useRealTimers(); });

describe("shared report workflow using the actual bounded BFF transport", () => {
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
    expect(account.snapshot().status).toBe("unavailable");
    await expect(workflow.listReports()).rejects.toHaveProperty("name", "AbortError");
  });
});

function DownloadProbe({ detail, enabled = true }: { detail: BffReportDetail; enabled?: boolean }) {
  const download = useReportDownload(detail, enabled);
  return <><button disabled={download.busy} onClick={() => void download.start("json", "safe-report.json", "must not be saved", detail)}>Save exact artifact</button>
    <p role="status">{download.note}</p></>;
}
async function downloadSetup() {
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
  const view = render(<AccountSessionBoundary account={account}><DownloadProbe detail={detail} /></AccountSessionBoundary>);
  await screen.findByRole("button", { name: "Save exact artifact" });
  fireEvent.click(screen.getByRole("button", { name: "Save exact artifact" }));
  return { account, bytes, detail, urls, revoke, click, read, fetcher, view };
}
describe("saved download ownership", () => {
  it("hands the exact verified bytes to Blob and revokes its URL on session invalidation", async () => {
    const task = await downloadSetup();
    await act(async () => { task.read.resolve(new Response(task.bytes, { headers: { "Content-Type": "application/json" } })); });
    await waitFor(() => expect(task.click).toHaveBeenCalledTimes(1));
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
      expect(task.account.snapshot().status).toBe("unavailable");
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

describe("protected shared workspace integration", () => {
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
    vi.stubGlobal("fetch", fetcher);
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
      act(() => {
        window.dispatchEvent(new MessageEvent("message", { data: message, origin: "https://wrong.invalid", source: window }));
      });
      expect(fetcher).toHaveBeenCalledTimes(3);
      act(() => {
        window.dispatchEvent(new MessageEvent("message", { data: message, origin: window.location.origin, source: window }));
        window.dispatchEvent(new MessageEvent("message", { data: message, origin: window.location.origin, source: window }));
      });
    }
    await screen.findByText("Same-scope regeneration completed.");
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    expect(fetcher).toHaveBeenCalledTimes(browser ? 4 : 3);
    const calls = fetcher.mock.calls.slice(1);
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
    vi.stubGlobal("fetch", fetcher); const account = createAccount();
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

  it("serializes history deletion and discards its old response after account revalidation", async () => {
    const detail = publicDetail(createSelectedIgdbResearchReportRunData());
    const pending = deferred<Response>();
    const fetcher = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const path = String(input);
      if (path === "/api/v1/session") return Promise.resolve(json(active));
      if (init?.method === "DELETE") return pending.promise;
      if (path === "/api/v1/reports") return Promise.resolve(json({ reports: [detail.summary],
        retention: { policy: "per_user_latest_five", retention_limit: 5, secure_erase_guaranteed: false } }));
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
