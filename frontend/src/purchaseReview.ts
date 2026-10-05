import { exact, same } from "./jointSchema";
import { isJointSelection, selectionId, selectionSource, type JointSelection } from "./jointSelection";
import { isJointIdentity, type JointIdentity } from "./jointReport";
import type { SteamPurchaseCatalog, SteamPurchaseProduct } from "./steamPurchase";
import { purchaseCatalogValid, purchaseSelectionMatches, purchaseSelectionValid, selectedPurchase,
  type SteamPurchaseSelection } from "./steamPurchaseSelection";

export interface PurchaseReview {
  operation: "steam_purchase_review"; selection: JointSelection;
  catalog: SteamPurchaseCatalog; requested_product: SteamPurchaseProduct | null;
  reviewed: SteamPurchaseSelection | null; report_generated: false;
}
export function purchaseReviewGuard(identity: JointIdentity, product: SteamPurchaseProduct | null) {
  return (value: unknown): value is PurchaseReview => {
    if (!exact(value, ["operation", "selection", "catalog", "requested_product", "reviewed", "report_generated"]) ||
        value.operation !== "steam_purchase_review" || value.report_generated !== false ||
        !isJointSelection(value.selection) || !same(value.selection, identity.selection) ||
        !same(value.requested_product, product) || !purchaseCatalogValid(value.catalog) ||
        value.catalog.base_app_id !== Number(identity.steam_candidate?.binding.provider_id)) return false;
    const expected = product === null ? null : selectedPurchase(value.catalog, product);
    return same(value.reviewed, expected) && (value.reviewed === null ||
      purchaseSelectionValid(value.reviewed, value.catalog.base_app_id));
  };
}
export function confirmedPurchaseGuard(identity: JointIdentity, selected: SteamPurchaseSelection) {
  return (value: unknown): value is JointIdentity => isJointIdentity(value) && value.private_access === true &&
    selectionSource(value.selection) === selectionSource(identity.selection) &&
    selectionId(value.selection) === selectionId(identity.selection) &&
    value.selection.selected_title === identity.selection.selected_title &&
    value.selection.research_object_revision > identity.selection.research_object_revision &&
    same(value.requested_streams, identity.requested_streams) && same(value.bound_streams, identity.bound_streams) &&
    same(value.binding_exclusions, identity.binding_exclusions) && same(value.steam_edition, identity.steam_edition) &&
    same(value.edition_base, identity.edition_base) &&
    same(value.steam_candidate?.binding, identity.steam_candidate?.binding) &&
    value.purchase_selection != null &&
    value.purchase_selection.base_app_id === selected.base_app_id &&
    same(value.purchase_selection.product, selected.product) &&
    value.purchase_selection.title === selected.title &&
    same(value.purchase_selection.included_app_ids, selected.included_app_ids);
}
export function purchaseReviewChoice(review: PurchaseReview, product: SteamPurchaseProduct): SteamPurchaseSelection | null {
  const choice = selectedPurchase(review.catalog, product);
  return choice && purchaseSelectionMatches(choice, review.catalog) ? choice : null;
}
