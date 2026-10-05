/** Application-owned labels; source product titles and exact saved prices stay intact. */
import type { InterfaceLanguage } from "../i18n/InterfaceLanguage";
import type { SteamPurchaseCatalog, SteamPurchaseOffer } from "../steamPurchase";
import type { SteamPurchaseSelection } from "../steamPurchaseSelection";
import copy from "./steamPurchaseCopy.json";

export function purchaseText(key: keyof typeof copy, language: InterfaceLanguage = "en"): string {
  return copy[key][{ en: 0, "zh-CN": 1, "zh-TW": 2 }[language]];
}
export function purchasePrice(offer: SteamPurchaseOffer, language: InterfaceLanguage = "en"): string {
  if (offer.price_minor === null || offer.currency === null) return purchaseText("unavailable", language);
  const whole = Math.floor(offer.price_minor / 100), fraction = String(offer.price_minor % 100).padStart(2, "0");
  return whole + "." + fraction + " " + offer.currency;
}
export function purchaseOfferText(offer: SteamPurchaseOffer, language: InterfaceLanguage = "en"): string {
  return offer.title + " — " + purchaseText(offer.product.kind, language) + " " +
    offer.product.product_id + ": " + purchasePrice(offer, language) + ". " +
    purchaseText(offer.membership, language) + ". " + purchaseText("members", language) + ": " +
    offer.included_app_ids.join(", ") + ". " + purchaseText(offer.purchase_mode, language) + ".";
}
export function purchaseSelectionText(selection: SteamPurchaseSelection, language: InterfaceLanguage = "en"): string {
  const verified = new Date(selection.verified_at).toISOString().slice(0, 16).replace("T", " ") + " UTC";
  return selection.title + " — " + purchaseText(selection.product.kind, language) + " " +
    selection.product.product_id + ". " + purchaseText("members", language) + ": " +
    selection.included_app_ids.join(", ") + ". " + purchaseText("verified", language) + ": " +
    verified + ". " + purchaseText("selection_note", language);
}

export function purchaseCatalogNote(catalog: SteamPurchaseCatalog, language: InterfaceLanguage = "en"): string {
  const observedAt = new Date(catalog.observed_at).toISOString().slice(0, 16).replace("T", " ") + " UTC";
  const parts = [
    purchaseText("observed", language) + ": " + observedAt + ". " +
      purchaseText("country", language) + ": " + (catalog.country ?? purchaseText("unknown", language)) + ".",
    purchaseText("scope", language)
  ];
  if (catalog.status !== "available") parts.push(purchaseText(
    catalog.status === "structure_changed" ? "structure_changed" : "no_offers", language));
  if (catalog.omitted_offers) parts.push(purchaseText("omitted", language) + ": " + catalog.omitted_offers + ".");
  return parts.join(" ");
}
