/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { AccountSession } from "./accountSession";
import { AccountSessionBoundary } from "./AccountSessionBoundary";
import { BffTransport } from "./bffTransport";
import { JointReportWorkspace } from "./JointReportWorkspace";
import { protectedReportSummary } from "./reportWorkflow";
import { GameResearchWorkspace } from "./GameMatchTechnicalPreviewWorkspace";
import { syntheticJob } from "./test/researchProductJobFixture";
import { RecentReportsWorkspace } from "./RecentReportsWorkspace";
import { JOINT_OPERATION, type JointIdentity } from "./jointReport";
import { jointDetail, jointFixture, jointRun } from "./test/jointFixture";
import childFixture from "./test/joint-child.json";
import { InterfaceLanguageProvider, formatUi } from "./i18n/InterfaceLanguage";
import { LanguageSwitcher } from "./i18n/LanguageSwitcher";
import { pendingLanguage } from "./test/reportLanguageVersionsFixture";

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
  const fetcher = globalThis.fetch;
  vi.stubGlobal("fetch", (input: RequestInfo | URL, init?: RequestInit) => {
    const path = String(input);
    if (path.endsWith("/strategy")) {
      const reportId = path.split("/").at(-2)!;
      expect([value.report.report_id, childFixture.report.report_id]).toContain(reportId);
      return Promise.resolve(json({ report_id: reportId, original_sha256: "b".repeat(64),
        state: "closed", attempt_id: null, saved_attempt_id: null, execution_available: false,
        analysis: null, cost: null }));
    }
    if (path.endsWith("/commercial")) return Promise.resolve(json({
      report_id: path.split("/").at(-2)!, original_sha256: "b".repeat(64), commercial: null
    }));
    return fetcher(input, init);
  });
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: window.location.origin }));
  accounts.push(account);
  Object.defineProperty(HTMLElement.prototype, "scrollIntoView", { configurable: true, value: vi.fn() });
  render(<AccountSessionBoundary account={account}>{children}</AccountSessionBoundary>);
  return account;
}
const value = jointFixture(), saved = jointDetail(value), id = saved.summary.report_id;

it.each(["eligible", "unavailable"] as const)("checks a single saved report's price eligibility (%s) without dispatching", async availability => {
  const priceRequests: unknown[] = [];
  vi.stubGlobal("fetch", (input: RequestInfo | URL, init?: RequestInit) => {
    const path = String(input);
    if (path === "/api/v1/session") return Promise.resolve(json(session()));
    if (path === "/api/v1/reports") return Promise.resolve(json({ reports: [saved.summary], active_count: 1, next_cursor: null, retention }));
    expect(path).toBe(`/api/v1/reports/${id}/market-comparison`);
    priceRequests.push(JSON.parse(String(init?.body)));
    return Promise.resolve(json({ refresh: null, availability, versions: [], retry_at: null,
      offer: availability === "eligible" ? "01234567-1234-4123-b123-123456789012" : null }));
  });
  mount(<RecentReportsWorkspace />);
  fireEvent.click(await screen.findByText("Compare reports or update prices"));
  fireEvent.change(screen.getByLabelText("Baseline report"), { target: { value: id } });
  expect(screen.getByRole("button", { name: "View changes" })).toBeDisabled();
  expect(priceRequests).toEqual([]);
  fireEvent.click(await screen.findByRole("button", { name: "Check price update" }));
  if (availability === "eligible") {
    expect(await screen.findByRole("button", { name: "Request one price update" })).toBeEnabled();
  } else {
    expect(await screen.findByText("No price update is available for this selection.")).toBeVisible();
    expect(screen.queryByRole("button", { name: "Request one price update" })).toBeNull();
  }
  expect(priceRequests).toEqual([{ action: "price_refresh_status", scope: "analysis", library: "versions" }]);
});

const identity: JointIdentity = {
  operation: "joint_game_identity_manifest", selection: { igdb_id: 1950,
    selected_title: value.report.research_object.title, research_object_revision: 1 },
  requested_streams: value.descriptor.scope.requested_streams,
  verified_at: "2026-09-24T06:00:00Z", expires_at: "2026-09-25T06:00:00Z",
  fresh_source_requests: 0, report_generated: false
};

it("does not label an accepted joint task as failed alongside the previous report", async () => {
  let submitted = 0;
  const active = session();
  vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const path = String(input);
    if (path === "/api/v1/session") return json(active);
    if (path === "/api/v1/reports") return json({ reports: [], active_count: 0, next_cursor: null, retention });
    expect(path).toBe("/api/v1/research-reports/available-sources");
    if (++submitted === 1) return json({ result: jointRun(value), history_capture: { status: "saved",
      report_id: id, detail_path: "/api/v1/reports/" + id } });
    const request = new Headers(init?.headers).get("Idempotency-Key")!;
    return json({ ...syntheticJob(), request_id: request, status_url: "/api/v1/research-products/" + request }, [], 202);
  }));
  mount(<JointReportWorkspace identity={identity} />);
  const generate = await screen.findByRole("button", { name: "Generate report" });
  await waitFor(() => expect(generate).toBeEnabled());
  fireEvent.click(generate);
  await screen.findByRole("navigation", { name: "Joint report contents" });
  await waitFor(() => expect(generate).toBeEnabled());
  fireEvent.click(generate);
  await screen.findByText("Request accepted. Waiting for its turn; processing has not started.");
  expect(screen.queryByText(/latest attempt did not produce a new report/)).toBeNull();
  expect(screen.getByText("Previous successful result")).toBeVisible();
});

it("generates once, exposes fourteen sections, keyboard navigation and exact original views", { timeout: 10_000 }, async () => {
  const paths: string[] = [], active = session();
  vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL) => {
    const path = String(input); paths.push(path);
    if (path === "/api/v1/session") return Promise.resolve(json(active));
    if (path === "/api/v1/reports") return Promise.resolve(json({ reports: [], active_count: 0, next_cursor: null, retention }));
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
    if (path === "/api/v1/reports") return Promise.resolve(json({ reports: [saved.summary], active_count: 1, next_cursor: null, retention }));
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
  const contents = await screen.findByRole("navigation", { name: "Joint report contents" });
  expect(await within(contents).findByRole("heading", { name: "Contents · 14 sections" })).toBeVisible();
  expect(paths.some((p) => p.includes("research-reports"))).toBe(false);
  const continuation = screen.getByRole("region", { name: "Joint same-scope report" });
  fireEvent.click(within(continuation).getByRole("button", { name: "Create same-scope report" }));
  const dialog = await screen.findByRole("dialog", { name: "Generate a fresh report?" });
  fireEvent.click(within(dialog).getByRole("button", { name: "Confirm new report" }));
  await waitFor(() => expect(document.getElementById("joint-child-heading")).toBeInTheDocument());
  expect(document.querySelectorAll('nav[aria-label="Joint report contents"]')).toHaveLength(2);
  expect(screen.getByText("partial coverage")).toBeVisible();
  const childTitle = document.getElementById("joint-child-heading");
  await waitFor(() => expect(childTitle).toHaveFocus());
  expect(vi.mocked(HTMLElement.prototype.scrollIntoView).mock.instances.at(-1)).toBe(childTitle);
  expect(JSON.stringify(saved)).toBe(original);
  expect(paths.filter((p) => p.endsWith("/regeneration-intents/run"))).toHaveLength(1);
});

it("asks before generating, opens supplement steps, cancels without IO and continues only explicitly", async () => {
  const active = session(), bodies: Record<string, unknown>[] = [];
  const steam = value.descriptor.scope.bindings.find(binding => binding.stream === "steam_store")!;
  const selected: JointIdentity = { ...identity, steam_candidate: { title: identity.selection.selected_title,
    binding: steam, source_url: "https://store.steampowered.com/app/" + steam.provider_id + "/" } };
  const choice = { operation: JOINT_OPERATION, status: "steam_access_required", selection: selected.selection,
    steam_app_id: Number(steam.provider_id), reason: "age_gate", provider_call_count: 0, report_generated: false };
  vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const path = String(input);
    if (path === "/api/v1/session") return Promise.resolve(json(active));
    if (path === "/api/v1/reports") return Promise.resolve(json({ reports: [], active_count: 0, next_cursor: null, retention }));
    expect(path).toBe("/api/v1/research-reports/available-sources");
    const body = JSON.parse(String(init?.body)); bodies.push(body);
    if (!body.steam_access_decision) return Promise.resolve(json(choice));
    expect(body).toEqual({ selection: selected.selection, steam_access_decision: "continue_without_store" });
    return Promise.resolve(json({ result: jointRun(value), history_capture: { status: "saved",
      report_id: id, detail_path: "/api/v1/reports/" + id } }));
  }));
  mount(<JointReportWorkspace identity={selected} />);
  const generate = await screen.findByRole("button", { name: "Generate report" });
  await waitFor(() => expect(generate).toBeEnabled());
  const disclosure = screen.getByText("Steam page access and optional supplement").closest("details")!;
  expect(disclosure.open).toBe(false);
  fireEvent.click(generate);
  const heading = await screen.findByRole("heading", { name: "Steam requires an age check" });
  await waitFor(() => expect(heading).toHaveFocus());
  expect(bodies).toHaveLength(1);
  expect(generate).toBeDisabled();
  expect(screen.queryByRole("navigation", { name: "Joint report contents" })).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "View extension steps" }));
  expect(disclosure.open).toBe(true);
  expect(disclosure.querySelector("summary")).toHaveFocus();
  expect(bodies).toHaveLength(1);
  expect(document.getElementById("gmi-steam-page-handoff-marker")).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
  expect(generate).toHaveFocus();
  expect(generate).toBeEnabled();
  expect(bodies).toHaveLength(1);
  fireEvent.click(generate);
  await screen.findByRole("heading", { name: "Steam requires an age check" });
  fireEvent.click(screen.getByRole("button", { name: "Continue with available sources" }));
  const reportTitle = await screen.findByRole("heading", { name: value.report.research_object.title, level: 2 });
  await waitFor(() => expect(reportTitle).toHaveFocus());
  expect(bodies).toHaveLength(3);
  expect(screen.queryByRole("heading", { name: "Steam requires an age check" })).not.toBeInTheDocument();
});

it("closes the child confirmation before focusing the choice and uses a fresh intent to continue", async () => {
  const active = session(), child = jointFixture(childFixture), original = JSON.stringify(saved);
  const steam = value.descriptor.scope.bindings.find(binding => binding.stream === "steam_store")!;
  let intents = 0;
  const bodies: Record<string, unknown>[] = [];
  vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const path = String(input);
    if (path === "/api/v1/session") return Promise.resolve(json(active));
    if (path === "/api/v1/reports") return Promise.resolve(json({ reports: [saved.summary], active_count: 1, next_cursor: null, retention }));
    if (path.endsWith("/regeneration-intents")) {
      intents++;
      return Promise.resolve(json({ operation: "research_report_regeneration_intent_create",
        regeneration_intent_id: (intents === 1 ? "A" : "B").repeat(43), parent_report_id: id,
        generation_operation: JOINT_OPERATION, report_family: "joint_game_evidence", execution_kind: "direct",
        expires_at: new Date(Date.now() + 60000).toISOString(),
        research_object: { research_object_id: saved.summary.research_object_id, title: saved.summary.research_object_title } }));
    }
    expect(path).toBe("/api/v1/research-reports/regeneration-intents/run");
    const body = JSON.parse(String(init?.body)); bodies.push(body);
    if (bodies.length === 1) return Promise.resolve(json({ operation: JOINT_OPERATION,
      status: "steam_access_required", selection: identity.selection, steam_app_id: Number(steam.provider_id),
      reason: "age_gate", provider_call_count: 0, report_generated: false }));
    expect(body).toEqual({ regeneration_intent_id: "B".repeat(43), steam_access_decision: "continue_without_store" });
    return Promise.resolve(json({ result: jointRun(child), history_capture: { status: "saved",
      report_id: child.report.report_id, detail_path: "/api/v1/reports/" + child.report.report_id } }));
  }));
  mount(<JointReportWorkspace parent={{ kind: "protected", value: saved, summary: protectedReportSummary(saved.summary) }} />);
  const generate = await screen.findByRole("button", { name: "Create same-scope report" });
  await waitFor(() => expect(generate).toBeEnabled());
  fireEvent.click(generate);
  const dialog = await screen.findByRole("dialog", { name: "Generate a fresh report?" });
  fireEvent.click(within(dialog).getByRole("button", { name: "Confirm new report" }));
  const heading = await screen.findByRole("heading", { name: "Steam requires an age check" });
  await waitFor(() => expect(heading).toHaveFocus());
  expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Return to research to select this game and prepare a page supplement" })).toHaveAttribute("href", "/research");
  expect(intents).toBe(1);
  fireEvent.click(screen.getByRole("button", { name: "Continue with available sources" }));
  await waitFor(() => expect(document.getElementById("joint-child-heading")).toHaveFocus());
  expect(intents).toBe(2);
  expect(bodies).toHaveLength(2);
  expect(JSON.stringify(saved)).toBe(original);
});

it.each(["en", "zh-CN", "zh-TW"] as const)("defaults a private report to %s and sends one explicit language", async language => {
  const active = session(), requested: Record<string, unknown>[] = [], translated = jointFixture();
  const translationRequests: RequestInit[] = [];
  translated.descriptor.report_language = language;
  vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const path = String(input);
    if (path === "/api/v1/session") return Promise.resolve(json(active));
    if (path === "/api/v1/reports") return Promise.resolve(json({ reports: [], active_count: 0, next_cursor: null, retention }));
    if (path === "/api/v1/reports/" + id + "/translation?language=" + language) {
      translationRequests.push(init!);
      const pending = { ...pendingLanguage(language), report_id: id };
      return Promise.resolve(json({
        ...pending, state: "failed_before_dispatch", add_allowed: false,
        attempt_id: "00000000-0000-0000-0000-000000000001", retry_allowed: true
      }));
    }
    expect(path).toBe("/api/v1/research-reports/available-sources");
    requested.push(JSON.parse(String(init?.body)));
    return Promise.resolve(json({ result: jointRun(translated), history_capture: { status: "saved",
      report_id: id, detail_path: "/api/v1/reports/" + id } }));
  }));
  mount(<InterfaceLanguageProvider initialLanguage={language}><JointReportWorkspace
    identity={{ ...identity, private_access: true }} /></InterfaceLanguageProvider>);
  const choice = await screen.findByRole("combobox", { name: formatUi("Report language", language) });
  await waitFor(() => expect(choice).toBeEnabled());
  expect(choice).toHaveValue(language);
  expect(requested).toHaveLength(0);
  fireEvent.click(screen.getByRole("button", { name: formatUi("Generate report", language) }));
  await screen.findByRole("heading", { name: value.report.research_object.title, level: 2 });
  expect(requested).toEqual([{ selection: identity.selection, report_language: language }]);
  await screen.findByRole("button", { name: formatUi("Retry translation", language) });
  expect(translationRequests.map(request => request.method)).toEqual(["GET"]);
  expect(translationRequests[0].body).toBeUndefined();
  fireEvent.click(screen.getByRole("button", { name: formatUi("Retry translation", language) }));
  await waitFor(() => expect(translationRequests).toHaveLength(2));
  expect(JSON.parse(String(translationRequests[1].body))).toEqual({
    mode: "retry", prior_attempt: "00000000-0000-0000-0000-000000000001"
  });
  expect(screen.getByRole("heading", { name: value.report.research_object.title, level: 2 })).toHaveFocus();
});

it("follows interface language until a report choice is explicit, then preserves it", async () => {
  const active = session();
  vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL) => {
    if (String(input) === "/api/v1/session") return Promise.resolve(json(active));
    expect(String(input)).toBe("/api/v1/reports");
    return Promise.resolve(json({ reports: [], active_count: 0, next_cursor: null, retention }));
  }));
  mount(<InterfaceLanguageProvider initialLanguage="zh-CN"><LanguageSwitcher /><JointReportWorkspace
    identity={{ ...identity, private_access: true }} /></InterfaceLanguageProvider>);
  const report = await screen.findByRole("combobox", { name: "报告语言" });
  await waitFor(() => expect(report).toBeEnabled());
  fireEvent.click(screen.getByRole("button", { name: formatUi("Interface language", "zh-CN") }));
  fireEvent.click(await screen.findByRole("menuitemradio", { name: "繁體中文" }));
  await waitFor(() => expect(screen.queryByRole("menu")).not.toBeInTheDocument());
  expect(report).toHaveValue("zh-TW");
  fireEvent.change(report, { target: { value: "en" } });
  fireEvent.click(screen.getByRole("button", { name: formatUi("Interface language", "zh-TW") }));
  fireEvent.click(await screen.findByRole("menuitemradio", { name: "简体中文" }));
  await waitFor(() => expect(screen.queryByRole("menu")).not.toBeInTheDocument());
  expect(report).toHaveValue("en");
  expect(screen.getByRole("button", { name: "生成报告" })).toBeEnabled();
});

it("refuses a generation response that silently changed the requested report language", async () => {
  const active = session(), wrong = jointFixture();
  wrong.descriptor.report_language = "zh-TW";
  vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const path = String(input);
    if (path === "/api/v1/session") return Promise.resolve(json(active));
    if (path === "/api/v1/reports") return Promise.resolve(json({ reports: [], active_count: 0, next_cursor: null, retention }));
    expect(JSON.parse(String(init?.body)).report_language).toBe("en");
    return Promise.resolve(json({ result: jointRun(wrong), history_capture: { status: "saved",
      report_id: id, detail_path: "/api/v1/reports/" + id } }));
  }));
  mount(<InterfaceLanguageProvider initialLanguage="en"><JointReportWorkspace
    identity={{ ...identity, private_access: true }} /></InterfaceLanguageProvider>);
  const generate = await screen.findByRole("button", { name: "Generate report" });
  await waitFor(() => expect(generate).toBeEnabled());
  fireEvent.click(generate);
  await screen.findByRole("alert");
  expect(screen.queryByRole("heading", { name: value.report.research_object.title, level: 2 })).not.toBeInTheDocument();
});

it("keeps insufficient evidence separate and recovers an unknown 503 without duplicate generation", async () => {
  let attempt = 0, statusReads = 0;
  const active = session();
  const outcomes = value.outcomes.map((o) => ({ ...o, disposition: "missing", coverage: null,
    reason: "no_data", retained_count: 0 }));
  vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const path = String(input);
    if (path === "/api/v1/session") return Promise.resolve(json(active));
    if (path === "/api/v1/reports") return Promise.resolve(json({ reports: [], active_count: 0, next_cursor: null, retention }));
    if (path === "/api/v1/auth/capabilities") return Promise.resolve(json({ public_signup: "disabled" }));
    if (path.startsWith("/api/v1/research-products/")) {
      expect(init?.method).toBe("GET");
      statusReads++;
      return Promise.resolve(json(null, [{ code: "service_unavailable",
        message: "The saved request status is temporarily unavailable." }], 503));
    }
    expect(path).toBe("/api/v1/research-reports/available-sources");
    expect(init?.method).toBe("POST");
    attempt++;
    if (attempt === 1) return Promise.resolve(json({ operation: JOINT_OPERATION,
      status: "insufficient_evidence", outcomes, provider_call_count: 0 }));
    return Promise.resolve(json(null, [{ code: "service_unavailable",
      message: "The research service is unavailable." }], 503));
  }));
  mount(<JointReportWorkspace identity={identity} />);
  const generate = await screen.findByRole("button", { name: "Generate report" });
  await waitFor(() => expect(generate).toBeEnabled());
  fireEvent.click(generate);
  expect(await screen.findByRole("region", { name: "Insufficient evidence" })).toBeVisible();
  expect(screen.queryByRole("navigation", { name: "Joint report contents" })).not.toBeInTheDocument();
  fireEvent.click(generate);
  expect(await screen.findByText("The research service is unavailable.")).toBeVisible();
  await waitFor(() => expect(statusReads).toBe(1));
  fireEvent.click(generate);
  expect(await screen.findByText("This request has already been submitted. Its existing status will be checked; no duplicate was started.")).toBeVisible();
  expect(attempt).toBe(2);
  expect(statusReads).toBe(1);
});

it("removes private state when a dispatched generation returns 401", async () => {
  let attempts = 0;
  const active = session();
  vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const path = String(input);
    if (path === "/api/v1/session") return Promise.resolve(json(active));
    if (path === "/api/v1/reports") return Promise.resolve(json({ reports: [], active_count: 0, next_cursor: null, retention }));
    if (path === "/api/v1/auth/capabilities") return Promise.resolve(json({ public_signup: "disabled" }));
    expect(path).toBe("/api/v1/research-reports/available-sources");
    expect(init?.method).toBe("POST");
    attempts++;
    return Promise.resolve(json(null, [{ code: "authentication_required",
      message: "An active application session is required." }], 401));
  }));
  mount(<JointReportWorkspace identity={identity} />);
  const generate = await screen.findByRole("button", { name: "Generate report" });
  await waitFor(() => expect(generate).toBeEnabled());
  fireEvent.click(generate);
  expect(await screen.findByRole("button", { name: "Sign in" })).toBeEnabled();
  expect(screen.getByRole("status")).toHaveTextContent("Sign in again");
  expect(screen.queryByRole("region", { name: "Joint game research" })).not.toBeInTheDocument();
  expect(attempts).toBe(1);
});
