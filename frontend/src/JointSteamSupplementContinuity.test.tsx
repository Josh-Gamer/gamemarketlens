/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { AccountSession } from "./accountSession";
import { AccountSessionBoundary } from "./AccountSessionBoundary";
import { BffTransport } from "./bffTransport";
import { JointReportWorkspace } from "./JointReportWorkspace";
import type { JointIdentity } from "./jointReport";
import { supplementSelection } from "./jointSteamSupplement";
import { jointFixture, jointRun } from "./test/jointFixture";
import supplemented from "./test/c17-supplement.json";

const accounts: AccountSession[] = [];
afterEach(() => {
  act(() => accounts.forEach(account => account.dispose())); accounts.length = 0;
  sessionStorage.removeItem("gml.product-requests.v1");
});
function deferred<T>() {
  let resolve!: (value: T) => void, reject!: (reason: unknown) => void;
  const promise = new Promise<T>((yes, no) => { resolve = yes; reject = no; });
  return { promise, resolve, reject };
}
const json = (data: unknown, status = 200) => new Response(JSON.stringify({ data, warnings: [], errors: [] }),
  { status, headers: { "Content-Type": "application/json" } });

// Exercise the submitted joint supplement, not only the earlier pairing screen.
// Visibility events model an application switch; they do not prove a historical OS event.
it.each(["result first", "check first", "session denied", "connection lost"] as const)(
  "preserves submitted supplement ownership across foreground checks: %s", { timeout: 15_000 }, async outcome => {
    const value = jointFixture(supplemented);
    value.descriptor.steam_supplement!.previous_report_id = null;
    const reportId = value.report.report_id;
    const identity: JointIdentity = {
      operation: "joint_game_identity_manifest", selection: { igdb_id: 1950,
        selected_title: value.report.research_object.title, research_object_revision: 1 },
      requested_streams: value.descriptor.scope.requested_streams,
      verified_at: value.report.generated_at, expires_at: new Date(Date.now() + 60_000).toISOString(),
      fresh_source_requests: 0, report_generated: false,
      steam_candidate: { title: value.report.research_object.title,
        source_url: "https://www.igdb.com/games/synthetic",
        binding: value.descriptor.scope.bindings.find(row => row.stream === "steam_store")! }
    };
    const now = Date.now(), active = { authenticated: true, csrf_token: "c1.test." + "a".repeat(43), session: {
      session_id: "00000000-0000-0000-0000-000000000001",
      created_at: new Date(now - 1000).toISOString(), last_seen_at: new Date(now).toISOString(),
      idle_expires_at: new Date(now + 299_000).toISOString(), absolute_expires_at: new Date(now + 299_000).toISOString()
    } };
    const pairing = { operation: "joint_steam_supplement_pairing", pairing_id: "A".repeat(22),
      pairing_token: "T".repeat(43), bridge_nonce: "B".repeat(22),
      capture_protocol: "steam_store_browser_parser_capsule_v1", expires_at: new Date(now + 60_000).toISOString(),
      research_object: supplementSelection(identity) };
    const fresh = deferred<Response>(), result = deferred<Response>();
    let checks = 0, submissions = 0, recoveryReads = 0, requestId = "";
    let submittedSignal: AbortSignal | null | undefined;
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const path = String(input);
      if (path === "/api/v1/session") return ++checks === 1 ? Promise.resolve(json(active)) : fresh.promise;
      if (path === "/api/v1/reports") return Promise.resolve(json({ reports: [], active_count: 0, next_cursor: null,
        retention: { policy: "per_user_five_explicit_delete", retention_limit: 5, secure_erase_guaranteed: false } }));
      if (path === "/api/v1/auth/capabilities") return Promise.resolve(json({ public_sign_up_enabled: false }));
      if (path.startsWith("/api/v1/reports/" + reportId + "/translation?") ||
          path === "/api/v1/reports/" + reportId + "/presentation")
        return Promise.resolve(new Response(JSON.stringify({ data: null, warnings: [], errors: [{ code: "not_found" }] }),
          { status: 404, headers: { "Content-Type": "application/json" } }));
      if (path === "/api/v1/reports/" + reportId + "/strategy") return Promise.resolve(json({ report_id: reportId,
        original_sha256: "b".repeat(64), state: "closed", attempt_id: null, saved_attempt_id: null,
        execution_available: false, analysis: null, cost: null }));
      if (path.startsWith("/api/v1/research-products/")) {
        expect(path).toBe("/api/v1/research-products/" + requestId); expect(init?.method).toBe("GET");
        recoveryReads++;
        return Promise.resolve(new Response(JSON.stringify({ data: null, warnings: [],
          errors: [{ code: "service_unavailable" }] }),
        { status: 503, headers: { "Content-Type": "application/json" } }));
      }
      expect(path).toBe("/api/v1/research-reports/available-sources");
      const body = JSON.parse(String(init?.body));
      if (body.steam_supplement?.handoff.handoff_stage === "begin") return Promise.resolve(json(pairing));
      expect(body.steam_supplement?.handoff.handoff_stage).toBe("submit");
      expect(body.steam_supplement.handoff.pairing_token).toBe(pairing.pairing_token);
      submissions++; requestId = new Headers(init?.headers).get("Idempotency-Key") ?? "";
      submittedSignal = init?.signal;
      submittedSignal?.addEventListener("abort", () => result.reject(new DOMException("Aborted", "AbortError")), { once: true });
      return result.promise;
    }));
    Object.defineProperty(HTMLElement.prototype, "scrollIntoView", { configurable: true, value: vi.fn() });
    const account = new AccountSession(new BffTransport({ kind: "protected", origin: window.location.origin }));
    accounts.push(account);
    render(<AccountSessionBoundary account={account}><JointReportWorkspace identity={identity} /></AccountSessionBoundary>);
    const generate = await screen.findByRole("button", { name: "Generate report" });
    await waitFor(() => expect(generate).toBeEnabled());
    fireEvent.click(screen.getByText("Steam page access and optional supplement"));
    fireEvent.click(screen.getByText("Need help reading the Steam page?"));
    fireEvent.click(screen.getByRole("button", { name: "Supplement Steam store page" }));
    await screen.findByText("Waiting for your explicit Send. No model task is running.");
    fireEvent(window, new MessageEvent("message", { source: window, origin: window.location.origin, data: {
      type: "gmi.steam-page-handoff.capture.v1", handoff_protocol: "gmi_steam_page_handoff_v1",
      capture_protocol: pairing.capture_protocol, pairing_id: pairing.pairing_id, bridge_nonce: pairing.bridge_nonce,
      steam_app_id: pairing.research_object.steam_app_id, research_object_revision: 1,
      page_url: value.descriptor.steam_supplement!.page_url,
      page_html: "<html lang=\"en\"><body>Synthetic public capsule</body></html>"
    } }));
    const submit = screen.getByRole("button", { name: "Generate new report with supplement" });
    fireEvent.click(submit); fireEvent.click(submit);
    expect(submissions).toBe(1); expect(requestId).not.toBe("");
    expect(screen.getByText("Report generating… Saving is not yet confirmed.")).toBeVisible();
    const epoch = account.snapshot().epoch;
    act(() => {
      fireEvent.blur(window);
      vi.spyOn(document, "visibilityState", "get").mockReturnValue("hidden");
      document.dispatchEvent(new Event("visibilitychange"));
    });
    expect(submittedSignal?.aborted).toBe(false); expect(checks).toBe(1);
    act(() => {
      vi.spyOn(document, "visibilityState", "get").mockReturnValue("visible");
      document.dispatchEvent(new Event("visibilitychange")); fireEvent.focus(window);
    });
    expect(checks).toBe(2); expect(submittedSignal?.aborted).toBe(false);
    expect(account.snapshot().epoch).toBe(epoch);
    const savedResult = () => json({ result: jointRun(value), history_capture: { status: "saved",
      report_id: reportId, detail_path: "/api/v1/reports/" + reportId } });
    if (outcome === "result first") {
      await act(async () => { result.resolve(savedResult()); });
      expect(screen.queryByRole("navigation", { name: "Joint report contents" })).not.toBeInTheDocument();
      expect(submittedSignal?.aborted).toBe(false);
    }
    await act(async () => {
      fresh.resolve(json(outcome === "session denied" ? { authenticated: false, csrf_token: null, session: null } : active));
      await account.check();
    });
    if (outcome === "session denied") {
      expect(submittedSignal?.aborted).toBe(true);
      expect(screen.queryByRole("region", { name: "Joint game research" })).not.toBeInTheDocument();
      expect(await screen.findByRole("button", { name: "Sign in" })).toBeVisible();
    } else if (outcome === "connection lost") {
      await act(async () => { result.reject(new TypeError("Offline synthetic connection interruption")); });
      await waitFor(() => expect(recoveryReads).toBe(1));
      expect(screen.queryByRole("navigation", { name: "Joint report contents" })).not.toBeInTheDocument();
      expect(document.body).toHaveTextContent("The connection was interrupted before the response could be confirmed. No automatic retry was made.");
      expect(document.body).toHaveTextContent("check your report library before trying again");
      expect(document.body).not.toHaveTextContent("Saved. A new report");
    } else {
      if (outcome === "check first") await act(async () => { result.resolve(savedResult()); });
      expect(await screen.findByRole("navigation", { name: "Joint report contents" })).toBeVisible();
      expect(screen.getByRole("heading", { name: value.report.research_object.title, level: 2 })).toBeVisible();
      expect(account.snapshot().epoch).toBe(epoch); expect(recoveryReads).toBe(0);
    }
    expect(submissions).toBe(1);
    expect(document.body).not.toHaveTextContent(pairing.pairing_token);
    expect(sessionStorage.getItem("gml.product-requests.v1") ?? "").not.toContain("Synthetic public capsule");
  }
);
