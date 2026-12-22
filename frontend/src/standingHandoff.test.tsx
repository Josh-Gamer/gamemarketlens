/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { webcrypto } from "node:crypto";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { AccountSession } from "./accountSession";
import { BffTransport } from "./bffTransport";
import ProfileReview from "./ProfileReview";
import { createReportWorkflow } from "./reportWorkflow";
import { confirmDelivery, nameReceipt, profileReceipt } from "./standingDelivery";
import { createGameIdentityMatchResolveData } from "./test/gameIdentityMatchFixture";

const challenge = "a".repeat(64);
const ack = { action: "confirm_delivery", challenge };
const search = "/api/v1/game-identities/matches/resolve";
const prepare = "/api/v1/game-identities/trial/prepare";
const request = { game_name: "Synthetic Lantern", language: "en-US" };
const trial = () => ({
  operation: "trial_game_search", matches: createGameIdentityMatchResolveData(),
  ends_at: null, canonical_sources: ["IGDB", "Wikidata"]
});
const profile = {
  action: "review_profile", igdb_id: 101, title: request.game_name, game_status: null, game_type: "Main Game",
  has_past_windows_full_release_row: false, windows_dates: [1609459200], has_parent_or_version: false,
  requests: 4, truncated: false, release_assessment: {
    version: "windows-release-v1", verdict: "supported", source: "official", kind: "Main Game", overall: null,
    checked: 1, retained: 1, windows_full: 0, conflicts: 0, coverage: "complete"
  }
};
const csrf = "c1.test." + "z".repeat(43);
const accounts: AccountSession[] = [];
beforeEach(() => { vi.stubGlobal("crypto", webcrypto); });
afterEach(() => {
  cleanup();
  accounts.splice(0).forEach(account => account.dispose());
  vi.unstubAllGlobals();
});

function json(data: unknown, pin?: string, warnings: unknown[] = []) {
  const headers = new Headers({ "Content-Type": "application/json" });
  if (pin !== undefined) headers.set("X-GML-Result-Challenge", pin);
  return new Response(JSON.stringify({ data, errors: [], warnings }), { headers });
}

async function setup(first: () => Response, confirm: (init: RequestInit) => Response | Promise<Response> = () => json(ack)) {
  const calls: { path: string; init: RequestInit }[] = [];
  const date = (offset: number) => new Date(Date.now() + offset).toISOString();
  const session = { session_id: "00000000-0000-0000-0000-000000000002",
    created_at: date(-1000), last_seen_at: date(0), idle_expires_at: date(1800000), absolute_expires_at: date(14400000) };
  vi.stubGlobal("fetch", async (path: string, init: RequestInit) => {
    if (path === "/api/v1/session") return json({ authenticated: true, csrf_token: csrf, session });
    calls.push({ path, init });
    return calls.length === 1 ? first() : confirm(init);
  });
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: location.origin }));
  accounts.push(account);
  await account.check();
  return { account, calls, workflow: createReportWorkflow(account) };
}

it("acknowledges validated private search once with only the challenge and locally computed digest", async () => {
  const data = trial();
  const { calls, workflow } = await setup(() => json(data, challenge));
  const reply = await workflow.resolveGameIdentityMatches(request);
  expect(reply).toEqual({ data, warnings: [], errors: [] });
  expect(calls.map(c => c.path)).toEqual([search, prepare]);
  const { init } = calls[1];
  expect(init).toMatchObject({ method: "POST", credentials: "same-origin", cache: "no-store", redirect: "error" });
  expect(new Headers(init.headers).get("X-GMI-CSRF")).toBe(csrf);
  expect(JSON.parse(String(init.body))).toEqual({ ...ack, receipt: await nameReceipt(challenge, data.matches, request) });
});

it("preserves old paths and does not confirm unrelated, malformed or degraded results", async () => {
  const fallback = trial();
  const records = fallback.matches;
  records.provider_records.pop();
  Object.assign(records.provider_statuses[1], { status: "failed", record_count: 0, error_category: "identity_timeout" });
  Object.assign(records.matches[0], { match_classification: "single_source",
    member_record_ids: [records.provider_records[0].record_id], match_reason_codes: [], match_explanations: [] });
  Object.assign(records.matches[0].capabilities, { source_coverage_available: ["wikidata"],
    runtime_report_reason_code: "current_wikidata_profile_report_on_primary_route",
    runtime_report_explanation: "The exact-QID Wikidata profile report is available after explicit Wikidata-only selection on the primary Research a game route." });
  for (const [data, pin] of [
    [trial(), undefined], [trial().matches, challenge], [trial(), "bad"], [trial(), "0".repeat(64)], [fallback, challenge]
  ] as const) {
    const { workflow, calls } = await setup(() => json(data, pin));
    const result = await workflow.resolveGameIdentityMatches(request);
    expect(result.data).toEqual(data);
    if (pin === undefined) expect(result.warnings).toEqual([]);
    expect(calls.map(c => c.path)).toEqual([search]);
  }
});

it.each(["mismatch", "extra", "warning", "lost", "denied"])(
  "keeps the search and current login without replay after %s", async fault => {
    const data = trial();
    const { account, calls, workflow } = await setup(() => json(data, challenge), init => {
      if (fault === "lost") throw new Error("Synthetic disconnect");
      if (fault === "denied") return new Response(JSON.stringify({ data: null, warnings: [],
        errors: [{ code: "forbidden", message: "The research request was not authorized." }] }), {
        status: 403, headers: { "Content-Type": "application/json", "X-GML-Error-Class": "precondition",
          "X-GML-Request-ID": new Headers(init.headers).get("X-GML-Request-ID")! }
      });
      if (fault === "warning") return json(ack, undefined, [
        { code: "identity_partial", message: "The result contains partial provider identity coverage." }
      ]);
      return json(fault === "extra" ? { ...ack, other: 1 } : { ...ack, challenge: "b".repeat(64) });
    });
    const result = await workflow.resolveGameIdentityMatches(request);
    expect(result.data).toEqual(data);
    expect(result.warnings[0].message).toContain("Do not repeat");
    expect(account.snapshot().status).toBe("authenticated");
    expect(calls.map(c => c.path)).toEqual([search, prepare]);
  }
);

it("deduplicates concurrent confirmations even if the first response cannot be verified", async () => {
  const { account, calls } = await setup(() => json({ ...ack, challenge: "b".repeat(64) }));
  const permit = account.lease(), signal = new AbortController().signal;
  const confirm = () => confirmDelivery(account, permit, signal, challenge, { lane: "name", data: trial().matches, request });
  expect(await Promise.all([confirm(), confirm()])).toEqual([false, false]);
  expect(calls.map(c => c.path)).toEqual([prepare]);
});

it.each(["abort", "invalidate"])("stops before the confirmation write on %s during hashing", async fault => {
  const { account, calls, workflow } = await setup(() => json(trial(), challenge));
  const controller = new AbortController();
  vi.stubGlobal("crypto", {
    randomUUID: () => webcrypto.randomUUID(),
    subtle: { digest: async () => {
      if (fault === "abort") controller.abort();
      else account.invalidate();
      return new Uint8Array(32).fill(1).buffer;
    } }
  });
  await expect(workflow.resolveGameIdentityMatches(request, controller.signal)).rejects.toMatchObject({ name: "AbortError" });
  expect(calls.map(c => c.path)).toEqual([search]);
});

it("discards a late confirmation after a session change and never repeats it", async () => {
  const { account, calls, workflow } = await setup(() => json(trial(), challenge), () => {
    account.invalidate();
    return json(ack);
  });
  await expect(workflow.resolveGameIdentityMatches(request)).rejects.toMatchObject({ name: "AbortError" });
  expect(calls.map(c => c.path)).toEqual([search, prepare]);
});

it.each([true, false])("confirms the actual supplemented profile once, acknowledgement matches %s", async matched => {
  const { account, calls } = await setup(() => json(profile, challenge),
    () => json(matched ? ack : { ...ack, action: "review_profile" }));
  render(<ProfileReview account={account} />);
  const [name, id] = screen.getAllByRole("textbox");
  fireEvent.change(name, { target: { value: profile.title } });
  fireEvent.change(id, { target: { value: "101" } });
  const button = screen.getByRole("button");
  fireEvent.click(button);
  fireEvent.click(button);
  expect(await screen.findByText("2021-01-01")).toBeVisible();
  expect(screen.getByRole("status")).toHaveTextContent(matched ? "Profile received." : "Do not resubmit.");
  expect(screen.getByRole("button", { name: "Check another game" })).toHaveProperty("disabled", !matched);
  expect(calls.map(c => c.path)).toEqual([prepare, prepare]);
  expect(JSON.parse(String(calls[1].init.body))).toEqual({
    ...ack, receipt: await profileReceipt(challenge, profile, profile.igdb_id, profile.title)
  });
});
