/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AccountSession } from "./accountSession";
import { AccountSessionBoundary } from "./AccountSessionBoundary";
import { BffTransport } from "./bffTransport";
import { createReportWorkflow } from "./reportWorkflow";
import { CAPTURE_STATUSES, bffReportDetailGuard, type BffReportDetail } from "./bffWire";
import { RecentReportsWorkspace } from "./RecentReportsWorkspace";
import { isItadPriceSnapshotRunData, type ItadPriceSnapshotRunData } from "./itadPriceSnapshot";
import fixture from "./test/itadPriceSnapshotFixture.json";
import childFixture from "./test/itadPriceSnapshotChildFixture.json";

function verified(value: unknown): ItadPriceSnapshotRunData {
  if (!isItadPriceSnapshotRunData(value)) throw new Error("Invalid synthetic fixture");
  return value;
}
const root = verified(fixture), child = verified(childFixture);
const selected = { provider: "igdb" as const, sourceGameId: 1942, title: "Synthetic Quest", selectionRevision: 1 };
const active = { authenticated: true, csrf_token: "c1.test." + "a".repeat(43), session: {
  session_id: "00000000-0000-0000-0000-000000000001", created_at: "2026-09-19T00:00:00Z",
  last_seen_at: "2026-09-19T01:00:00Z", idle_expires_at: "2026-09-19T02:00:00Z", absolute_expires_at: "2026-09-20T00:00:00Z" } };
const json = (data: unknown) => new Response(JSON.stringify({ data, errors: [], warnings: [] }),
  { status: 200, headers: { "Content-Type": "application/json" } });
const listing = { reports: [], active_count: 0, next_cursor: null, retention: { policy: "per_user_five_explicit_delete", retention_limit: 5, secure_erase_guaranteed: false } };
const capture = (data: ItadPriceSnapshotRunData, status: typeof CAPTURE_STATUSES[number]) => ({
  result: data, history_capture: { status, report_id: data.run_metadata.report_id,
    detail_path: status === "saved" ? "/api/v1/reports/" + data.run_metadata.report_id : null }
});
function deferred<T>() { let resolve!: (value: T) => void; const promise = new Promise<T>((yes) => { resolve = yes; }); return { promise, resolve }; }
const accounts: AccountSession[] = [];
afterEach(() => { act(() => accounts.forEach((a) => a.dispose())); accounts.length = 0; vi.restoreAllMocks(); });
function account(fetcher: typeof fetch) {
  vi.stubGlobal("fetch", fetcher);
  Object.defineProperty(HTMLElement.prototype, "scrollIntoView", { configurable: true, value: vi.fn() });
  const a = new AccountSession(new BffTransport({ kind: "protected", origin: window.location.origin }));
  accounts.push(a); return a;
}
function detail(): BffReportDetail {
  const report = root.json_export.report, id = report.report_id;
  return { summary: { report_id: id, operation: root.operation, report_family: "igdb_itad_price_snapshot",
    saved_at: report.generated_at, generated_at: report.generated_at, root_report_id: id, parent_report_id: null,
    generation_number: 0, research_object_id: report.research_object.research_object_id, research_object_title: report.research_object.title },
    metadata_version: 2, lineage_version: 2, refinement_kind: "initial", refinement_note: null, parent_snapshot: null,
    markdown: root.rendered_markdown, json_export: root.json_export, artifacts: {
      markdown: { byte_count: new TextEncoder().encode(root.rendered_markdown).length, sha256: "a".repeat(64), download_path: "/api/v1/reports/" + id + "/artifacts/markdown" },
      json: { byte_count: new TextEncoder().encode(JSON.stringify(root.json_export)).length, sha256: "b".repeat(64), download_path: "/api/v1/reports/" + id + "/artifacts/json" }
    } };
}
describe("ITAD protected lifecycle through existing workflow", () => {
  it.each(CAPTURE_STATUSES)("preserves the full outer current result with %s capture", async (status) => {
    const a = account(vi.fn((input: RequestInfo | URL) => Promise.resolve(json(
      String(input) === "/api/v1/session" ? active : String(input) === "/api/v1/reports" ? listing : capture(root, status)))));
    await a.check(); const workflow = createReportWorkflow(a); await workflow.listReports();
    const reply = await workflow.runItadPriceSnapshot(selected);
    expect(reply.data?.json_export).toEqual(root.json_export);
    expect(reply.capture).toEqual({ kind: "protected", value: capture(root, status).history_capture });
  });
  it.each([false, true])("settles a submitted result after soft checking; hard invalidation=%s", async (hard) => {
    const pending = deferred<Response>(); let checks = 0;
    const a = account(vi.fn((input: RequestInfo | URL) => {
      const path = String(input);
      if (path === "/api/v1/session") return Promise.resolve(json(++checks === 1 || !hard ? active :
        { ...active, session: { ...active.session, session_id: "00000000-0000-0000-0000-000000000002" } }));
      if (path === "/api/v1/reports") return Promise.resolve(json(listing));
      return pending.promise;
    }));
    await a.check(); const workflow = createReportWorkflow(a); await workflow.listReports();
    const running = workflow.runItadPriceSnapshot(selected);
    await a.check();
    if (hard) {
      const assertion = expect(running).rejects.toThrow();
      pending.resolve(json(capture(root, "saved"))); await assertion;
      expect(workflow.capacityStore.snapshot().count).toBeNull();
    } else {
      pending.resolve(json(capture(root, "saved")));
      expect((await running).data?.json_export.price_evidence).toEqual(root.json_export.price_evidence);
    }
  });
  it("reopens the immutable annex and creates a same-scope child through real history components", async () => {
    const saved = detail(), paths: string[] = [];
    expect(bffReportDetailGuard(saved.summary.report_id)(saved)).toBe(true);
    const original = JSON.stringify(saved), id = saved.summary.report_id;
    const fetcher = vi.fn((input: RequestInfo | URL) => {
      const path = String(input); paths.push(path);
      if (path === "/api/v1/session") return Promise.resolve(json(active));
      if (path === "/api/v1/reports") return Promise.resolve(json({ ...listing, reports: [saved.summary], active_count: 1 }));
      if (path === "/api/v1/reports/" + id) return Promise.resolve(json(saved));
      if (path === "/api/v1/reports/" + id + "/regeneration-intents") return Promise.resolve(json({
        operation: "research_report_regeneration_intent_create", regeneration_intent_id: "A".repeat(43),
        parent_report_id: id, generation_operation: root.operation, report_family: "igdb_itad_price_snapshot",
        execution_kind: "direct", expires_at: new Date(Date.now() + 60000).toISOString(),
        research_object: { research_object_id: saved.summary.research_object_id, title: saved.summary.research_object_title }
      }));
      expect(path).toBe("/api/v1/research-reports/regeneration-intents/run");
      return Promise.resolve(json(capture(child, "saved")));
    });
    render(<AccountSessionBoundary account={account(fetcher)}><RecentReportsWorkspace /></AccountSessionBoundary>);
    const openSaved = await screen.findByRole("button", { name: "Open saved report: Synthetic Quest" });
    await act(async () => { fireEvent.click(openSaved); });
    const savedPane = within(screen.getByLabelText("Saved report detail", { selector: "section" }));
    expect(await savedPane.findByRole("heading", { name: /ITAD price snapshot — complete coverage/ })).toBeVisible();
    expect(paths.some((p) => p.includes("research-reports"))).toBe(false);
    const regenerate = screen.getByRole("button", { name: "Regenerate same scope" });
    expect(regenerate).toBeEnabled();
    fireEvent.click(regenerate);
    const dialog = await screen.findByRole("dialog", { name: "Regenerate this exact scope?" });
    fireEvent.click(within(dialog).getByRole("button", { name: "Confirm regeneration" }));
    expect(await screen.findByText("Same-scope regeneration completed.")).toBeVisible();
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    const annexes = screen.getAllByRole("region", { name: "ITAD price evidence" });
    expect(annexes).toHaveLength(2);
    for (const annex of annexes) expect(within(annex).getByRole("heading", { name: /complete coverage/ })).toBeVisible();
    expect(JSON.stringify(saved)).toBe(original);
    expect(child.run_metadata.report_id).not.toBe(root.run_metadata.report_id);
    expect(paths.filter((p) => p.endsWith("/regeneration-intents/run"))).toHaveLength(1);
    expect(paths.every((p) => p.startsWith("/api/v1/"))).toBe(true);
  }, 10_000);
});
