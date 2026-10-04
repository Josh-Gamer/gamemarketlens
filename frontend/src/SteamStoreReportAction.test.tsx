/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AccountSession } from "./accountSession";
import { AccountSessionBoundary } from "./AccountSessionBoundary";
import { AutomaticResearchReportWorkspace } from "./AutomaticResearchReportWorkspace";
import { BffTransport } from "./bffTransport";
import { createSelectedIgdbSteamResearchReportRunData,
  createSelectedIgdbSteamPlayerFeedbackResearchReportRunData,
  selectedIgdbResearchObject, selectedIgdbSteamResearchObject } from "./test/automaticResearchReportFixture";

const active = { authenticated: true, csrf_token: "c1.test." + "a".repeat(43), session: {
  session_id: "00000000-0000-0000-0000-000000000001", created_at: "2026-09-11T00:00:00Z",
  last_seen_at: "2026-09-11T01:00:00Z", idle_expires_at: "2026-09-11T02:00:00Z",
  absolute_expires_at: "2026-09-12T00:00:00Z" } };
const accounts: AccountSession[] = [];
afterEach(() => { act(() => accounts.forEach((a) => a.dispose())); accounts.length = 0; vi.unstubAllGlobals(); vi.restoreAllMocks(); });
const json = (data: unknown, errors: unknown[] = [], status = 200) =>
  new Response(JSON.stringify({ data, warnings: [], errors }), { status, headers: { "Content-Type": "application/json" } });

describe("ordinary Store and feedback actions", () => {
  it.each(["store", "feedback"] as const)("dispatches only the selected %s capability and reports saved completion", async (family) => {
    Object.defineProperty(HTMLElement.prototype, "scrollIntoView", { configurable: true, value: vi.fn() });
    const report = family === "store" ? createSelectedIgdbSteamResearchReportRunData()
      : createSelectedIgdbSteamPlayerFeedbackResearchReportRunData();
    const { history_capture: omitted, ...result } = report;
    expect(omitted).toBe("not_configured");
    const endpoint = "/api/v1/research-reports/igdb-steam-store-" + (family === "feedback" ? "player-feedback" : "profile");
    const fetcher = vi.fn((input: RequestInfo | URL) => Promise.resolve(String(input) === "/api/v1/session"
      ? json(active) : String(input) === "/api/v1/reports"
        ? json({ reports: [], active_count: 0, next_cursor: null, retention: { policy: "per_user_five_explicit_delete",
          retention_limit: 5, secure_erase_guaranteed: false } })
        : json({ result, history_capture: { status: "saved", report_id: result.run_metadata.report_id,
        detail_path: "/api/v1/reports/" + result.run_metadata.report_id } })));
    vi.stubGlobal("fetch", fetcher);
    const account = new AccountSession(new BffTransport({ kind: "protected", origin: window.location.origin }));
    accounts.push(account);
    const settled = vi.fn();
    await act(async () => { render(<AccountSessionBoundary account={account}>
      <AutomaticResearchReportWorkspace active surface="selected" selectedResearchObject={selectedIgdbResearchObject}
        selectedIgdbSteamResearchObject={selectedIgdbSteamResearchObject} onSteamReportResultChange={settled} />
    </AccountSessionBoundary>); });
    expect(fetcher.mock.calls.map(([input]) => String(input))).toEqual(["/api/v1/session", "/api/v1/reports"]);
    await act(async () => { fireEvent.click(screen.getByRole("button", {
      name: family === "store" ? "Generate Steam Store report" : "Generate report" })); });
    expect(fetcher.mock.calls.map(([input]) => String(input))).toEqual([
      "/api/v1/session", "/api/v1/reports", endpoint, "/api/v1/reports"]);
    expect(settled).toHaveBeenCalledTimes(1);
    expect(settled.mock.calls[0][0].operation).toBe(result.operation);
    expect(screen.getByText("Report generated and saved to your history")).toBeVisible();
    expect(document.getElementById("gmi-steam-page-handoff-marker")).toBeNull();
  });
});
