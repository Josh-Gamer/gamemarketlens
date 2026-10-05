/** Separate Steam purchase products and their immutable report originals. */
import type { JointFact, JointReportExport } from "./jointReport";
import { same } from "./jointSchema";
import { purchaseCatalogValid, purchaseSelectionMatches, purchaseSelectionValid } from "./steamPurchaseSelection";

export interface SteamPurchaseProduct { kind: "app" | "sub" | "bundle"; product_id: number }
export interface SteamPurchaseOffer {
  product: SteamPurchaseProduct; title: string; included_app_ids: number[];
  membership: "base_only" | "base_and_own_addons" | "unverified";
  price_minor: number | null; currency: string | null;
  price_status: "observed" | "unavailable";
  purchase_mode: "standard" | "complete_set" | "must_buy_set" | "unknown";
}
export interface SteamPurchaseCatalog {
  schema_version: "steam_purchase_catalog_v1"; base_app_id: number; observed_at: string;
  country: string | null; own_addon_app_ids: number[]; offers: SteamPurchaseOffer[];
  omitted_offers: number; status: "available" | "unavailable" | "structure_changed";
}
export interface SteamPurchaseEvidence {
  catalog: SteamPurchaseCatalog; validated_title: string; canonical_source_url: string;
  observed_language: string; short_description: string; about_text: string;
  text_limits: {
    field: "short_description" | "about_text"; available_scalars: number;
    represented_scalars: number; available_bytes: number; represented_bytes: number;
    maximum_scalars: 500 | 3500; maximum_bytes: 2000 | 14000;
  }[];
}
export function purchaseUrl(product: SteamPurchaseProduct): string {
  return `https://store.steampowered.com/${product.kind}/${product.product_id}/`;
}
export function purchaseOwner(value: JointReportExport, fact: JointFact): SteamPurchaseOffer | null {
  if (fact.kind !== "steam_offer" || fact.stream !== "steam_store") return null;
  return value.steam_purchase?.catalog.offers.find((_, i) =>
    fact.locator === "/purchase_options/offers/" + i) ?? null;
}
const ordered = (ids: number[]) => ids.every((id, i) => i === 0 || ids[i - 1] < id);

/** Generated schema is checked first; cross-field ownership is checked here. */
export function purchaseEvidenceValid(value: JointReportExport): boolean {
  const original = value.steam_purchase, scope = value.descriptor.scope;
  const choice = scope.purchase_selection;
  const binding = scope.bindings.find(b => b.stream === "steam_store");
  if (choice != null && (!scope.requested_streams.includes("steam_store") ||
      !purchaseSelectionValid(choice, Number(binding?.provider_id)))) return false;
  const facts = value.report.structured_facts.filter(f => f.kind === "steam_offer");
  if (original == null) return facts.length === 0;
  if (value.descriptor.steam_supplement != null) return false;
  const p = original.catalog;
  if (!purchaseCatalogValid(p) || choice != null && !purchaseSelectionMatches(choice, p)) return false;
  const source = value.report.source_records.find(s => s.stream === "steam_store");
  if (!source || !binding || source.provider_source_id !== String(p.base_app_id) ||
      source.canonical_url !== original.canonical_source_url || source.retrieved_at !== p.observed_at ||
      !new RegExp("^https://store\\.steampowered\\.com/app/" + p.base_app_id +
        "(?:/[A-Za-z0-9_-]+)?/?$").test(original.canonical_source_url) ||
      original.observed_language.split("-")[0].toLowerCase() !== "en" ||
      !ordered(p.own_addon_app_ids) || p.own_addon_app_ids.includes(p.base_app_id) ||
      (p.status === "available") !== (p.offers.length > 0) || facts.length !== p.offers.length) return false;
  const title = value.descriptor.scope.steam_edition?.title ??
    binding.selected_title ?? value.report.research_object.title;
  const titles = [title, ...(value.descriptor.scope.steam_edition ? [] : binding.verified_title_aliases ?? [])];
  if (!titles.some(t => t.toLowerCase() === original.validated_title.toLowerCase()) ||
      original.validated_title.trim() !== original.validated_title ||
      /[\u0000-\u001f\u007f]/.test(original.validated_title)) return false;
  const limited = new Set<string>();
  for (const event of original.text_limits) {
    const represented = original[event.field], ceiling = event.field === "short_description" ? 500 : 3500;
    if (limited.has(event.field) || event.maximum_scalars !== ceiling || event.maximum_bytes !== ceiling * 4 ||
        event.represented_scalars !== Array.from(represented).length ||
        event.represented_bytes !== new TextEncoder().encode(represented).length ||
        event.available_scalars < event.represented_scalars || event.available_bytes < event.represented_bytes ||
        event.available_scalars <= event.maximum_scalars && event.available_bytes <= event.maximum_bytes) return false;
    limited.add(event.field);
  }
  const products = new Set<string>();
  for (const [index, offer] of p.offers.entries()) {
    const key = offer.product.kind + ":" + offer.product.product_id;
    const hasPrice = offer.price_minor !== null && offer.currency !== null;
    if (products.has(key) || !ordered(offer.included_app_ids) ||
        !offer.included_app_ids.includes(p.base_app_id) || offer.title.trim() !== offer.title ||
        /[\u0000-\u001f\u007f]/.test(offer.title) ||
        (offer.price_status === "observed") !== hasPrice ||
        (offer.price_status === "unavailable" && (offer.price_minor !== null || offer.currency !== null)) ||
        (offer.product.kind !== "bundle" && !["standard", "unknown"].includes(offer.purchase_mode)) ||
        (offer.product.kind === "app" && !same(offer.included_app_ids, [offer.product.product_id])) ||
        (offer.membership === "base_only" && !same(offer.included_app_ids, [p.base_app_id])) ||
        (offer.membership === "base_and_own_addons" && (offer.included_app_ids.length < 2 ||
          !offer.included_app_ids.every(id => id === p.base_app_id || p.own_addon_app_ids.includes(id))))) return false;
    products.add(key);
    const fact = facts[index];
    if (fact.source_id !== source.source_id || fact.stream !== "steam_store" ||
        fact.section_id !== "pricing_and_promotions" || fact.language !== null || fact.polarity !== null ||
        fact.locator !== "/purchase_options/offers/" + index) return false;
    try { if (!same(JSON.parse(fact.statement), offer)) return false; } catch { return false; }
  }
  const texts = value.report.structured_facts.filter(f => f.stream === "steam_store" && f.kind === "store_text");
  return same(texts.map(f => f.locator), ["/short_description", "/about_text"]) &&
    texts.every(f => f.source_id === source.source_id &&
      f.statement === (f.locator === "/short_description" ? original.short_description : original.about_text));
}
