import type { PriceEvidence } from "./itadPriceSnapshot";
import styles from "./ItadPriceEvidence.module.css";

export function ItadPriceEvidence({ evidence }: { evidence: PriceEvidence }) {
  const { source, facts, claims } = evidence, snapshot = source.projection;
  return <section aria-label="ITAD price evidence" className={styles.appendix}>
    <h3>ITAD price snapshot — {snapshot.coverage} coverage</h3>
    <p>{source.attribution}. 依据 ITAD 目录映射。</p>
    <p>Windows base game · US · Steam 61 / GOG 35 · vouchers=false.
      Supplier quotes are dated observations, not a checkout guarantee.
      A shared ITAD catalog mapping does not independently verify equivalent shop SKUs or editions.</p>
    <p>Retrieved UTC: <time dateTime={snapshot.retrieved_at}>{snapshot.retrieved_at}</time>.
      Reopening this report does not refresh prices.</p>
    <p>Currency is supplied with each quote. No currency conversion or price ranking.
      amountInt is separate evidence with unspecified scaling. Prices retain the supplier precision.</p>
    <p><a href={snapshot.canonical_url} target="_blank" rel="noopener noreferrer">ITAD catalog: {snapshot.title}</a></p>
    <div className={styles.offers}>{facts.map((fact, i) => {
      const o = fact.observation;
      return <article key={fact.fact_id} className={styles.offer}>
        <h4>{o.shop.name} ({o.shop.id})</h4>
        {Date.parse(snapshot.retrieved_at) - Date.parse(o.timestamp) > 7 * 86400000 &&
          <p>Supplier timestamp is more than seven days before retrieval; quote freshness is not independently verified.</p>}
        <dl>
          <dt>Price</dt><dd>{o.price.amount} {o.price.currency}</dd>
          <dt>Price amountInt</dt><dd>{o.price.amountInt}</dd>
          <dt>Regular price</dt><dd>{o.regular.amount} {o.regular.currency}</dd>
          <dt>Regular amountInt</dt><dd>{o.regular.amountInt}</dd>
          <dt>Supplier discount</dt><dd>{o.cut}%</dd>
          <dt>Supplier timestamp</dt><dd><time dateTime={o.timestamp}>{o.timestamp}</time></dd>
          <dt>Expiry</dt><dd>{o.expiry ?? "Unknown"}</dd>
          <dt>Platforms</dt><dd>{o.platforms.map((p) => p.name + " (" + p.id + ")").join(", ")}</dd>
          <dt>DRM</dt><dd>{o.drm.map((p) => p.name + " (" + p.id + ")").join(", ") || "Unspecified"}</dd>
          <dt>Voucher condition</dt><dd>None supplied</dd>
        </dl>
        <a href={o.url} target="_blank" rel="noopener noreferrer">{o.url}</a>
        <details><summary>Price evidence references</summary>
          <p>Object: {source.research_object_id} · Report: {source.report_id}</p>
          <p>Source: {source.source_id} → Fact: {fact.fact_id} → Claim: {claims[i].claim_id}</p>
          <p>{fact.locator.kind}: {fact.locator.pointer}</p>
          <p>Canonical projection SHA-256: {source.projection_sha256}</p>
        </details>
      </article>;
    })}</div>
    {[61, 35].filter((shop) => !snapshot.offers.some((o) => o.shop.id === shop)).map((shop) =>
      <p key={shop}>Shop {shop}: no valid observation.</p>)}
    {snapshot.omissions.map((item) => <p key={item.shop_id}>
      Excluded shop {item.shop_id}: {item.reason.replaceAll("_", " ")}.
    </p>)}
  </section>;
}
