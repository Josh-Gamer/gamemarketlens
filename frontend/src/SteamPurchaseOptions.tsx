import type { JointReportExport } from "./jointReport";
import { purchaseUrl } from "./steamPurchase";
import { purchaseCatalogNote, purchasePrice, purchaseSelectionText, purchaseText } from "./presentation/steamPurchase";
import { useInterfaceLanguage } from "./i18n/InterfaceLanguage";
import { FactCitations } from "./components/EvidenceExplorer";
import styles from "./JointReportResult.module.css";

/** Dated purchase observations, separate from the selected research identity. */
export function SteamPurchaseOptions({ value, onInspect }: {
  value: JointReportExport; onInspect: (id: string) => void;
}) {
  const { language: uiLanguage } = useInterfaceLanguage();
  const language = value.reader_language ?? value.presentation?.language ?? uiLanguage;
  const catalog = value.steam_purchase?.catalog;
  const selection = value.descriptor.scope.purchase_selection;
  if (!catalog && !selection) return null;
  return <section aria-label={purchaseText("catalog", language)} lang={language}>
    {selection && <div>
      <h4>{purchaseText("selected", language)}</h4>
      <p><a href={purchaseUrl(selection.product)} target="_blank" rel="noopener noreferrer">{selection.title}</a></p>
      <p>{purchaseSelectionText(selection, language)}</p>
      {!catalog && <p>{purchaseText("selection_price_missing", language)}</p>}
    </div>}
    {catalog && <><h4>{purchaseText("catalog", language)}</h4>
    <p>{purchaseCatalogNote(catalog, language)}</p></>}
    <div className={styles.metrics}>{catalog?.offers.map((offer, index) => {
      const fact = value.report.structured_facts.find(f =>
        f.kind === "steam_offer" && f.locator === "/purchase_options/offers/" + index)!;
      return <article className={styles.offer} key={offer.product.kind + ":" + offer.product.product_id}>
        <h5><a href={purchaseUrl(offer.product)} target="_blank" rel="noopener noreferrer">{offer.title}</a></h5>
        <p>{purchaseText(offer.product.kind, language)} {offer.product.product_id}</p>
        <p className={styles.price}>{purchasePrice(offer, language)}</p>
        <p>{purchaseText(offer.membership, language)}</p>
        <p>{purchaseText("members", language)}: {offer.included_app_ids.join(", ")}</p>
        <p>{purchaseText(offer.purchase_mode, language)}</p>
        <FactCitations facts={[fact]} onInspect={onInspect} />
      </article>;
    })}</div>
  </section>;
}
