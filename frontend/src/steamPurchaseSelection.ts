/** Closed purchase identities; never replace the bound game's AppID. */
import { same, steamPurchaseSchema } from "./jointSchema";
import type { SteamPurchaseCatalog, SteamPurchaseProduct } from "./steamPurchase";

export interface SteamPurchaseSelection {
  base_app_id: number; product: SteamPurchaseProduct; title: string;
  included_app_ids: number[]; own_addon_app_ids: number[]; verified_at: string;
  relationship: "author_selected_purchase_option";
}
const ordered = (ids: number[]) => ids.every((id, i) => i === 0 || ids[i - 1] < id);
const safeTitle = (title: string) => title.trim() === title && !/[\u0000-\u001f\u007f]/.test(title);

export function steamPurchaseFromInput(input: string): SteamPurchaseProduct | null {
  // Require an explicit product kind: a bare number cannot distinguish app/sub/bundle.
  if (input.length > 500 || /[\s\\\u0000-\u001f\u007f]/.test(input)) return null;
  const match = /^https:\/\/store\.steampowered\.com\/(app|sub|bundle)\/([1-9][0-9]{0,9})(?:\/[A-Za-z0-9_-]+)?\/?$/.exec(input);
  if (!match || Number(match[2]) > 4294967295) return null;
  return { kind: match[1] as SteamPurchaseProduct["kind"], product_id: Number(match[2]) };
}
export function purchaseCatalogValid(value: unknown): value is SteamPurchaseCatalog {
  if (!steamPurchaseSchema(value, "SteamPurchaseCatalog")) return false;
  const p = value as SteamPurchaseCatalog;
  if (!ordered(p.own_addon_app_ids) || p.own_addon_app_ids.includes(p.base_app_id) ||
      (p.status === "available") !== (p.offers.length > 0)) return false;
  const products = new Set<string>();
  return p.offers.every(o => {
    const key = o.product.kind + ":" + o.product.product_id;
    const hasPrice = o.price_minor !== null && o.currency !== null;
    if (products.has(key) || !safeTitle(o.title) || !ordered(o.included_app_ids) ||
        !o.included_app_ids.includes(p.base_app_id) ||
        (o.price_status === "observed") !== hasPrice ||
        (o.price_status === "unavailable" && (o.price_minor !== null || o.currency !== null)) ||
        (o.product.kind !== "bundle" && !["standard", "unknown"].includes(o.purchase_mode)) ||
        (o.product.kind === "app" && !same(o.included_app_ids, [o.product.product_id])) ||
        (o.membership === "base_only" && !same(o.included_app_ids, [p.base_app_id])) ||
        (o.membership === "base_and_own_addons" && (o.included_app_ids.length < 2 ||
          !o.included_app_ids.every(id => id === p.base_app_id || p.own_addon_app_ids.includes(id))))) return false;
    products.add(key);
    return true;
  });
}
export function purchaseSelectionValid(value: unknown, baseAppId: number): value is SteamPurchaseSelection {
  if (!steamPurchaseSchema(value, "SteamPurchaseSelection")) return false;
  const s = value as SteamPurchaseSelection;
  return s.base_app_id === baseAppId && purchaseCatalogValid({
    schema_version: "steam_purchase_catalog_v1", base_app_id: s.base_app_id,
    observed_at: s.verified_at, country: null, own_addon_app_ids: s.own_addon_app_ids,
    omitted_offers: 0, status: "available", offers: [{
      product: s.product, title: s.title, included_app_ids: s.included_app_ids,
      membership: same(s.included_app_ids, [s.base_app_id]) ? "base_only" : "base_and_own_addons",
      price_minor: null, currency: null, price_status: "unavailable", purchase_mode: "unknown"
    }]
  });
}
export function selectedPurchase(catalog: SteamPurchaseCatalog, product: SteamPurchaseProduct): SteamPurchaseSelection | null {
  const offer = catalog.offers.find(o => same(o.product, product));
  if (!offer || offer.membership === "unverified") return null;
  return { base_app_id: catalog.base_app_id, product, title: offer.title,
    included_app_ids: offer.included_app_ids, own_addon_app_ids: catalog.own_addon_app_ids,
    verified_at: catalog.observed_at, relationship: "author_selected_purchase_option" };
}
export function purchaseSelectionMatches(s: SteamPurchaseSelection, catalog: SteamPurchaseCatalog): boolean {
  const current = selectedPurchase(catalog, s.product);
  return current !== null && current.base_app_id === s.base_app_id &&
    current.title === s.title && same(current.included_app_ids, s.included_app_ids);
}
