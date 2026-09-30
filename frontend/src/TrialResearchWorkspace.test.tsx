/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { AccountSession } from "./accountSession";
import { AccountSessionBoundary } from "./AccountSessionBoundary";
import { BffTransport } from "./bffTransport";
import { GameResearchWorkspace } from "./GameMatchTechnicalPreviewWorkspace";
import { JOINT_STREAMS, type JointIdentity } from "./jointReport";
import { createGameIdentityMatchResolveData } from "./test/gameIdentityMatchFixture";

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
function mount() {
  const account = new AccountSession(new BffTransport({
    kind: "protected", origin: window.location.origin
  }));
  accounts.push(account);
  Object.defineProperty(HTMLElement.prototype, "scrollIntoView", {
    configurable: true, value: vi.fn()
  });
  render(<AccountSessionBoundary account={account}><GameResearchWorkspace active /></AccountSessionBoundary>);
}
function wire(prepared: Promise<Response>, privateAccess = false) {
  const data = fixture(privateAccess), requests: { path: string; body: unknown }[] = [];
  vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const path = String(input);
    requests.push({ path, body: init?.body ? JSON.parse(String(init.body)) : null });
    if (path === "/api/v1/session") return Promise.resolve(json(data.session));
    if (path === "/api/v1/reports") return Promise.resolve(json({ reports: [], retention: {
      policy: "per_user_five_explicit_delete", retention_limit: 5, secure_erase_guaranteed: false
    } }));
    if (path === "/api/v1/game-identities/matches/resolve") return Promise.resolve(json(data.search));
    expect(path).toBe("/api/v1/game-identities/trial/prepare");
    return prepared;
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
  expect(screen.queryByText(/Trial ends at/)).not.toBeInTheDocument();
  expect(screen.getByText("Identity verification valid until")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Generate report" })).toBeEnabled();
  expect(requests.some(r => r.path.includes("available-sources"))).toBe(false);
});
it("prepares ongoing private access without a trial cutoff", async () => {
  const requests = wire(Promise.resolve(json(fixture(true).identity)), true);
  mount();
  await select();
  await waitFor(() => expect(document.getElementById("trial-preparation-heading")).toHaveFocus());
  expect(screen.getByText("Game identity verified")).toBeVisible();
  expect(screen.getByRole("button", { name: "Generate report" })).toBeEnabled();
  expect(screen.getByText("Save up to five reports per account, kept until you delete them.")).toBeVisible();
  expect(screen.getByText("Identity verification valid until")).toBeInTheDocument();
  expect(screen.queryByText(/Trial ends at/)).not.toBeInTheDocument();
  expect(requests.filter(r => r.path.endsWith("/trial/prepare"))).toHaveLength(1);
});
it("rejects preparation of another game", async () => {
  const bad = fixture().identity;
  bad.selection.igdb_id = 202;
  wire(Promise.resolve(json(bad)));
  mount();
  await select();
  await screen.findByText("Game preparation failed. No report was generated.");
  expect(screen.queryByRole("button", { name: "Generate report" })).not.toBeInTheDocument();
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
