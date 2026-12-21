/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { StrictMode } from "react";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "./App";
import { syntheticJob } from "./test/researchProductJobFixture";
import { AccountSession } from "./accountSession";
import { AccountSessionBoundary } from "./AccountSessionBoundary";
import { AutomaticResearchReportWorkspace } from "./AutomaticResearchReportWorkspace";
import { AutomaticReportRegenerationWorkspace } from "./AutomaticReportRegenerationWorkspace";
import { RecentReportsWorkspace } from "./RecentReportsWorkspace";
import { SavedReportCapacity } from "./SavedReportCapacity";
import { BffTransport } from "./bffTransport";
import { type BffReportDetail } from "./bffWire";
import { createReportWorkflow, protectedReportSummary } from "./reportWorkflow";
import { AUTOMATIC_REPORT_OPERATION_FAMILY, publishedAutomaticReportInner } from "./automaticReportHistory";
import { createGameIdentityMatchResolveData } from "./test/gameIdentityMatchFixture";
import {
  createSelectedIgdbResearchReportRunData, createSelectedIgdbSteamResearchReportRunData, selectedIgdbResearchObject,
  selectedWikidataResearchObject, selectedIgdbWikidataResearchObject, selectedIgdbSteamResearchObject
} from "./test/automaticResearchReportFixture";

const active = { authenticated: true, csrf_token: "c1.test." + "a".repeat(43), session: {
  session_id: "00000000-0000-0000-0000-000000000001", created_at: "2026-09-11T00:00:00Z",
  last_seen_at: "2026-09-11T01:00:00Z", idle_expires_at: "2026-09-11T02:00:00Z", absolute_expires_at: "2026-09-12T00:00:00Z" } };
const fullMessage = "Saved reports: 5/5. Delete a saved report before creating a new one.";
const lateMessage = "The report was generated, but was not saved because saved report capacity is full. Completed research usage still applies. Delete a saved report before creating another report.";
const json = (data: unknown, errors: unknown[] = [], status = 200, warnings: unknown[] = []) =>
  new Response(JSON.stringify({ data, errors, warnings }), { status, headers: { "Content-Type": "application/json" } });
function deferred<T>() { let resolve!: (value: T) => void; const promise = new Promise<T>((yes) => { resolve = yes; }); return { promise, resolve }; }
function detailFor(index: number): BffReportDetail {
  const result = createSelectedIgdbResearchReportRunData(), inner = publishedAutomaticReportInner(result.json_export);
  const id = "report-" + index.toString(16).padStart(12, "0");
  result.run_metadata.report_id = id; inner.report_id = id;
  return { summary: { report_id: id, operation: result.operation, report_family: AUTOMATIC_REPORT_OPERATION_FAMILY[result.operation],
    saved_at: "2026-09-11T00:00:00Z", generated_at: inner.generated_at, root_report_id: id, parent_report_id: null,
    generation_number: 0, research_object_id: inner.research_object.research_object_id, research_object_title: inner.research_object.title },
    metadata_version: 2, lineage_version: 2, refinement_kind: "initial", refinement_note: null, parent_snapshot: null,
    markdown: result.rendered_markdown, json_export: result.json_export, artifacts: {
      markdown: { byte_count: new TextEncoder().encode(result.rendered_markdown).length, sha256: "a".repeat(64), download_path: "/api/v1/reports/" + id + "/artifacts/markdown" },
      json: { byte_count: 123, sha256: "b".repeat(64), download_path: "/api/v1/reports/" + id + "/artifacts/json" }
    } };
}
const details = [1, 2, 3, 4, 5].map(detailFor);
const listing = (count: number) => ({ reports: details.slice(0, count).map((item) => item.summary),
  active_count: count, next_cursor: null, retention: { policy: "per_user_five_explicit_delete", retention_limit: 5, secure_erase_guaranteed: false } });
const parent = { kind: "protected" as const, value: details[0], summary: protectedReportSummary(details[0].summary) };
const accounts: AccountSession[] = [];
afterEach(() => { act(() => accounts.forEach((account) => account.dispose())); accounts.length = 0; vi.restoreAllMocks(); });
function setup(fetcher: typeof fetch) {
  vi.stubGlobal("fetch", fetcher);
  Object.defineProperty(HTMLElement.prototype, "scrollIntoView", { configurable: true, value: vi.fn() });
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: window.location.origin }));
  accounts.push(account); return account;
}
function workspace(account: AccountSession, history = false) {
  return <StrictMode><AccountSessionBoundary account={account}>
    <SavedReportCapacity onManage={() => undefined} />
    {history ? <RecentReportsWorkspace /> : <>
      <AutomaticResearchReportWorkspace active surface="selected" selectedResearchObject={selectedIgdbResearchObject}
        selectedIgdbSteamResearchObject={selectedIgdbSteamResearchObject} />
      <AutomaticReportRegenerationWorkspace parent={parent} selectedParentId={parent.summary.id} />
    </>}
  </AccountSessionBoundary></StrictMode>;
}

describe("R4 actual protected capacity UI and transport", () => {
  it.each([0, 3, 4, 5])("shares one confirmed %s/5 count across generation and regeneration", async (count) => {
    const fetcher = vi.fn((input: RequestInfo | URL) => Promise.resolve(json(
      String(input) === "/api/v1/session" ? active : listing(count))));
    render(workspace(setup(fetcher)));
    await screen.findByText(count === 5 ? fullMessage : count === 4
      ? "Saved reports: 4/5. You have space for one more report." : "Saved reports: " + count + "/5.");
    const controls = screen.getAllByRole("button").filter((button) => /^(Generate|Regenerate)/.test(button.textContent ?? ""));
    expect(controls.length).toBeGreaterThanOrEqual(3);
    for (const button of controls) {
      if (count === 5) { expect(button).toBeDisabled(); fireEvent.click(button); }
      else expect(button).toBeEnabled();
    }
    expect(fetcher.mock.calls.filter(([input]) => String(input) === "/api/v1/reports")).toHaveLength(1);
    expect(fetcher.mock.calls.some(([input]) => String(input).includes("/research-reports/"))).toBe(false);
    expect(screen.getByRole("button", { name: "Manage saved reports" })).toBeEnabled();
  });

  it("fails closed while unknown and permits only an explicit capacity refresh", async () => {
    const pending = deferred<Response>();
    let reads = 0;
    const fetcher = vi.fn((input: RequestInfo | URL) => String(input) === "/api/v1/session"
      ? Promise.resolve(json(active)) : ++reads === 1 ? pending.promise : Promise.resolve(json(listing(4))));
    render(workspace(setup(fetcher)));
    await screen.findByText("Checking saved report capacity…");
    expect(screen.queryByText("Saved reports: 0/5.")).not.toBeInTheDocument();
    for (const button of screen.getAllByRole("button").filter((item) => /^(Generate|Regenerate)/.test(item.textContent ?? "")))
      expect(button).toBeDisabled();
    await act(async () => { pending.resolve(new Response("unavailable", { status: 503 })); });
    await screen.findByText("Saved report capacity could not be confirmed. Refresh before creating a report.");
    expect(reads).toBe(1);
    fireEvent.click(screen.getByRole("button", { name: "Refresh saved reports" }));
    await screen.findByText("Saved reports: 4/5. You have space for one more report.");
    expect(reads).toBe(2);
  });

  it("guards every protected family, intent and browser begin even when a caller ignores disabled UI", async () => {
    const fetcher = vi.fn((input: RequestInfo | URL) => Promise.resolve(json(
      String(input) === "/api/v1/session" ? active : listing(5))));
    const account = setup(fetcher); await account.check();
    const workflow = createReportWorkflow(account); await workflow.listReports();
    const pairing = { pairingId: "B".repeat(22), pairingToken: "C".repeat(43), bridgeNonce: "D".repeat(22) };
    const page = { pageUrl: "https://store.steampowered.com/app/10/", pageHtml: "<html>synthetic</html>" };
    const replies = await Promise.all([
      workflow.runIgdbGameProfileResearchReport(selectedIgdbResearchObject),
      workflow.runItadPriceSnapshot(selectedIgdbResearchObject),
      workflow.runWikidataGameProfileResearchReport(selectedWikidataResearchObject),
      workflow.runIgdbWikidataGameProfileResearchReport(selectedIgdbWikidataResearchObject),
      workflow.runIgdbSteamStoreResearchReport(selectedIgdbSteamResearchObject),
      workflow.runIgdbSteamPlayerFeedbackResearchReport(selectedIgdbSteamResearchObject),
      workflow.beginSteamBrowserPageHandoff(selectedIgdbSteamResearchObject),
      workflow.beginSteamPlayerFeedbackBrowserPageHandoff(selectedIgdbSteamResearchObject),
      workflow.submitSteamBrowserPageHandoff(selectedIgdbSteamResearchObject, pairing, page),
      workflow.submitSteamPlayerFeedbackBrowserPageHandoff(selectedIgdbSteamResearchObject, pairing, page),
      workflow.createReportRegenerationIntent(parent),
      workflow.runReportRegenerationIntent(parent, "A".repeat(43)),
      workflow.beginReportRegenerationBrowserHandoff("A".repeat(43), "steam_store_profile"),
      workflow.beginReportRegenerationBrowserHandoff("A".repeat(43), "player_feedback")
    ]);
    expect(replies.every((reply) => reply.data === null && reply.errors[0].category === "report_capacity_full")).toBe(true);
    expect(fetcher).toHaveBeenCalledTimes(2);
    expect(localStorage.length).toBe(0); expect(sessionStorage.length).toBe(0);
  });

  it.each(["confirmed", "unknown"])("delete cancellation is inert and %s deletion uses authoritative readback", async (outcome) => {
    let count = 5;
    const pending = deferred<Response>();
    const fetcher = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const path = String(input);
      if (path === "/api/v1/session") return Promise.resolve(json(active));
      if (init?.method === "DELETE") return pending.promise;
      if (path === "/api/v1/reports") return Promise.resolve(json(listing(count)));
      return Promise.resolve(json(details[0]));
    });
    render(workspace(setup(fetcher), true));
    await screen.findByText(fullMessage);
    const openers = await screen.findAllByRole("button", { name: "Open saved report: " + parent.summary.title });
    fireEvent.click(openers[0]);
    const remove = await screen.findByRole("button", { name: "Delete saved report" });
    fireEvent.click(remove);
    let dialog = screen.getByRole("dialog");
    expect(dialog).toHaveTextContent(parent.summary.title);
    expect(dialog).toHaveTextContent("Family"); expect(dialog).toHaveTextContent("Saved");
    expect(dialog).toHaveTextContent("server originals releases one space");
    expect(dialog).toHaveTextContent("Cost, audit and tombstone");
    fireEvent.click(within(dialog).getByRole("button", { name: "Cancel" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    expect(fetcher.mock.calls.filter(([, init]) => init?.method === "DELETE")).toHaveLength(0);
    fireEvent.click(remove); dialog = screen.getByRole("dialog");
    fireEvent.click(within(dialog).getByRole("button", { name: "Confirm delete" }));
    expect(screen.queryByText("Saved reports: 4/5. You have space for one more report.")).not.toBeInTheDocument();
    if (outcome === "confirmed") {
      count = 4;
      await act(async () => { pending.resolve(json({ operation: "delete", outcome: "completed", report_id: parent.summary.id })); });
      await screen.findByText("Saved reports: 4/5. You have space for one more report.");
    } else {
      await act(async () => { pending.resolve(new Response("lost response", { status: 503 })); });
      await screen.findByText("Saved report capacity could not be confirmed. Refresh before creating a report.");
      expect(screen.getByText("5 of 5 active reports")).toBeInTheDocument();
    }
    expect(fetcher.mock.calls.filter(([, init]) => init?.method === "DELETE")).toHaveLength(1);
    expect(fetcher.mock.calls.some(([input]) => String(input).includes("/regeneration-intents"))).toBe(false);
  }, 10_000);

  it.each(["early", "late"])("refreshes stale four after %s full without retry and preserves a completed result", async (phase) => {
    let count = 4;
    const source = createSelectedIgdbSteamResearchReportRunData();
    const { history_capture: omitted, ...result } = source;
    expect(omitted).toBe("not_configured");
    const fetcher = vi.fn((input: RequestInfo | URL) => {
      if (String(input) === "/api/v1/session") return Promise.resolve(json(active));
      if (String(input) === "/api/v1/reports") return Promise.resolve(json(listing(count)));
      count = 5;
      return Promise.resolve(phase === "early"
        ? json(null, [{ code: "report_capacity_full", message: fullMessage }], 409)
        : json({ result, history_capture: { status: "conflict", report_id: result.run_metadata.report_id, detail_path: null } },
          [], 200, [{ code: "report_capacity_full", message: lateMessage }]));
    });
    render(workspace(setup(fetcher)));
    await screen.findByText("Saved reports: 4/5. You have space for one more report.");
    fireEvent.click(screen.getByRole("button", { name: "Generate Steam Store report" }));
    await waitFor(() => expect(screen.getAllByText(fullMessage).length).toBeGreaterThan(0));
    expect(fetcher.mock.calls.filter(([input]) => String(input).includes("/research-reports/"))).toHaveLength(1);
    if (phase === "late") {
      expect(await screen.findByText(lateMessage)).toBeVisible();
      expect(screen.getAllByRole("button").some((button) => /Download/.test(button.textContent ?? "") && !button.hasAttribute("disabled"))).toBe(true);
    }
  });

  it("does not label an accepted profile report as failed in the actual App", async () => {
    const matches = createGameIdentityMatchResolveData(); matches.requested_language = "en";
    const fetcher = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const path = String(input);
      if (path === "/api/v1/session") return json(active);
      if (path === "/api/v1/reports") return json(listing(3));
      if (!path.endsWith("/available-sources")) return json(matches);
      const id = new Headers(init?.headers).get("Idempotency-Key")!;
      return json({ ...syntheticJob(), request_id: id, status_url: "/api/v1/research-products/" + id }, [], 202);
    });
    render(<AccountSessionBoundary account={setup(fetcher)}><App /></AccountSessionBoundary>);
    fireEvent.click(await screen.findByRole("link", { name: "Research" }));
    const input = await screen.findByRole<HTMLInputElement>("textbox", { name: "Game name" });
    fireEvent.change(input, { target: { value: "Synthetic Lantern" } });
    fireEvent.click(within(input.form!).getByRole("button", { name: "Search games" }));
    fireEvent.click(await screen.findByText("Select Synthetic Lantern", { selector: "button" }));
    fireEvent.click(await screen.findByRole("button", { name: "Generate report" }));
    await screen.findAllByText("Request accepted. Waiting for its turn; processing has not started.");
    expect(screen.queryByText(/The report could not be generated/)).toBeNull();
  });

  it("keeps full-history search and Manage navigation working in the actual App", async () => {
    const matches = createGameIdentityMatchResolveData(); matches.requested_language = "en";
    const fetcher = vi.fn((input: RequestInfo | URL) => Promise.resolve(json(
      String(input) === "/api/v1/session" ? active : String(input) === "/api/v1/reports" ? listing(5) : matches)));
    const account = setup(fetcher);
    render(<AccountSessionBoundary account={account}><App /></AccountSessionBoundary>);
    fireEvent.click(await screen.findByRole("link", { name: "Research" }));
    await screen.findByText(fullMessage);
    const input = await screen.findByRole<HTMLInputElement>("textbox", { name: "Game name" });
    fireEvent.change(input, { target: { value: "Synthetic Lantern" } });
    fireEvent.click(within(input.form!).getByRole("button", { name: "Search games" }));
    fireEvent.click(await screen.findByText("Select Synthetic Lantern", { selector: "button" }));
    expect(screen.getByRole("button", { name: "Generate report" })).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "Manage saved reports" }));
    expect(await screen.findByText("5 of 5 active reports")).toBeVisible();
  });

  it("never adopts old capacity after a credential change and leaves local behavior independent", async () => {
    const old = deferred<Response>(); let reads = 0, session = active;
    const fetcher = vi.fn((input: RequestInfo | URL) => String(input) === "/api/v1/session"
      ? Promise.resolve(json(session)) : ++reads === 1 ? old.promise : Promise.resolve(json(listing(4))));
    const account = setup(fetcher);
    render(workspace(account));
    await screen.findByText("Checking saved report capacity…");
    session = { ...active, csrf_token: "c1.other." + "b".repeat(43) };
    await act(async () => { await account.check(); });
    await screen.findByText("Saved reports: 4/5. You have space for one more report.");
    await act(async () => { old.resolve(json(listing(5))); });
    expect(screen.queryByText(fullMessage)).not.toBeInTheDocument();
    expect(createReportWorkflow(null).canGenerate()).toBe(true);
    expect(createReportWorkflow(null).kind).toBe("local");
  });
});
