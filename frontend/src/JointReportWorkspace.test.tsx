/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { AccountSession } from "./accountSession";
import { AccountSessionBoundary } from "./AccountSessionBoundary";
import { BffTransport } from "./bffTransport";
import { JointReportWorkspace } from "./JointReportWorkspace";
import { GameResearchWorkspace } from "./GameMatchTechnicalPreviewWorkspace";
import { RecentReportsWorkspace } from "./RecentReportsWorkspace";
import { JOINT_OPERATION, type JointIdentity } from "./jointReport";
import { jointDetail, jointFixture, jointRun } from "./test/jointFixture";
import childFixture from "./test/joint-child.json";

const accounts: AccountSession[] = [];
afterEach(() => { act(() => accounts.forEach((a) => a.dispose())); accounts.length = 0; vi.restoreAllMocks(); });
const json = (data: unknown, errors: unknown[] = [], status = 200) =>
  new Response(JSON.stringify({ data, warnings: [], errors }), { status, headers: { "Content-Type": "application/json" } });
const retention = { policy: "per_user_five_explicit_delete", retention_limit: 5, secure_erase_guaranteed: false };
function session() {
  const now = Date.now();
  return { authenticated: true, csrf_token: "c1.test." + "a".repeat(43), session: {
    session_id: "00000000-0000-0000-0000-000000000001",
    created_at: new Date(now - 1000).toISOString(), last_seen_at: new Date(now).toISOString(),
    idle_expires_at: new Date(now + 299000).toISOString(), absolute_expires_at: new Date(now + 299000).toISOString()
  } };
}
function mount(children: React.ReactNode) {
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: window.location.origin }));
  accounts.push(account);
  Object.defineProperty(HTMLElement.prototype, "scrollIntoView", { configurable: true, value: vi.fn() });
  render(<AccountSessionBoundary account={account}>{children}</AccountSessionBoundary>);
  return account;
}
const value = jointFixture(), saved = jointDetail(value), id = saved.summary.report_id;
const identity: JointIdentity = {
  operation: "joint_game_identity_manifest", selection: { igdb_id: 1950,
    selected_title: value.report.research_object.title, research_object_revision: 1 },
  requested_streams: value.descriptor.scope.requested_streams,
  verified_at: "2026-09-24T06:00:00Z", expires_at: "2026-09-25T06:00:00Z",
  fresh_source_requests: 0, report_generated: false
};

it("generates once, exposes fourteen sections, keyboard navigation and exact original views", { timeout: 10_000 }, async () => {
  const paths: string[] = [], active = session();
  vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL) => {
    const path = String(input); paths.push(path);
    if (path === "/api/v1/session") return Promise.resolve(json(active));
    if (path === "/api/v1/reports") return Promise.resolve(json({ reports: [], retention }));
    if (path === "/api/v1/game-identities/matches/resolve") return Promise.resolve(json(identity));
    expect(path).toBe("/api/v1/research-reports/available-sources");
    return Promise.resolve(json({ result: jointRun(value), history_capture: { status: "saved",
      report_id: id, detail_path: "/api/v1/reports/" + id } }));
  }));
  const account = mount(<GameResearchWorkspace active />);
  const gameName = await screen.findByRole("textbox", { name: "Game name" });
  const stages = screen.getByRole("list", { name: "Research steps" });
  expect(within(stages).getByText(/Find the game/)).toHaveAttribute("aria-current", "step");
  fireEvent.change(gameName, { target: { value: "Clockwork Orchard" } });
  fireEvent.click(screen.getByRole("button", { name: "Search games" }));
  const generate = await screen.findByRole("button", { name: "Generate report" });
  await waitFor(() => expect(generate).toBeEnabled());
  expect(within(stages).getByText(/Review the scope/)).toHaveAttribute("aria-current", "step");
  expect(paths.some(path => path.endsWith("/available-sources"))).toBe(false);
  await act(async () => { fireEvent.click(generate); fireEvent.click(generate); });
  expect(within(stages).getByText(/Read the evidence/)).toHaveAttribute("aria-current", "step");
  const contents = await screen.findByRole("navigation", { name: "Joint report contents" });
  expect(within(contents).getAllByRole("link")).toHaveLength(14);
  const reportTitle = screen.getByRole("heading", { name: value.report.research_object.title, level: 2 });
  expect(reportTitle).toHaveFocus();
  expect(vi.mocked(HTMLElement.prototype.scrollIntoView).mock.instances.at(-1)).toBe(reportTitle);
  expect(HTMLElement.prototype.scrollIntoView).toHaveBeenLastCalledWith({ block: "start", behavior: "instant" });
  expect(screen.getByRole("region", { name: "Professional critic evaluation" })).toBeVisible();
  expect(screen.getByRole("region", { name: "Pricing and promotions" })).toBeVisible();
  const pricingLink = within(contents).getByRole("link", { name: "Pricing and promotions" });
  fireEvent.click(pricingLink);
  const pricing = screen.getByRole("region", { name: "Pricing and promotions" });
  expect(pricing).toHaveFocus();
  const revealCount = vi.mocked(HTMLElement.prototype.scrollIntoView).mock.calls.length;
  await act(async () => account.check());
  expect(pricing).toHaveFocus();
  expect(vi.mocked(HTMLElement.prototype.scrollIntoView).mock.calls).toHaveLength(revealCount);
  fireEvent.keyDown(screen.getByRole("tab", { name: "Report" }), { key: "ArrowRight" });
  expect(screen.getByRole("tab", { name: "Evidence" })).toHaveFocus();
  expect(screen.getByRole("heading", { name: "Source → Fact → Claim" })).toBeVisible();
  fireEvent.click(screen.getByRole("tab", { name: "Markdown" }));
  expect(screen.getByRole("tabpanel").textContent).toBe(value.markdown);
  fireEvent.click(screen.getByRole("tab", { name: "Json" }));
  expect(JSON.parse(screen.getByRole("tabpanel").textContent!)).toEqual(value);
  expect(paths.filter((p) => p.endsWith("/available-sources"))).toHaveLength(1);
});

it("reopens immutable history and creates a partial child with the same scope", async () => {
  const child = jointFixture(childFixture), active = session(), paths: string[] = [], original = JSON.stringify(saved);
  vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL) => {
    const path = String(input); paths.push(path);
    if (path === "/api/v1/session") return Promise.resolve(json(active));
    if (path === "/api/v1/reports") return Promise.resolve(json({ reports: [saved.summary], retention }));
    if (path === "/api/v1/reports/" + id) return Promise.resolve(json(saved));
    if (path.endsWith("/regeneration-intents")) return Promise.resolve(json({
      operation: "research_report_regeneration_intent_create", regeneration_intent_id: "A".repeat(43),
      parent_report_id: id, generation_operation: JOINT_OPERATION, report_family: "joint_game_evidence",
      execution_kind: "direct", expires_at: new Date(Date.now() + 60000).toISOString(),
      research_object: { research_object_id: saved.summary.research_object_id, title: saved.summary.research_object_title }
    }));
    expect(path).toBe("/api/v1/research-reports/regeneration-intents/run");
    return Promise.resolve(json({ result: jointRun(child), history_capture: { status: "saved",
      report_id: child.report.report_id, detail_path: "/api/v1/reports/" + child.report.report_id } }));
  }));
  mount(<RecentReportsWorkspace />);
  fireEvent.click(await screen.findByRole("button", { name: "Open saved report: Clockwork Orchard" }));
  expect(await screen.findByRole("heading", { name: "Contents · 14 sections" })).toBeVisible();
  expect(paths.some((p) => p.includes("research-reports"))).toBe(false);
  fireEvent.click(screen.getByRole("button", { name: "Create same-scope report" }));
  const dialog = await screen.findByRole("dialog", { name: "Generate a fresh report?" });
  fireEvent.click(within(dialog).getByRole("button", { name: "Confirm new report" }));
  await waitFor(() => expect(screen.getAllByRole("navigation", { name: "Joint report contents" })).toHaveLength(2));
  expect(screen.getByText("partial coverage")).toBeVisible();
  const childTitle = document.getElementById("joint-child-heading");
  await waitFor(() => expect(childTitle).toHaveFocus());
  expect(vi.mocked(HTMLElement.prototype.scrollIntoView).mock.instances.at(-1)).toBe(childTitle);
  expect(JSON.stringify(saved)).toBe(original);
  expect(paths.filter((p) => p.endsWith("/regeneration-intents/run"))).toHaveLength(1);
});

it("keeps insufficient evidence separate, reports 503, and removes private state on 401", async () => {
  let attempt = 0;
  const active = session();
  const outcomes = value.outcomes.map((o) => ({ ...o, disposition: "missing", coverage: null,
    reason: "no_data", retained_count: 0 }));
  vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL) => {
    const path = String(input);
    if (path === "/api/v1/session") return Promise.resolve(json(active));
    if (path === "/api/v1/reports") return Promise.resolve(json({ reports: [], retention }));
    if (path === "/api/v1/auth/capabilities") return Promise.resolve(json({ public_signup: "disabled" }));
    expect(path).toBe("/api/v1/research-reports/available-sources");
    attempt++;
    if (attempt === 1) return Promise.resolve(json({ operation: JOINT_OPERATION,
      status: "insufficient_evidence", outcomes, provider_call_count: 0 }));
    return Promise.resolve(json(null, [{ code: attempt === 2 ? "service_unavailable" : "authentication_required",
      message: attempt === 2 ? "The research service is unavailable." : "An active application session is required." }],
    attempt === 2 ? 503 : 401));
  }));
  mount(<JointReportWorkspace identity={identity} />);
  const generate = await screen.findByRole("button", { name: "Generate report" });
  await waitFor(() => expect(generate).toBeEnabled());
  fireEvent.click(generate);
  expect(await screen.findByRole("region", { name: "Insufficient evidence" })).toBeVisible();
  expect(screen.queryByRole("navigation", { name: "Joint report contents" })).not.toBeInTheDocument();
  fireEvent.click(generate);
  expect(await screen.findByText("The research service is unavailable.")).toBeVisible();
  fireEvent.click(generate);
  expect(await screen.findByRole("button", { name: "Sign in" })).toBeEnabled();
  expect(screen.getByRole("status")).toHaveTextContent("Sign in again");
  expect(screen.queryByRole("region", { name: "Joint game research" })).not.toBeInTheDocument();
  expect(attempt).toBe(3);
});
