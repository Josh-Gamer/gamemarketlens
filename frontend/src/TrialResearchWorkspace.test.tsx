/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { AccountSession } from "./accountSession";
import { AccountSessionBoundary } from "./AccountSessionBoundary";
import { BffTransport } from "./bffTransport";
import { GameResearchWorkspace } from "./GameMatchTechnicalPreviewWorkspace";
import { JOINT_STREAMS, type JointIdentity } from "./jointReport";
import { createGameIdentityMatchResolveData } from "./test/gameIdentityMatchFixture";
import { InterfaceLanguageProvider, formatUi, type InterfaceLanguage } from "./i18n/InterfaceLanguage";
import { jointFixture } from "./test/jointFixture";
import purchaseReport from "./test/steam-purchase-report.json";
import { selectedPurchase } from "./steamPurchaseSelection";
import { purchaseReviewText } from "./presentation/steamPurchaseReviewCopy";

const accounts: AccountSession[] = [];
afterEach(() => {
  act(() => accounts.forEach(account => account.dispose()));
  accounts.length = 0;
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});
const json = (data: unknown) => new Response(
  JSON.stringify({ data, warnings: [], errors: [] }),
  { headers: { "Content-Type": "application/json" } }
);
function fixture(privateAccess = false) {
  const now = Date.now();
  const ends = new Date(now + 86400000).toISOString();
  const matches = createGameIdentityMatchResolveData();
  matches.requested_language = "en";
  const identity: JointIdentity = {
    operation: "joint_game_identity_manifest",
    selection: { igdb_id: 101, selected_title: "Synthetic Lantern", research_object_revision: 17 },
    requested_streams: [...JOINT_STREAMS], bound_streams: ["igdb"],
    verified_at: new Date(now).toISOString(), expires_at: ends,
    trial_ends_at: privateAccess ? null : ends, private_access: privateAccess,
    fresh_source_requests: 4, report_generated: false
  };
  return { identity, search: { operation: "trial_game_search", matches, ends_at: privateAccess ? null : ends }, session: {
    authenticated: true, csrf_token: "c1.test." + "a".repeat(43), session: {
      session_id: "00000000-0000-0000-0000-000000000001",
      created_at: new Date(now - 1000).toISOString(), last_seen_at: new Date(now).toISOString(),
      idle_expires_at: new Date(now + 299000).toISOString(),
      absolute_expires_at: new Date(now + 299000).toISOString()
    }
  } };
}
function mount(language: InterfaceLanguage = "en") {
  const account = new AccountSession(new BffTransport({
    kind: "protected", origin: window.location.origin
  }));
  accounts.push(account);
  Object.defineProperty(HTMLElement.prototype, "scrollIntoView", {
    configurable: true, value: vi.fn()
  });
  render(<InterfaceLanguageProvider initialLanguage={language}>
    <AccountSessionBoundary account={account}><GameResearchWorkspace active /></AccountSessionBoundary>
  </InterfaceLanguageProvider>);
}
function wire(prepared: Promise<Response>, privateAccess = false, alternatives = false, native = false,
  sourceReply?: (body: Record<string, unknown>) => Response, language: InterfaceLanguage = "en",
  customize?: (search: ReturnType<typeof fixture>["search"]) => void) {
  const data = fixture(privateAccess), requests: { path: string; body: unknown }[] = [];
  data.search.matches.requested_language = language === "zh-CN" ? "zh-Hans" : language === "zh-TW" ? "zh-Hant" : "en";
  customize?.(data.search);
  if (native) {
    Object.assign(data.search, { canonical_sources: ["IGDB", "Wikidata", "Steam"] });
    const matches = data.search.matches;
    matches.provider_records = matches.provider_records.filter(record => record.provider === "wikidata");
    Object.assign(matches.provider_statuses[1], { status: "empty", record_count: 0, message: null });
    Object.assign(matches.matches[0], { match_classification: "single_source",
      member_record_ids: [matches.provider_records[0].record_id], match_reason_codes: [], match_explanations: [] });
    Object.assign(matches.matches[0].capabilities, { source_coverage_available: ["wikidata"],
      runtime_report_reason_code: "current_wikidata_profile_report_on_primary_route",
      runtime_report_explanation: "The exact-QID Wikidata profile report is available after explicit Wikidata-only selection on the primary Research a game route." });
  }
  if (alternatives) {
    const original = data.search.matches;
    original.matches.push({ ...original.matches[0], match_id: "gim-ce910eef4172",
      display_title: "Synthetic Lantern Edition", member_record_ids: ["pir-a1bfa815b161"],
      match_classification: "single_source",
      capabilities: { ...original.matches[0].capabilities, source_coverage_available: ["igdb"],
        runtime_report_reason_code: "current_igdb_profile_report_on_primary_route",
        runtime_report_explanation: "The exact-ID IGDB profile report is available after explicit IGDB-only selection on the primary Research a game route." } });
    original.provider_statuses[1].record_count = 2;
    const member = original.provider_records.find(record => record.provider === "igdb")!;
    original.provider_records.push({ ...member, record_id: "pir-a1bfa815b161",
      display_title: "Synthetic Lantern Edition", provider_record_id: 102, provider_order: 1,
      source_candidate_id: "idc-000000000102", external_identifiers: [] });
  }
  vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const path = String(input);
    requests.push({ path, body: init?.body ? JSON.parse(String(init.body)) : null });
    if (path === "/api/v1/session") return Promise.resolve(json(data.session));
    if (path === "/api/v1/reports") return Promise.resolve(json({ reports: [], active_count: 0, next_cursor: null, retention: {
      policy: "per_user_five_explicit_delete", retention_limit: 5, secure_erase_guaranteed: false
    } }));
    if (path === "/api/v1/game-identities/matches/resolve") return Promise.resolve(json(data.search));
    if (path === "/api/v1/game-identities/trial/presentation") return Promise.resolve(new Response(
      JSON.stringify({ data: null, warnings: [], errors: [{ code: "source_unavailable" }] }),
      { status: 404, headers: { "Content-Type": "application/json" } }
    ));
    expect(path).toBe("/api/v1/game-identities/trial/prepare");
    const body = init?.body ? JSON.parse(String(init.body)) : null;
    if ((body?.action === "review_source" || body?.action === "review_purchase") && sourceReply) return Promise.resolve(sourceReply(body));
    return prepared.then(response => response.clone());
  }));
  return requests;
}
async function select() {
  fireEvent.change(await screen.findByRole("textbox", { name: "Game name" }), {
    target: { value: "Synthetic Lantern" }
  });
  fireEvent.click(screen.getByRole("button", { name: "Search games" }));
  fireEvent.click(await screen.findByRole("button", { name: "Select Synthetic Lantern" }));
}
function ambiguousSearch(search: ReturnType<typeof fixture>["search"]) {
  Object.assign(search, { canonical_sources: ["IGDB", "Wikidata"] });
  const data = search.matches;
  const base = data.matches[0];
  data.matches = data.provider_records.map((record, i) => ({
    ...base, match_id: i ? "gim-111111111111" : "gim-222222222222",
    match_classification: "unresolved", presentation_group: "secondary",
    member_record_ids: [record.record_id], match_reason_codes: [], match_explanations: [],
    ambiguity_reason_codes: ["multiple_igdb_identifiers_on_wikidata", "one_to_many_identifier_ambiguity"],
    ambiguity_notes: ["One Wikidata record links multiple IGDB game IDs; a unique game or edition match has not been verified."],
    capabilities: {
      ...base.capabilities, source_coverage_available: [record.provider], identity_selectable: false,
      identity_selectability_reason_code: "unresolved_match_not_selectable", runtime_report_supported: false,
      runtime_report_reason_code: "identity_not_selectable", report_generation_reason_code: "identity_not_selectable",
      runtime_report_explanation: "This identity is not selectable, so no report route is available.",
      report_generation_explanation: "This identity is not selectable, so report generation is unavailable."
    }
  }));
}

async function showAmbiguous() {
  mount();
  fireEvent.change(await screen.findByRole("textbox", { name: "Game name" }), { target: { value: "Synthetic Lantern" } });
  fireEvent.click(screen.getByRole("button", { name: "Search games" }));
  await screen.findByText("Ambiguous and other results");
  expect(screen.queryByRole("button", { name: /^Select / })).toBeNull();
}

it.each(["IGDB", "Wikidata"])("rechecks only the chosen %s identity without accepting the disputed pair", async provider => {
  const identity = fixture(true).identity;
  if (provider === "IGDB") {
    identity.binding_exclusions = [{ stream: "wikidata", reason: "binding_unverified" }];
  } else {
    identity.selection = { canonical_source: "Wikidata", canonical_source_id: "Q101",
      selected_title: "Synthetic Lantern", research_object_revision: 17 };
    identity.bound_streams = ["wikidata"];
    identity.binding_exclusions = [{ stream: "igdb", reason: "binding_unverified" }];
  }
  const requests = wire(Promise.resolve(json(identity)), true, false, false, undefined, "en", ambiguousSearch);
  await showAmbiguous();
  expect(screen.queryByRole("button", { name: "Generate report" })).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: provider === "IGDB" ? "Verify IGDB record 101" : "Verify Wikidata record Q101" }));
  expect(await screen.findByText("Game identity verified")).toBeVisible();
  expect(requests.filter(r => r.path.endsWith("/trial/prepare")).map(r => r.body)).toEqual([{
    selected_title: "Synthetic Lantern", language: "en", ...(provider === "IGDB" ?
      { igdb_id: 101, exclude_ambiguous_wikidata: true } : { canonical_source: "Wikidata", canonical_source_id: "Q101", exclude_ambiguous_igdb: true })
  }]);
  expect(requests.some(r => r.path.includes("/research-reports/"))).toBe(false);
});

it("does not offer source rechecks for hard conflicts or unapproved sources", async () => {
  wire(Promise.resolve(json(fixture(true).identity)), true, false, false, undefined, "en", search => {
    ambiguousSearch(search);
    Object.assign(search, { canonical_sources: ["IGDB"] });
    search.matches.matches[1].hard_conflict_reason_codes = ["hard_entity_kind_conflict"];
  });
  await showAmbiguous();
  expect(screen.queryByRole("button", { name: /^Verify .* record / })).toBeNull();
});

it.each(["IGDB", "Wikidata"])("rejects a %s preparation reply that silently restored the disputed link", async provider => {
  const identity = fixture(true).identity;
  const name = provider === "IGDB" ? "Verify IGDB record 101" : "Verify Wikidata record Q101";
  if (provider === "Wikidata") identity.selection = { canonical_source: "Wikidata", canonical_source_id: "Q101",
    selected_title: "Synthetic Lantern", research_object_revision: 17 };
  identity.bound_streams = ["igdb", "wikidata"];
  wire(Promise.resolve(json(identity)), true, false, false, undefined, "en", ambiguousSearch);
  await showAmbiguous();
  fireEvent.click(screen.getByRole("button", { name }));
  await waitFor(() => expect(screen.getByRole("button", { name })).toBeEnabled());
  expect(screen.queryByText("Game identity verified")).toBeNull();
  expect(screen.queryByRole("button", { name: "Generate report" })).toBeNull();
});

it("prepares the chosen game once, focuses the review and makes no generation request", async () => {
  let complete!: (value: Response) => void;
  const pending = new Promise<Response>(resolve => { complete = resolve; });
  const requests = wire(pending);
  mount();
  await select();
  expect(screen.getByRole("button", { name: "Select Synthetic Lantern" })).toBeDisabled();
  expect(requests.filter(r => r.path.endsWith("/trial/prepare")).map(r => r.body)).toEqual([
    { igdb_id: 101, selected_title: "Synthetic Lantern", language: "en", wikidata_qid: "Q101" }
  ]);
  await act(async () => complete(json(fixture().identity)));
  await waitFor(() => expect(document.getElementById("trial-preparation-heading")).toHaveFocus());
  expect(screen.getByText("Game identity verified")).toBeVisible();
  expect(screen.getAllByText("No verified binding")).toHaveLength(5);
  expect(screen.queryByText("Game verified. Review available sources before generating.")).not.toBeInTheDocument();
  expect(screen.queryByText(/Trial ends at/)).not.toBeInTheDocument();
  expect(screen.getByText("Identity verification valid until")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Generate report" })).toBeEnabled();
  expect(HTMLElement.prototype.scrollIntoView).toHaveBeenCalledWith({ block: "start", behavior: "instant" });
  expect(requests.some(r => r.path.includes("available-sources") || r.path.includes("/research-reports/"))).toBe(false);
});
it("keeps preparation focus when delayed search focus is drained after selection", async () => {
  let complete!: (value: Response) => void;
  const requests = wire(new Promise<Response>(resolve => { complete = resolve; }));
  mount();
  const name = await screen.findByRole("textbox", { name: "Game name" });
  vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
  try {
    fireEvent.change(name, { target: { value: "Synthetic Lantern" } });
    await act(async () => fireEvent.click(screen.getByRole("button", { name: "Search games" })));
    await act(async () => fireEvent.click(screen.getByRole("button", { name: "Select Synthetic Lantern" })));
    await act(async () => complete(json(fixture().identity)));
    const heading = screen.getByRole("heading", { name: "Synthetic Lantern", level: 3 });
    expect(heading).toHaveFocus();
    await act(async () => vi.advanceTimersByTime(1));
    expect(heading).toHaveFocus();
    expect(screen.getByRole("button", { name: "Generate report" })).toBeEnabled();
    expect(requests.filter(request => request.path.endsWith("/trial/prepare"))).toHaveLength(1);
    expect(requests.some(request => request.path.includes("/research-reports/"))).toBe(false);
  } finally {
    vi.useRealTimers();
  }
});
it("prepares sustained private access without a trial cutoff", async () => {
  const requests = wire(Promise.resolve(json(fixture(true).identity)), true);
  mount();
  await select();
  await waitFor(() => expect(document.getElementById("trial-preparation-heading")).toHaveFocus());
  expect(screen.getByText("Game identity verified")).toBeVisible();
  expect(screen.getByRole("button", { name: "Generate report" })).toBeEnabled();
  expect(HTMLElement.prototype.scrollIntoView).toHaveBeenCalledWith({ block: "start", behavior: "instant" });
  expect(screen.getByText("Save up to five reports per account, kept until you delete them.")).toBeVisible();
  expect(screen.getByText("Identity verification valid until")).toBeInTheDocument();
  expect(screen.queryByText(/Trial ends at/)).not.toBeInTheDocument();
  expect(requests.filter(r => r.path.endsWith("/trial/prepare"))).toHaveLength(1);
});
it("keeps the chosen result visible and folds alternatives without losing access to them", async () => {
  const requests = wire(Promise.resolve(json(fixture(true).identity)), true, true);
  mount();
  await select();
  await waitFor(() => expect(document.getElementById("trial-preparation-heading")).toHaveFocus());
  const alternatives = screen.getByText("Other search results (1)");
  expect(alternatives.closest("details")).not.toHaveAttribute("open");
  expect(screen.getByRole("button", { name: "Select Synthetic Lantern" })).toBeVisible();
  const other = screen.getByRole("button", { name: "Select Synthetic Lantern Edition" });
  expect(other).not.toBeVisible();
  fireEvent.click(alternatives);
  expect(other).toBeVisible();
  fireEvent.click(other);
  expect(requests.filter(r => r.path.endsWith("/trial/prepare")).map(r => r.body)).toEqual([
    { igdb_id: 101, selected_title: "Synthetic Lantern", language: "en", wikidata_qid: "Q101" },
    { igdb_id: 102, selected_title: "Synthetic Lantern Edition", language: "en" }
  ]);
  await screen.findByText("Game preparation failed. No report was generated.");
  await waitFor(() => expect(document.getElementById("game-match-results-heading")).toHaveFocus());
  expect(screen.getByRole("button", { name: "Select Synthetic Lantern" })).toBeVisible();
  expect(screen.getByRole("button", { name: "Select Synthetic Lantern Edition" })).toBeVisible();
  expect(requests.some(r => r.path.includes("/research-reports/"))).toBe(false);
});
it("prepares a Wikidata-only game with the source ID from search and no IGDB request", async () => {
  const data = fixture(true);
  data.identity.selection = { canonical_source: "Wikidata", canonical_source_id: "Q101",
    selected_title: "Synthetic Lantern", research_object_revision: 17 };
  data.identity.bound_streams = ["wikidata"];
  const requests = wire(Promise.resolve(json(data.identity)), true, false, true);
  mount();
  await select();
  await waitFor(() => expect(document.getElementById("trial-preparation-heading")).toHaveFocus());
  expect(screen.getByText("Wikidata ID")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Generate report" })).toBeEnabled();
  expect(requests.filter(r => r.path.endsWith("/trial/prepare")).map(r => r.body)).toEqual([
    { canonical_source: "Wikidata", canonical_source_id: "Q101", selected_title: "Synthetic Lantern", language: "en" }
  ]);
  expect(requests.some(r => r.path.includes("/research-reports/"))).toBe(false);
});
it.each([false, true])("reviews a native source and blocks conflicted confirmation (%s)", async conflict => {
  const data = fixture(true);
  const record = { provider: "opencritic", provider_id: "42", title: "Synthetic Lantern",
    source_url: "https://opencritic.com/game/42/synthetic-lantern", steam_app_id: null, game_type: "base_game" };
  let prepare!: (response: Response) => void;
  const requests = wire(new Promise<Response>(resolve => { prepare = resolve; }), true, false, false, body => {
    if (body.stage === "inspect") return json({ operation: "native_source_review",
      selection: data.identity.selection, record, conflict: conflict ? "steam_identity_conflict" : null, report_generated: false });
    expect(body.record).toEqual(record);
    return json({ ...data.identity, selection: { ...data.identity.selection, research_object_revision: 18 },
      bound_streams: ["igdb", "opencritic"] });
  });
  mount();
  await select();
  // Preparation focuses the heading in a layout effect. Finish the new
  // identity's form reset as well before editing the controlled input.
  await act(async () => prepare(json(data.identity)));
  await waitFor(() => expect(document.getElementById("trial-preparation-heading")).toHaveFocus());
  const generate = screen.getByRole("button", { name: "Generate report" });
  const summary = screen.getByText("Add a missing source");
  const source = within(summary.closest("details")!);
  fireEvent.click(summary);
  const input = source.getByRole("textbox", { name: "OpenCritic game ID" });
  const inspect = source.getByRole("button", { name: "Inspect source record" });
  expect(input).toBeEnabled();
  expect(input).toHaveValue("");
  expect(inspect).toBeDisabled();
  fireEvent.change(input, { target: { value: "42" } });
  expect(input).toHaveValue("42");
  expect(inspect).toBeEnabled();
  fireEvent.click(inspect);
  const confirmation = await source.findByRole("heading", { name: "Confirm the source record" });
  await waitFor(() => expect(confirmation).toHaveFocus());
  expect(generate).toBeDisabled();
  expect(source.getByRole("button", { name: "Confirm source" })).toBeDisabled();
  if (conflict) {
    expect(source.getByRole("alert")).toHaveTextContent("conflicts with a verified source ID");
    expect(screen.queryByRole("checkbox")).not.toBeInTheDocument();
    expect(requests.filter(r => (r.body as { action?: string })?.action === "review_source").map(r => r.body)).toEqual([
      { action: "review_source", stage: "inspect", selection: data.identity.selection, provider: "opencritic", provider_id: "42" }
    ]);
    fireEvent.click(source.getByRole("button", { name: "Cancel" }));
    await waitFor(() => expect(inspect).toHaveFocus());
  } else {
    fireEvent.click(source.getByRole("checkbox", { name: "I checked the source page and confirm that this record describes the selected game." }));
    fireEvent.click(source.getByRole("button", { name: "Confirm source" }));
    await waitFor(() => expect(source.queryByRole("heading", { name: "Confirm the source record" })).not.toBeInTheDocument());
    await waitFor(() => expect(screen.getByLabelText("IsThereAnyDeal game UUID")).toBeInTheDocument());
    const summary = screen.getByText("Add a missing source");
    if (!summary.closest("details")?.open) fireEvent.click(summary);
    expect(screen.getByRole("textbox", { name: "IsThereAnyDeal game UUID" })).toBeVisible();
    expect(requests.filter(r => (r.body as { action?: string })?.action === "review_source").map(r => r.body)).toEqual([
      { action: "review_source", stage: "inspect", selection: data.identity.selection, provider: "opencritic", provider_id: "42" },
      { action: "review_source", stage: "confirm", selection: data.identity.selection, provider: "opencritic", provider_id: "42", record }
    ]);
  }
  await waitFor(() => expect(generate).toBeEnabled());
  expect(requests.some(r => r.path.includes("/research-reports/"))).toBe(false);
});
it.each([
  ["en", "zh-CN"], ["en", "zh-TW"], ["zh-CN", "en"],
  ["zh-CN", "zh-TW"], ["zh-TW", "en"], ["zh-TW", "zh-CN"]
] as const)("preserves %s UI report choice %s across purchase confirmation, then clears it for a new search", async (language, chosen) => {
  const data = fixture(true), report = jointFixture(purchaseReport);
  const catalog = report.steam_purchase!.catalog;
  const product = { kind: "bundle", product_id: 700 } as const;
  const purchase = selectedPurchase(catalog, product)!;
  data.identity.bound_streams = ["igdb", "steam_store"];
  data.identity.steam_candidate = {
    title: "Synthetic Lantern", source_url: "https://store.steampowered.com/app/123456/",
    binding: report.descriptor.scope.bindings.find(binding => binding.stream === "steam_store")!
  };
  const requests = wire(Promise.resolve(json(data.identity)), true, false, false, body => {
    if (body.stage === "inspect") return json({
      operation: "steam_purchase_review", selection: data.identity.selection,
      catalog, requested_product: null, reviewed: null, report_generated: false
    });
    expect(body.reviewed).toEqual(purchase);
    return json({ ...data.identity,
      verified_at: new Date(Date.parse(data.identity.verified_at) + 1000).toISOString(),
      selection: { ...data.identity.selection, research_object_revision: 18 },
      purchase_selection: purchase
    });
  }, language);
  mount(language);
  const search = async () => {
    fireEvent.change(await screen.findByRole("textbox", { name: formatUi("Game name", language) }),
      { target: { value: "Synthetic Lantern" } });
    fireEvent.click(screen.getByRole("button", { name: formatUi("Search games", language) }));
    fireEvent.click(await screen.findByRole("button", { name: /Synthetic Lantern$/ }));
    await waitFor(() => expect(document.getElementById("trial-preparation-heading")).toHaveFocus());
  };
  await search();
  const label = formatUi("Report language", language);
  fireEvent.change(screen.getByRole("combobox", { name: label }), { target: { value: chosen } });
  fireEvent.click(screen.getByText(formatUi("Steam page access and optional supplement", language)));
  fireEvent.click(screen.getByText(purchaseReviewText("heading", language)));
  fireEvent.click(screen.getByRole("button", { name: purchaseReviewText("list", language) }));
  const offer = (await screen.findByRole("link", { name: "Digital Deluxe Edition" })).closest("article")!;
  fireEvent.click(within(offer).getByRole("button", { name: purchaseReviewText("choose", language) }));
  fireEvent.click(screen.getByRole("checkbox", { name: purchaseReviewText("acknowledge", language) }));
  fireEvent.click(screen.getByRole("button", { name: purchaseReviewText("confirm", language) }));
  await waitFor(() => expect(document.getElementById("trial-preparation-heading")).toHaveFocus());
  expect(screen.getByRole("combobox", { name: label })).toHaveValue(chosen);
  expect(screen.getByRole("button", { name: formatUi("Generate report", language) })).toBeEnabled();
  expect(requests.filter(r => (r.body as { stage?: string })?.stage === "confirm")).toHaveLength(1);
  expect(requests.some(r => r.path.includes("/research-reports/"))).toBe(false);
  fireEvent.change(screen.getByRole("textbox", { name: formatUi("Game name", language) }),
    { target: { value: "Next search" } });
  await search();
  expect(screen.getByRole("combobox", { name: label })).toHaveValue(language);
});

it("rejects preparation for a different game", async () => {
  const bad = fixture().identity;
  if (!("igdb_id" in bad.selection)) throw new Error("Legacy fixture required.");
  bad.selection.igdb_id = 202;
  wire(Promise.resolve(json(bad)));
  mount();
  await select();
  await screen.findByText("Game preparation failed. No report was generated.");
  expect(screen.queryByRole("button", { name: "Generate report" })).not.toBeInTheDocument();
});
it.each([false, true])("rejects a matching game without its IGDB binding (private=%s)", async privateAccess => {
  const bad = fixture(privateAccess).identity;
  bad.bound_streams = privateAccess ? ["wikidata"] : [];
  const requests = wire(Promise.resolve(json(bad)), privateAccess);
  mount();
  await select();
  await screen.findByText("Game preparation failed. No report was generated.");
  expect(screen.queryByText("Game identity verified")).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Generate report" })).not.toBeInTheDocument();
  expect(requests.some(r => r.path.includes("/research-reports/"))).toBe(false);
});
it("does not start artwork or enable generation after an unconfirmed identity challenge", async () => {
  const response = json(fixture(true).identity);
  response.headers.set("X-GML-Result-Challenge", "bad");
  const requests = wire(Promise.resolve(response), true);
  mount();
  await select();
  await screen.findByText(/Game details arrived, but the receipt is unconfirmed/);
  expect(screen.queryByRole("button", { name: "Generate report" })).not.toBeInTheDocument();
  expect(requests.filter(r => r.path.includes("/trial/")).map(r => r.path)).toEqual([
    "/api/v1/game-identities/trial/prepare"
  ]);
});
it("discards a late preparation after the search input changes", async () => {
  let complete!: (value: Response) => void;
  const pending = new Promise<Response>(resolve => { complete = resolve; });
  wire(pending);
  mount();
  await select();
  fireEvent.change(screen.getByRole("textbox", { name: "Game name" }), {
    target: { value: "Another game" }
  });
  await act(async () => complete(json(fixture().identity)));
  expect(document.getElementById("trial-preparation-heading")).toBeNull();
  expect(screen.queryByRole("button", { name: "Generate report" })).not.toBeInTheDocument();
});
