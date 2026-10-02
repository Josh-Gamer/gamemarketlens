import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { JointSteamSupplementPanel } from "./JointSteamSupplementPanel";
import type { JointIdentity } from "./jointReport";
import { supplementSelection } from "./jointSteamSupplement";
import { jointFixture, jointRun } from "./test/jointFixture";

const mocks = vi.hoisted(() => ({
  workflow: { canGenerate: vi.fn(), current: vi.fn(), inFlight: vi.fn(), onInvalidation: vi.fn(),
    beginJointSteamSupplement: vi.fn(), cancelJointSteamSupplement: vi.fn(), runJointSteamSupplement: vi.fn() }
}));
vi.mock("./reportWorkflow", () => ({ useReportWorkflow: () => mocks.workflow }));
const value = jointFixture();
const identity: JointIdentity = {
  operation: "joint_game_identity_manifest", selection: { igdb_id: 1950,
    selected_title: value.report.research_object.title, research_object_revision: 1 },
  requested_streams: value.descriptor.scope.requested_streams,
  verified_at: "2026-09-24T06:00:00Z", expires_at: "2030-09-25T06:00:00Z",
  fresh_source_requests: 0, report_generated: false,
  steam_candidate: { title: value.report.research_object.title,
    source_url: "https://www.igdb.com/games/clockwork-orchard",
    binding: value.descriptor.scope.bindings.find(row => row.stream === "steam_store")! }
};
function pair(currentIdentity = identity) {
  return { operation: "joint_steam_supplement_pairing" as const, pairing_id: "A".repeat(22),
    pairing_token: "T".repeat(43), bridge_nonce: "B".repeat(22),
    capture_protocol: "steam_store_browser_parser_capsule_v1" as const,
    expires_at: new Date(Date.now() + 60000).toISOString(), research_object: supplementSelection(currentIdentity) };
}
const reply = (data: unknown) => ({ data, warnings: [], errors: [] });
const invalidations = new Set<() => void>();
const invalidate = () => invalidations.forEach(fn => fn());
beforeEach(() => {
  invalidations.clear();
  vi.resetAllMocks();
  mocks.workflow.canGenerate.mockReturnValue(true); mocks.workflow.current.mockReturnValue(true);
  mocks.workflow.inFlight.mockReturnValue(true);
  mocks.workflow.onInvalidation.mockImplementation(fn => { invalidations.add(fn); return () => invalidations.delete(fn); });
  mocks.workflow.beginJointSteamSupplement.mockImplementation(async () => reply(pair()));
  mocks.workflow.cancelJointSteamSupplement.mockResolvedValue(reply({ cancelled: true }));
});
afterEach(() => vi.useRealTimers());
function mount(currentIdentity = identity) {
  const result = vi.fn(), busy = vi.fn();
  const view = render(<JointSteamSupplementPanel identity={currentIdentity} active locked={false} previousReportId={null} onBusy={busy} onResult={result} onIdentityConfirmed={vi.fn()} />);
  fireEvent.click(screen.getByText("Add page content through the extension"));
  return { ...view, result, busy };
}
async function prepare() {
  expect(screen.queryByRole("button", { name: "Find Steam candidates", hidden: true })).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Supplement Steam store page" }));
  await screen.findByText("Waiting for your explicit Send. No model task is running.");
  await act(async () => undefined);
}
function receive(overrides: Record<string, unknown> = {}) {
  const message = { type: "gmi.steam-page-handoff.capture.v1", handoff_protocol: "gmi_steam_page_handoff_v1",
    capture_protocol: "steam_store_browser_parser_capsule_v1", pairing_id: "A".repeat(22),
    bridge_nonce: "B".repeat(22), steam_app_id: Number(identity.steam_candidate!.binding.provider_id),
    research_object_revision: 1, page_url: "https://store.steampowered.com/app/" + identity.steam_candidate!.binding.provider_id + "/",
    page_html: '<html lang="en"><head></head><body>synthetic public capsule</body></html>', ...overrides };
  fireEvent(window, new MessageEvent("message", { source: window, origin: window.location.origin, data: message }));
  return message;
}
it("opens without discovery, pairing, collection or generation and explains the optional extension", () => {
  mount();
  expect(screen.getByText(/skip the store-page supplement/)).toBeVisible();
  expect(screen.getByText(/does not guarantee access to Steam Store content/)).toBeVisible();
  expect(screen.getByRole("button", { name: "Supplement Steam store page" })).toBeEnabled();
  expect(mocks.workflow.beginJointSteamSupplement).not.toHaveBeenCalled();
  expect(mocks.workflow.runJointSteamSupplement).not.toHaveBeenCalled();
});
it("separates receipt from explicit generation and confirmed saving", async () => {
  const view = mount(); await prepare();
  const post = vi.spyOn(window, "postMessage").mockImplementation(() => undefined);
  const message = receive();
  expect(screen.getByText(/GameMarketLens received the page in this tab/)).toBeVisible();
  expect(mocks.workflow.runJointSteamSupplement).not.toHaveBeenCalled();
  expect(document.querySelector("#gmi-steam-page-handoff-marker")).toBeNull();
  expect(post).toHaveBeenCalledTimes(1);
  receive(); expect(post).toHaveBeenCalledTimes(1);
  let finish!: (data: unknown) => void;
  mocks.workflow.runJointSteamSupplement.mockReturnValue(new Promise(resolve => { finish = resolve; }));
  const generate = screen.getByRole("button", { name: "Generate new report with supplement" });
  fireEvent.click(generate);
  expect(screen.getByText(/Report generating/)).toBeVisible();
  expect(view.result).not.toHaveBeenCalled();
  expect(mocks.workflow.runJointSteamSupplement.mock.calls[0][2]).toEqual(message);
  await act(async () => finish({ ...reply(jointRun(value)), capture: { kind: "protected", value: { status: "saved" } } }));
  expect(screen.getByText(/Saved. A new report/)).toBeVisible(); expect(view.result).toHaveBeenCalledTimes(1);
  post.mockRestore();
});
it("does not call an unconfirmed publication saved, and does not retry", async () => {
  mount(); await prepare(); receive();
  mocks.workflow.runJointSteamSupplement.mockResolvedValue(reply(jointRun(value)));
  fireEvent.click(screen.getByRole("button", { name: "Generate new report with supplement" }));
  await screen.findByText(/No report was saved/);
  expect(screen.queryByText(/Saved. A new report/)).not.toBeInTheDocument();
  expect(mocks.workflow.runJointSteamSupplement).toHaveBeenCalledTimes(1);
});
it("reports a pairing failure without starting generation", async () => {
  mocks.workflow.beginJointSteamSupplement.mockResolvedValue({ data: null, warnings: [], errors: [{ message: "Pairing expired. Prepare a new supplement." }] });
  mount();
  const supplement = screen.getByRole("button", { name: "Supplement Steam store page" });
  fireEvent.click(supplement);
  await screen.findByText("Pairing expired. Prepare a new supplement.");
  expect(mocks.workflow.runJointSteamSupplement).not.toHaveBeenCalled();
});
it("clears a waiting pair on hard invalidation without replaying it", async () => {
  mount(); await prepare();
  expect(document.querySelector("#gmi-steam-page-handoff-marker")).not.toBeNull();
  act(() => invalidate());
  expect(document.querySelector("#gmi-steam-page-handoff-marker")).toBeNull();
  receive(); expect(screen.queryByText(/GameMarketLens received the page/)).not.toBeInTheDocument();
  expect(mocks.workflow.runJointSteamSupplement).not.toHaveBeenCalled();
});
it("cancels despite full report capacity and prevents changing identity while waiting", async () => {
  const view = mount(); await prepare();
  expect(view.busy).toHaveBeenLastCalledWith(true);
  fireEvent.click(screen.getByText("Review Steam identity"));
  fireEvent.click(screen.getByText("Verify another Steam link"));
  expect(screen.getByRole("textbox", { name: "Steam AppID or store link" })).toBeDisabled();
  mocks.workflow.canGenerate.mockReturnValue(false);
  fireEvent.click(screen.getByRole("button", { name: "Cancel supplement" }));
  await screen.findByText(/Supplement cancelled/);
  expect(mocks.workflow.cancelJointSteamSupplement).toHaveBeenCalledTimes(1);
  expect(document.querySelector("#gmi-steam-page-handoff-marker")).toBeNull();
  expect(mocks.workflow.runJointSteamSupplement).not.toHaveBeenCalled();
});
it("restores keyboard focus to the supplement action after cancellation", async () => {
  mount(); await prepare();
  fireEvent.click(screen.getByRole("button", { name: "Cancel supplement" }));
  await screen.findByText(/Supplement cancelled/);
  await waitFor(() => expect(screen.getByRole("button", { name: "Supplement Steam store page" })).toHaveFocus());
});
it.each([false, true])("expires the original pair without renewal, received=%s", async received => {
  vi.useFakeTimers();
  mount();
  await act(async () => fireEvent.click(screen.getByRole("button", { name: "Supplement Steam store page" })));
  expect(document.querySelector("#gmi-steam-page-handoff-marker")).not.toBeNull();
  if (received) receive();
  act(() => vi.advanceTimersByTime(60001));
  expect(screen.getByText(received ? /GameMarketLens received the page, but pairing expired/ : /Pairing expired. Explicitly prepare/)).toBeVisible();
  expect(document.querySelector("#gmi-steam-page-handoff-marker")).toBeNull();
  receive();
  expect(mocks.workflow.beginJointSteamSupplement).toHaveBeenCalledTimes(1);
  expect(mocks.workflow.runJointSteamSupplement).not.toHaveBeenCalled();
});
it("rejects a wrong page identity and leaves the pair ready for explicit recovery", async () => {
  mount(); await prepare();
  const post = vi.spyOn(window, "postMessage").mockImplementation(() => undefined);
  receive({ page_url: "https://store.steampowered.com/app/999/" });
  expect(screen.getByText(/Page identity does not match/)).toBeVisible();
  expect(post).not.toHaveBeenCalled();
  expect(document.querySelector("#gmi-steam-page-handoff-marker")).not.toBeNull();
  receive();
  expect(screen.getByText(/GameMarketLens received the page/)).toBeVisible();
  post.mockRestore();
});
it.each(["Wikidata", "Steam"] as const)("receives a %s pairing without requiring an IGDB identity", async source => {
  const native: JointIdentity = { ...identity, selection: { canonical_source: source,
    canonical_source_id: source === "Wikidata" ? "Q42" : "123456",
    selected_title: source === "Wikidata" ? "发条果园" : identity.selection.selected_title,
    research_object_revision: 1 } };
  mocks.workflow.beginJointSteamSupplement.mockResolvedValue(reply(pair(native)));
  mount(native); await prepare();
  expect(mocks.workflow.beginJointSteamSupplement.mock.calls[0][0]).toEqual(native);
  expect(supplementSelection(native)).not.toHaveProperty("igdb_id");
  receive({ steam_app_id: 999 });
  expect(screen.queryByText(/GameMarketLens received the page/)).not.toBeInTheDocument();
  receive();
  expect(screen.getByText(/GameMarketLens received the page/)).toBeVisible();
  expect(mocks.workflow.runJointSteamSupplement).not.toHaveBeenCalled();
  mocks.workflow.runJointSteamSupplement.mockResolvedValue(reply(null));
  fireEvent.click(screen.getByRole("button", { name: "Generate new report with supplement" }));
  await screen.findByText(/No report was saved/);
  expect(mocks.workflow.runJointSteamSupplement.mock.calls[0][0]).toEqual(native);
});
