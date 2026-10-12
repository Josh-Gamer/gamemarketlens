import type { PriceEvidence } from "./itadPriceSnapshot";
import { moneyLabel } from "./presentation/format";
import { ReportTime } from "./presentation/ReportTime";
import styles from "./ItadPriceEvidence.module.css";
import { UiElement, UiText } from "./i18n/InterfaceLanguage";

export function ItadPriceEvidence({ evidence }: { evidence: PriceEvidence }) {
  const { source, facts, claims } = evidence, snapshot = source.projection;
  return <UiElement as={"section"} textProps={["aria-label"]} aria-label="ITAD price evidence" className={styles.appendix}>
    <h3><UiText text={"ITAD price snapshot — "} /><UiText text={snapshot.coverage} /><UiText text={" coverage"} /></h3>
    <p>{source.attribution}<UiText text={". Based on the ITAD catalog mapping."} /></p>
    <p><UiText text={"Windows base game · US · Steam 61 / GOG 35 · vouchers=false. Supplier quotes are dated observations, not a checkout guarantee. A shared ITAD catalog mapping does not independently verify equivalent shop SKUs or editions."} /></p>
    <p><UiText text={"Retrieved UTC: "} /><ReportTime value={snapshot.retrieved_at} /><UiText text={". Reopening this report does not refresh prices."} /></p>
    <p><UiText text={"Currency is supplied with each quote. No currency conversion or price ranking. amountInt is separate evidence with unspecified scaling. Prices are displayed to two decimals; original supplier precision is retained in the JSON export."} /></p>
    <p><a href={snapshot.canonical_url} target="_blank" rel="noopener noreferrer"><UiText text={"ITAD catalog: "} />{snapshot.title}</a></p>
    <div className={styles.offers}>{facts.map((fact, i) => {
      const o = fact.observation;
      return <article key={fact.fact_id} className={styles.offer}>
        <h4>{o.shop.name} ({o.shop.id})</h4>
        {Date.parse(snapshot.retrieved_at) - Date.parse(o.timestamp) > 7 * 86400000 &&
          <p><UiText text={"Supplier timestamp is more than seven days before retrieval; quote freshness is not independently verified."} /></p>}
        <dl>
          <dt><UiText text={"Price"} /></dt><dd><UiText text={moneyLabel(o.price.amount, o.price.currency)} /></dd>
          <dt><UiText text={"Price amountInt"} /></dt><dd>{o.price.amountInt}</dd>
          <dt><UiText text={"Regular price"} /></dt><dd><UiText text={moneyLabel(o.regular.amount, o.regular.currency)} /></dd>
          <dt><UiText text={"Regular amountInt"} /></dt><dd>{o.regular.amountInt}</dd>
          <dt><UiText text={"Supplier discount"} /></dt><dd>{o.cut}%</dd>
          <dt><UiText text={"Supplier timestamp"} /></dt><dd><ReportTime value={o.timestamp} /></dd>
          <dt><UiText text={"Expiry"} /></dt><dd><ReportTime value={o.expiry} /></dd>
          <dt><UiText text={"Platforms"} /></dt><dd>{o.platforms.map((p) => p.name + " (" + p.id + ")").join(", ")}</dd>
          <dt><UiText text={"DRM"} /></dt><dd>{o.drm.map((p) => p.name + " (" + p.id + ")").join(", ") || "Unspecified"}</dd>
          <dt><UiText text={"Voucher condition"} /></dt><dd><UiText text={"None supplied"} /></dd>
        </dl>
        <a href={o.url} target="_blank" rel="noopener noreferrer">{o.url}</a>
        <details><summary><UiText text={"Price evidence references"} /></summary>
          <p><UiText text={"Object: "} />{source.research_object_id}<UiText text={" · Report: "} />{source.report_id}</p>
          <p><UiText text={"Source: "} />{source.source_id}<UiText text={" → Fact: "} />{fact.fact_id}<UiText text={" → Claim: "} />{claims[i].claim_id}</p>
          <p>{fact.locator.kind}: {fact.locator.pointer}</p>
          <p><UiText text={"Canonical projection SHA-256: "} />{source.projection_sha256}</p>
        </details>
      </article>;
    })}</div>
    {[61, 35].filter((shop) => !snapshot.offers.some((o) => o.shop.id === shop)).map((shop) =>
      <p key={shop}><UiText text={"Shop "} />{shop}<UiText text={": no valid observation."} /></p>)}
    {snapshot.omissions.map((item) => <p key={item.shop_id}><UiText text={"Excluded shop "} />{item.shop_id}: <UiText text={item.reason.replaceAll("_", " ")} />.
    </p>)}
  </UiElement>;
}
