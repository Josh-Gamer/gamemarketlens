import { fireEvent, render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { isJointReport, type JointReportExport } from "./jointReport";
import { jointSchema } from "./jointSchema";
import { SteamPurchaseOptions } from "./SteamPurchaseOptions";
import { InterfaceLanguageProvider } from "./i18n/InterfaceLanguage";
import { purchaseCatalogNote, purchaseOfferText, purchaseText } from "./presentation/steamPurchase";
import { selectedPurchase } from "./steamPurchaseSelection";
import { JointReaderClaim } from "./presentation/JointReaderClaim";
import { jointFactText } from "./JointEvidence";
import original from "./test/steam-purchase-report.json";

function report(): JointReportExport {
  const value: unknown = structuredClone(original);
  expect(jointSchema(value)).toBe(true);
  expect(isJointReport(value)).toBe(true);
  return value as JointReportExport;
}
it("accepts the backend projection with independent package and bundle identities", () => {
  const value = report();
  expect(value.steam_purchase!.catalog.offers.map(o => o.product)).toEqual([
    { kind: "sub", product_id: 900 }, { kind: "bundle", product_id: 700 }
  ]);
});
it.each([
  ["price drift", (v: JointReportExport) => { v.steam_purchase!.catalog.offers[1].price_minor = 1; }],
  ["wrong product", (v: JointReportExport) => { v.steam_purchase!.catalog.offers[1].product.kind = "sub"; }],
  ["unproved ownership", (v: JointReportExport) => { v.steam_purchase!.catalog.own_addon_app_ids = []; }],
  ["wrong base", (v: JointReportExport) => { v.steam_purchase!.catalog.base_app_id = 42; }],
  ["wrong timestamp", (v: JointReportExport) => { v.steam_purchase!.catalog.observed_at = "2026-10-04T00:00:00Z"; }],
  ["missing original", (v: JointReportExport) => { delete v.steam_purchase; }],
  ["duplicate product", (v: JointReportExport) => { v.steam_purchase!.catalog.offers[1].product = v.steam_purchase!.catalog.offers[0].product; }],
  ["raw text drift", (v: JointReportExport) => { v.steam_purchase!.about_text = "Different."; }]
] as const)("rejects %s on reopen", (_, mutate) => {
  const value = report(); mutate(value); expect(isJointReport(value)).toBe(false);
});
it.each(["en", "zh-CN", "zh-TW"] as const)("shows dated, distinct product prices in %s", language => {
  const value = report(), onInspect = vi.fn();
  render(<InterfaceLanguageProvider initialLanguage={language}>
    <SteamPurchaseOptions value={value} onInspect={onInspect} />
  </InterfaceLanguageProvider>);
  expect(screen.getByText("23.47 USD")).toBeInTheDocument();
  expect(screen.getByText("14.99 USD")).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Digital Deluxe Edition" })).toHaveAttribute("href",
    "https://store.steampowered.com/bundle/700/");
  expect(screen.getByText(purchaseCatalogNote(value.steam_purchase!.catalog, language))).toBeInTheDocument();
  expect(document.body.textContent).not.toContain(value.steam_purchase!.catalog.observed_at);
  const facts = value.report.structured_facts.filter(f => f.kind === "steam_offer");
  fireEvent.click(screen.getByRole("button", { name: new RegExp(facts[1].fact_id) }));
  expect(onInspect).toHaveBeenCalledWith(facts[1].fact_id);
});
it.each(["en", "zh-CN", "zh-TW"] as const)("keeps the selected product explicit when prices are absent in %s", language => {
  const value = report(), catalog = value.steam_purchase!.catalog;
  value.descriptor.scope.purchase_selection = selectedPurchase(catalog, catalog.offers[1].product)!;
  delete value.steam_purchase;
  render(<InterfaceLanguageProvider initialLanguage={language}>
    <SteamPurchaseOptions value={value} onInspect={vi.fn()} />
  </InterfaceLanguageProvider>);
  expect(screen.getByRole("heading", { name: purchaseText("selected", language) })).toBeInTheDocument();
  expect(screen.getByText(purchaseText("selection_price_missing", language))).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Digital Deluxe Edition" })).toHaveAttribute(
    "href", "https://store.steampowered.com/bundle/700/");
  expect(document.body.textContent).not.toContain("USD");
  expect(document.body.textContent).not.toContain(catalog.observed_at);
});

it("reads a purchase fact as human text, retaining its exact canonical JSON", () => {
  const value = report(), before = JSON.stringify(value);
  const fact = value.report.structured_facts.find(f => f.kind === "steam_offer")!;
  const claim = value.report.report_claims.find(c => c.fact_ids.includes(fact.fact_id))!;
  render(<JointReaderClaim value={value} claim={claim} />);
  expect(screen.getByText(purchaseOfferText(value.steam_purchase!.catalog.offers[0]))).toBeInTheDocument();
  expect(jointFactText(fact)).toContain("14.99 USD");
  expect(JSON.stringify(value)).toBe(before);
});
