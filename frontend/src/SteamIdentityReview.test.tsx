import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, expect, it, vi } from "vitest";
import { SteamIdentityReview } from "./SteamIdentityReview";
import { JointSteamSupplementPanel } from "./JointSteamSupplementPanel";
import type { JointIdentity } from "./jointReport";
import type { NativeReview } from "./nativeSourceReview";
import { confirmedIdentityGuard, isNativeRecord, nativeReviewGuard } from "./nativeSourceReview";
import { jointFixture } from "./test/jointFixture";

const mocks = vi.hoisted(() => ({ workflow: {
  current: vi.fn(), canGenerate: vi.fn(), onInvalidation: vi.fn(),
  inspectNativeSource: vi.fn(), confirmNativeSource: vi.fn(),
} }));
vi.mock("./reportWorkflow", () => ({ useReportWorkflow: () => mocks.workflow }));
const identity: JointIdentity = {
  operation: "joint_game_identity_manifest",
  selection: { canonical_source: "Wikidata", canonical_source_id: "Q42", selected_title: "Clockwork Orchard", research_object_revision: 1 },
  requested_streams: ["wikidata", "steam_store", "steam_reviews"],
  bound_streams: ["wikidata"], binding_exclusions: [], private_access: true,
  verified_at: "2030-10-02T06:00:00Z", expires_at: "2030-10-03T06:00:00Z",
  fresh_source_requests: 1, report_generated: false, steam_candidate: null,
};
const review: NativeReview = {
  operation: "native_source_review", selection: identity.selection, conflict: null, report_generated: false,
  record: { provider: "steam_store", provider_id: "123456", title: "Clockwork Orchard",
    source_url: "https://store.steampowered.com/app/123456/", steam_app_id: 123456, game_type: "unknown" },
};
const reply = (data: unknown) => ({ data, warnings: [], errors: [] });
let invalidate: () => void;
beforeEach(() => {
  vi.resetAllMocks();
  mocks.workflow.current.mockReturnValue(true); mocks.workflow.canGenerate.mockReturnValue(true);
  mocks.workflow.onInvalidation.mockImplementation(fn => { invalidate = fn; return () => undefined; });
  mocks.workflow.inspectNativeSource.mockResolvedValue(reply(review));
});
function mount() {
  const confirmed = vi.fn(), busy = vi.fn();
  render(<SteamIdentityReview identity={identity} active locked={false} onBusy={busy} onConfirmed={confirmed} />);
  return { confirmed, busy };
}
async function inspect() {
  fireEvent.change(screen.getByRole("textbox", { name: "Steam AppID or store link" }), {
    target: { value: "https://store.steampowered.com/app/123456/Clockwork_Orchard/" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Verify Steam input" }));
  await screen.findByRole("heading", { name: "Confirm the source record" });
}
it("reads an exact link then requires an explicit relationship confirmation", async () => {
  const view = mount(); await inspect();
  expect(mocks.workflow.inspectNativeSource).toHaveBeenCalledWith(identity, "steam_store", "123456", expect.any(AbortSignal));
  await waitFor(() => expect(screen.getByRole("heading", { name: "Confirm the source record" })).toHaveFocus());
  const button = screen.getByRole("button", { name: "Confirm Steam relationship" });
  expect(button).toBeDisabled();
  expect(view.confirmed).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("checkbox"));
  const updated = { ...identity, selection: { ...identity.selection, research_object_revision: 2 } };
  mocks.workflow.confirmNativeSource.mockResolvedValue(reply(updated));
  fireEvent.click(button);
  await waitFor(() => expect(view.confirmed).toHaveBeenCalledWith(updated));
  expect(mocks.workflow.confirmNativeSource).toHaveBeenCalledWith(identity, review.record, expect.any(AbortSignal));
});
it("shows a known conflict without offering confirmation and restores focus on cancel", async () => {
  mocks.workflow.inspectNativeSource.mockResolvedValue(reply({ ...review, conflict: "steam_identity_conflict" }));
  const view = mount(); await inspect();
  expect(screen.getByRole("alert")).toHaveTextContent("Keep the current binding");
  expect(screen.queryByRole("checkbox")).not.toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Confirm Steam relationship" })).toBeDisabled();
  fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
  expect(screen.getByRole("button", { name: "Verify Steam input" })).toHaveFocus();
  expect(view.confirmed).not.toHaveBeenCalled();
});
it("does not inspect malformed links or accept a late result after session invalidation", async () => {
  const view = mount();
  const input = screen.getByRole("textbox", { name: "Steam AppID or store link" });
  fireEvent.change(input, { target: { value: "https://example.invalid/app/123456/" } });
  expect(screen.getByRole("button", { name: "Verify Steam input" })).toBeDisabled();
  expect(mocks.workflow.inspectNativeSource).not.toHaveBeenCalled();
  let finish!: (value: unknown) => void;
  mocks.workflow.inspectNativeSource.mockReturnValue(new Promise(resolve => { finish = resolve; }));
  fireEvent.change(input, { target: { value: "123456" } });
  fireEvent.click(screen.getByRole("button", { name: "Verify Steam input" }));
  const signal = mocks.workflow.inspectNativeSource.mock.calls[0][3] as AbortSignal;
  act(() => invalidate());
  expect(signal.aborted).toBe(true);
  await act(async () => finish(reply(review)));
  expect(screen.queryByRole("heading", { name: "Confirm the source record" })).not.toBeInTheDocument();
  expect(view.confirmed).not.toHaveBeenCalled();
});
it("keeps page-content instructions collapsed until the user opens them", () => {
  render(<JointSteamSupplementPanel identity={identity} active locked={false}
    previousReportId={null} onBusy={vi.fn()} onResult={vi.fn()} />);
  expect(screen.getByText(/You can skip the store-page supplement/)).not.toBeVisible();
  expect(screen.queryByRole("button", { name: "Find Steam candidates", hidden: true })).not.toBeInTheDocument();
  fireEvent.click(screen.getByText("Need help reading the Steam page?"));
  expect(screen.getByText(/You can skip the store-page supplement/)).toBeVisible();
});
it("acknowledges an already linked AppID without a request and still verifies another ID", async () => {
  const binding = jointFixture().descriptor.scope.bindings.find(row => row.stream === "steam_store")!;
  const linked: JointIdentity = { ...identity, steam_candidate: {
    title: "Undertale", source_url: "https://store.steampowered.com/app/391540/",
    binding: { ...binding, provider_id: "391540" },
  } };
  render(<SteamIdentityReview identity={linked} active locked={false} onBusy={vi.fn()} onConfirmed={vi.fn()} />);
  fireEvent.click(screen.getByText("Verify another Steam link"));
  const input = screen.getByRole("textbox", { name: "Steam AppID or store link" });
  fireEvent.change(input, { target: { value: "https://store.steampowered.com/app/391540/Undertale/" } });
  fireEvent.click(screen.getByRole("button", { name: "Verify Steam input" }));
  expect(screen.getByRole("status")).toHaveTextContent("already linked");
  expect(mocks.workflow.inspectNativeSource).not.toHaveBeenCalled();
  expect(mocks.workflow.confirmNativeSource).not.toHaveBeenCalled();
  fireEvent.change(input, { target: { value: "123456" } });
  expect(screen.queryByText(/already linked/)).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Verify Steam input" }));
  await screen.findByRole("heading", { name: "Confirm the source record" });
  expect(mocks.workflow.inspectNativeSource).toHaveBeenCalledWith(linked, "steam_store", "123456", expect.any(AbortSignal));
});
it("offers extension steps after actual access failure and hides them after collection", () => {
  const view = render(<JointSteamSupplementPanel identity={identity} active locked={false}
    previousReportId={null} onBusy={vi.fn()} onResult={vi.fn()} showSupplement />);
  expect(screen.getByText("Add page content through the extension")).toBeVisible();
  expect(screen.getByRole("button", { name: "Supplement Steam store page" })).toBeVisible();
  view.rerender(<JointSteamSupplementPanel identity={identity} active locked={false}
    previousReportId={null} onBusy={vi.fn()} onResult={vi.fn()} storeCollected />);
  expect(screen.queryByText("Add page content through the extension")).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Supplement Steam store page", hidden: true })).not.toBeInTheDocument();
});
it("validates exact Steam record responses for the selected game and requested ID", () => {
  expect(nativeReviewGuard(identity, "steam_store", "123456")(review)).toBe(true);
  expect(nativeReviewGuard(identity, "steam_store", "999")(review)).toBe(false);
  for (const update of [
    { source_url: "https://store.steampowered.com/app/999/" },
    { source_url: "https://store.steampowered.com.evil.invalid/app/123456/" },
    { steam_app_id: 999 }, { game_type: "base_game" },
  ]) {
    expect(isNativeRecord({ ...review.record, ...update })).toBe(false);
  }
});
it("accepts a confirmed revision only with the exact reviewed Steam identity", () => {
  const binding = jointFixture().descriptor.scope.bindings.find(row => row.stream === "steam_store")!;
  const updated: JointIdentity = {
    ...identity, selection: { ...identity.selection, research_object_revision: 2 },
    bound_streams: ["wikidata", "steam_store", "steam_reviews"],
    steam_candidate: { title: review.record.title, source_url: review.record.source_url,
      binding: { ...binding, provider_id: "123456", method: "author_confirmed_candidate",
        evidence_references: ["confirmed:wikidata:Q42/steam_store:123456"] } },
  };
  const guard = confirmedIdentityGuard(identity, review.record);
  expect(guard(updated)).toBe(true);
  expect(guard({ ...updated, steam_candidate: null })).toBe(false);
  expect(guard({ ...updated, steam_candidate: { ...updated.steam_candidate,
    binding: { ...updated.steam_candidate!.binding, provider_id: "999" } } })).toBe(false);
  expect(guard({ ...updated, selection: identity.selection })).toBe(false);
});
