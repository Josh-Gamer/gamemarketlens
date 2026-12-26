import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, expect, it, vi } from "vitest";
import { SteamPurchaseReview } from "./SteamPurchaseReview";
import { isJointIdentity, type JointIdentity } from "./jointReport";
import { InterfaceLanguageProvider } from "./i18n/InterfaceLanguage";
import { jointFixture } from "./test/jointFixture";
import original from "./test/steam-purchase-report.json";
import { purchaseReviewGuard, confirmedPurchaseGuard, type PurchaseReview } from "./purchaseReview";
import { purchaseCatalogValid, selectedPurchase, steamPurchaseFromInput } from "./steamPurchaseSelection";

const mocks = vi.hoisted(() => ({ workflow: {
  current: vi.fn(), onInvalidation: vi.fn(), inspectPurchase: vi.fn(), confirmPurchase: vi.fn()
} }));
vi.mock("./reportWorkflow", () => ({ useReportWorkflow: () => mocks.workflow }));
const report = jointFixture(original), catalog = report.steam_purchase!.catalog;
const binding = report.descriptor.scope.bindings.find(b => b.stream === "steam_store")!;
const identity: JointIdentity = {
  operation: "joint_game_identity_manifest",
  selection: { igdb_id: 123456, selected_title: "Clockwork Orchard", research_object_revision: 1 },
  requested_streams: ["steam_store"], bound_streams: ["igdb", "steam_store"], binding_exclusions: [], private_access: true,
  verified_at: "2030-10-02T06:00:00Z", expires_at: "2030-10-03T06:00:00Z",
  fresh_source_requests: 1, report_generated: false,
  steam_candidate: { title: "Clockwork Orchard", binding, source_url: "https://store.steampowered.com/app/123456/" }
};
const product = { kind: "bundle", product_id: 700 } as const;
const choice = selectedPurchase(catalog, product)!;
const review: PurchaseReview = { operation: "steam_purchase_review", selection: identity.selection,
  catalog, requested_product: null, reviewed: null, report_generated: false };
const confirmed: JointIdentity = { ...identity, selection: { ...identity.selection, research_object_revision: 2 }, purchase_selection: choice };
const reply = (data: unknown) => ({ data, errors: [], warnings: [] });
let invalidate: () => void;
beforeEach(() => {
  vi.resetAllMocks(); mocks.workflow.current.mockReturnValue(true);
  mocks.workflow.onInvalidation.mockImplementation(fn => { invalidate = fn; return () => undefined; });
  mocks.workflow.inspectPurchase.mockResolvedValue(reply(review));
  mocks.workflow.confirmPurchase.mockResolvedValue(reply(confirmed));
});
function mount(language: "en" | "zh-CN" | "zh-TW" = "en") {
  const onConfirmed = vi.fn(), onBusy = vi.fn();
  const view = render(<InterfaceLanguageProvider initialLanguage={language}>
    <SteamPurchaseReview identity={identity} active locked={false} onBusy={onBusy} onConfirmed={onConfirmed} />
  </InterfaceLanguageProvider>);
  fireEvent.click(view.container.querySelector("summary")!);
  return { onConfirmed, onBusy, rerender: view.rerender };
}
it.each(["app", "sub", "bundle"] as const)("preserves the typed %s product identity", kind => {
  expect(steamPurchaseFromInput("https://store.steampowered.com/" + kind + "/700/Deluxe/"))
    .toEqual({ kind, product_id: 700 });
});
it.each(["700", "http://store.steampowered.com/sub/700/", "https://example.invalid/sub/700/",
  "https://store.steampowered.com:443/sub/700/", "https://store.steampowered.com/app/4294967296/",
  "https://store.steampowered.com/sub/700/?x=1", "https://store.steampowered.com/sub/700/#fragment",
  "https://store.steampowered.com/sub/700/\n", "https://store.steampowered.com/sub/0/"])(
  "rejects an ambiguous or unsafe product input %s", input => expect(steamPurchaseFromInput(input)).toBeNull());
it("ties the inspected and confirmed product to the original game identity", () => {
  expect(isJointIdentity(identity)).toBe(true);
  expect(purchaseReviewGuard(identity, null)(review)).toBe(true);
  expect(confirmedPurchaseGuard(identity, choice)(confirmed)).toBe(true);
  expect(confirmedPurchaseGuard(identity, choice)({ ...confirmed, selection: { ...confirmed.selection, igdb_id: 999 } })).toBe(false);
  expect(purchaseReviewGuard(identity, product)({ ...review, requested_product: product, reviewed: choice })).toBe(true);
  expect(purchaseReviewGuard(identity, product)({ ...review, requested_product: product })).toBe(false);
  expect(purchaseReviewGuard(identity, null)({ ...review, catalog: { ...catalog, base_app_id: 42 } })).toBe(false);
});
it("rejects invented own-add-on membership and changed confirmed contents", () => {
  const bad = structuredClone(catalog); bad.own_addon_app_ids = [];
  expect(purchaseCatalogValid(bad)).toBe(false);
  expect(confirmedPurchaseGuard(identity, choice)({ ...confirmed,
    purchase_selection: { ...choice, included_app_ids: [123456] } })).toBe(false);
});
it("loads without generating, requires explicit confirmation, and preserves the typed bundle", async () => {
  const view = mount();
  expect(mocks.workflow.inspectPurchase).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", { name: "Load purchase options" }));
  const heading = await screen.findByRole("heading", { name: "Review purchase options" });
  await waitFor(() => expect(heading).toHaveFocus());
  expect(mocks.workflow.inspectPurchase).toHaveBeenCalledWith(identity, null, expect.any(AbortSignal));
  const offer = screen.getByRole("link", { name: "Digital Deluxe Edition" }).closest("article")!;
  fireEvent.click(within(offer).getByRole("button", { name: "Choose this purchase option" }));
  const submit = screen.getByRole("button", { name: "Confirm purchase option" });
  expect(submit).toBeDisabled(); expect(view.onConfirmed).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("checkbox")); fireEvent.click(submit); fireEvent.click(submit);
  await waitFor(() => expect(view.onConfirmed).toHaveBeenCalledWith(confirmed));
  expect(mocks.workflow.confirmPurchase).toHaveBeenCalledTimes(1);
  expect(mocks.workflow.confirmPurchase).toHaveBeenCalledWith(identity, choice, expect.any(AbortSignal));
  view.rerender(<InterfaceLanguageProvider initialLanguage="en">
    <SteamPurchaseReview identity={confirmed} active locked={false} onBusy={view.onBusy} onConfirmed={view.onConfirmed} />
  </InterfaceLanguageProvider>);
  await waitFor(() => expect(screen.getByRole("heading", { name: "Purchase option selected for this research" })).toHaveFocus());
});
it("keeps missing products unconfirmed and restores focus when review closes", async () => {
  mocks.workflow.inspectPurchase.mockResolvedValue(reply({ ...review, requested_product: { kind: "sub", product_id: 999 } }));
  const view = mount();
  fireEvent.change(screen.getByRole("textbox"), { target: { value: "https://store.steampowered.com/sub/999/" } });
  fireEvent.click(screen.getByRole("button", { name: "Verify product link" }));
  await screen.findByText(/The linked product is absent/);
  expect(screen.getByRole("button", { name: "Confirm purchase option" })).toBeDisabled();
  expect(view.onConfirmed).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", { name: "Close purchase review" }));
  expect(screen.getByRole("button", { name: "Load purchase options" })).toHaveFocus();
});
it("cannot confirm an unrelated bundle and discards a late reply after logout", async () => {
  const changed = structuredClone(review); changed.catalog.offers[1].membership = "unverified";
  mocks.workflow.inspectPurchase.mockResolvedValue(reply(changed));
  const view = mount(); fireEvent.click(screen.getByRole("button", { name: "Load purchase options" }));
  const offer = (await screen.findByRole("link", { name: "Digital Deluxe Edition" })).closest("article")!;
  expect(within(offer).getByRole("button")).toBeDisabled();
  fireEvent.click(screen.getByRole("button", { name: "Close purchase review" }));
  let finish!: (v: unknown) => void;
  mocks.workflow.inspectPurchase.mockReturnValue(new Promise(resolve => { finish = resolve; }));
  fireEvent.click(screen.getByRole("button", { name: "Load purchase options" }));
  const signal = mocks.workflow.inspectPurchase.mock.calls[1][2] as AbortSignal;
  act(() => invalidate()); expect(signal.aborted).toBe(true);
  await act(async () => finish(reply(review)));
  expect(screen.queryByRole("heading", { name: "Review purchase options" })).not.toBeInTheDocument();
  expect(view.onConfirmed).not.toHaveBeenCalled();
});
it.each([["zh-CN", "读取购买选项", "核验购买选项"], ["zh-TW", "讀取購買選項", "核驗購買選項"]] as const)(
  "shows the %s purchase review", async (language, load, heading) => {
    mount(language); fireEvent.click(screen.getByRole("button", { name: load }));
    expect(await screen.findByRole("heading", { name: heading })).toBeInTheDocument();
    expect(screen.getByText(/23.47 USD/)).toBeInTheDocument();
  });
