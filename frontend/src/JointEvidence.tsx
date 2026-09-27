import type { JointReportExport, JointOutcome, JointFact } from "./jointReport";
import type { CriticReview } from "./opencriticEvidence";
import type { PriceOffer } from "./itadPriceSnapshot";
import { moneyLabel, percentLabel, scoreLabel } from "./presentation/format";
import { sourceNames } from "./presentation/sourceNames";
import styles from "./JointReportResult.module.css";
import "./styles/source-coverage.css";

export function JointCoverage({ outcomes }: { outcomes: JointOutcome[] }) {
  return <section aria-label="Source coverage" className="gml-source-coverage">
    <div className="gml-source-coverage-heading"><h3>Source coverage</h3><p>Five provider groups · Six evidence streams</p></div>
    <ul className="gml-source-streams">{outcomes.map(outcome => <li key={outcome.stream} data-disposition={outcome.disposition}>
      <strong>{sourceNames[outcome.stream]}</strong><span>{!outcome.requested ? "Not requested" : outcome.disposition === "acquired" ? outcome.coverage + " evidence" : outcome.disposition}</span>
      {outcome.disposition !== "acquired" && outcome.requested && <small>{outcome.reason.replaceAll("_", " ")}</small>}
    </li>)}</ul>
    <details><summary>Source requests, responses and retained counts</summary>
    <p>Selection is not source authorization. Missing counts remain Unknown.</p>
    <div className={styles.tableScroll} role="region" aria-label="Source coverage details table" tabIndex={0}><table>
      <thead><tr><th>Stream</th><th>Requested</th><th>Outcome</th><th>Evidence</th><th>Reason</th><th>Requests / responses</th></tr></thead>
      <tbody>{outcomes.map((o) => <tr key={o.stream}>
        <th scope="row">{o.stream.replaceAll("_", " ")}</th><td>{o.requested ? "Yes" : "No"}</td>
        <td>{o.disposition}</td><td>{o.coverage ?? "None"}</td><td>{o.reason.replaceAll("_", " ")}</td>
        <td>{o.authorized_dispatch_count} / {o.observed_response_count}</td>
      </tr>)}</tbody>
    </table></div>
    <h4>Collection counts, times and limitations</h4>
      {outcomes.map((o) => <article key={o.stream}><h4>{o.stream.replaceAll("_", " ")}</h4>
        <p>Received: {o.received_count ?? "Unknown"} · Excluded: {o.excluded_count ?? "Unknown"} · Retained: {o.retained_count ?? "Unknown"}</p>
        <p>Attempted: {o.attempt_count} · Started: {o.started_at ?? "Not started"} · Ended: {o.ended_at ?? "Unknown"}</p>
        <p>Supplier observed: {o.supplier_observed_at ?? "Unknown"} · Supplier updated: {o.supplier_updated_at ?? "Unknown"}</p>
        <ul>{o.limitations.map((item, i) => <li key={i}>{item}</li>)}</ul>
      </article>)}
    </details>
  </section>;
}
export function jointFactText(fact: JointFact): string {
  if (fact.kind === "offer") {
    const offer = JSON.parse(fact.statement) as PriceOffer;
    return offer.shop.name + ": " + offer.price.amount + " " + offer.price.currency + "; observed " + offer.timestamp + ".";
  }
  if (fact.kind === "critic_entry") {
    const row = JSON.parse(fact.statement) as CriticReview;
    return row.outlet_name + ": “" + row.snippet + "”";
  }
  return fact.statement;
}
export function JointCritic({ value }: { value: JointReportExport }) {
  const e = value.critic_evidence;
  if (!e) return null;
  const p = e.projection;
  return <>
    <p>OpenCritic professional critics · mixed-platform aggregates. High/low are score order, not sentiment or player satisfaction.</p>
    <dl className={styles.metrics}>
      <div><dt>Top Critic Average</dt><dd>{scoreLabel(p.top_critic_average)}</dd></div>
      <div><dt>All numeric review average</dt><dd>{scoreLabel(p.all_numeric_review_average)}</dd></div>
      <div><dt>Critics recommend</dt><dd>{percentLabel(p.critics_recommend_percent)}</dd></div>
      <div><dt>All / Top Critic reviews</dt><dd>{p.all_review_count ?? "Unknown"} / {p.top_critic_review_count ?? "Unknown"}</dd></div>
    </dl>
    <p>Display values are rounded to one decimal. Numeric and recommendation denominators: unknown.</p>
    <details><summary>Exact stored metrics and source times</summary><dl>
      <dt>Top Critic Average</dt><dd>{p.top_critic_average ?? "Unknown"}</dd>
      <dt>All numeric review average</dt><dd>{p.all_numeric_review_average ?? "Unknown"}</dd>
      <dt>Critics recommend percent</dt><dd>{p.critics_recommend_percent ?? "Unknown"}</dd>
      <dt>Retrieved</dt><dd>{p.retrieved_at}</dd><dt>Supplier update</dt><dd>{p.provider_updated_at ?? "Unknown"}</dd>
    </dl></details>
    {(["high", "low"] as const).map((band) => <section key={band} aria-label={band + " score excerpts"}>
      <h4>{band === "high" ? "High" : "Low"} score excerpts</h4>
      {!e.selection[band].length && <p>No eligible excerpt retained for this band.</p>}
      {e.selection[band].map((id) => {
        const fact = value.report.structured_facts.find((f) => f.fact_id === id)!;
        const row = p.reviews[Number(fact.locator.split("/")[2])];
        return <blockquote key={id}>
          <p>{row.snippet}</p><cite><a href={row.external_url} target="_blank" rel="noopener noreferrer">{row.outlet_name}</a></cite>
          <p>Score: {row.original_numeric_score ?? "Unknown"} {row.score_format_short_name ?? row.score_format_name ?? ""};
            normalized: {scoreLabel(row.normalized_score)} · {row.published_date ?? "Date unknown"} · {row.platforms?.join(", ") ?? "Platforms unknown"}</p>
          <p>Fact: {id}</p>
        </blockquote>;
      })}
    </section>)}
    {e.selection.opinion && <p><strong>Agent opinion based only on the selected excerpts: </strong>{e.selection.opinion}</p>}
    {p.limitation && <p>{p.limitation}</p>}
  </>;
}
export function JointPrices({ value }: { value: JointReportExport }) {
  const p = value.pricing;
  if (!p) return null;
  return <>
    <p>ITAD catalog mapping · US · Windows base game · Steam 61 / GOG 35.
      Quotes preserve supplier precision and affiliate URLs. No currency conversion or price ranking.
      Catalog mapping does not independently verify equivalent shop SKUs or editions.</p>
    <p>Retrieved: {p.retrieved_at}. Reopening does not refresh prices. Quotes are not checkout guarantees.</p>
    <div className={styles.metrics}>{p.offers.map((o) => <article className={styles.offer} key={o.shop.id}>
      <h4>{o.shop.name}</h4><p className={styles.price}>{moneyLabel(o.price.amount, o.price.currency)}</p>
      <p>Display rounded to two decimals; exact supplier values below.</p>
      <dl><dt>Regular price</dt><dd>{o.regular.amount} {o.regular.currency}</dd>
        <dt>Supplier discount</dt><dd>{percentLabel(o.cut)}</dd><dt>Supplier timestamp</dt><dd>{o.timestamp}</dd>
        <dt>Expiry</dt><dd>{o.expiry ?? "Unknown"}</dd>
        <dt>DRM</dt><dd>{o.drm.map((d) => d.name).join(", ") || "Unspecified"}</dd>
        <dt>Platforms</dt><dd>{o.platforms.map((d) => d.name).join(", ")}</dd>
        <dt>Exact stored quote</dt><dd>{o.price.amount} {o.price.currency}</dd>
        <dt>Exact stored discount</dt><dd>{o.cut}</dd>
        <dt>amountInt / regular amountInt</dt><dd>{o.price.amountInt} / {o.regular.amountInt} (scale unspecified)</dd>
      </dl>
      {Date.parse(p.retrieved_at) - Date.parse(o.timestamp) > 7 * 86400000 &&
        <p>Quote is more than seven days older than retrieval; freshness is not independently verified.</p>}
      <a href={o.url} target="_blank" rel="noopener noreferrer">{o.url}</a>
    </article>)}</div>
    {p.omissions.map((o) => <p key={o.shop_id}>Excluded shop {o.shop_id}: {o.reason.replaceAll("_", " ")}.</p>)}
  </>;
}
