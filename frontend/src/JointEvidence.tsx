import type { JointReportExport, JointOutcome, JointFact } from "./jointReport";
import { ReportTime } from "./presentation/ReportTime";
import type { CriticReview } from "./opencriticEvidence";
import type { PriceOffer } from "./itadPriceSnapshot";
import type { SteamPurchaseOffer } from "./steamPurchase";
import { purchaseOfferText } from "./presentation/steamPurchase";
import { moneyLabel, originalScoreLabel, percentLabel, scoreLabel, utcTimeLabel } from "./presentation/format";
import { sourceNames } from "./presentation/sourceNames";
import { sourceFailureLabel } from "./presentation/sourceFailure";
import { SavedTranslation } from "./presentation/SavedTranslation";
import styles from "./JointReportResult.module.css";
import cards from "./ReportCard.module.css";
import "./styles/source-coverage.css";
import { useUiCopy, UiElement, UiText } from "./i18n/InterfaceLanguage";

export function JointCoverage({ outcomes }: { outcomes: JointOutcome[] }) {
  return <UiElement as={"section"} textProps={["aria-label"]} aria-label="Source coverage" className="gml-source-coverage">
    <div className="gml-source-coverage-heading"><h3><UiText text={"Source coverage"} /></h3><p><UiText text={"Five provider groups · Six evidence streams"} /></p></div>
    <ul className="gml-source-streams">{outcomes.map(outcome => <li key={outcome.stream} className={cards.card} data-disposition={outcome.disposition}>
      <strong><UiText text={sourceNames[outcome.stream]} /></strong><span>{!outcome.requested ? <UiText text={"Not requested"} /> : <UiText text={outcome.disposition === "acquired" ? `${outcome.coverage} evidence` : outcome.disposition} />}</span>
      {outcome.disposition !== "acquired" && outcome.requested && <small><UiText text={sourceFailureLabel(outcome.reason)} /></small>}
    </li>)}</ul>
    <details><summary><UiText text={"Source requests, responses and retained counts"} /></summary>
    <p><UiText text={"Selection is not source authorization. Missing counts remain Unknown."} /></p>
    <UiElement as={"div"} textProps={["aria-label"]} className={styles.tableScroll} role="region" aria-label="Source coverage details table" tabIndex={0}><table>
      <thead><tr><th><UiText text={"Stream"} /></th><th><UiText text={"Requested"} /></th><th><UiText text={"Outcome"} /></th><th><UiText text={"Evidence"} /></th><th><UiText text={"Reason"} /></th><th><UiText text={"Requests / responses"} /></th></tr></thead>
      <tbody>{outcomes.map((o) => <tr key={o.stream}>
        <th scope="row"><UiText text={o.stream.replaceAll("_", " ")} /></th><td>{o.requested ? <UiText text={"Yes"} /> : <UiText text={"No"} />}</td>
        <td><UiText text={o.disposition} /></td><td><UiText text={o.coverage ?? "None"} /></td><td><UiText text={sourceFailureLabel(o.reason)} /></td>
        <td>{o.authorized_dispatch_count} / {o.observed_response_count}</td>
      </tr>)}</tbody>
    </table></UiElement>
    <h4><UiText text={"Collection counts, times and limitations"} /></h4>
      {outcomes.map((o) => <article key={o.stream}><h4><UiText text={o.stream.replaceAll("_", " ")} /></h4>
        <p><UiText text={"Received: "} />{o.received_count ?? <UiText text={"Unknown"} />}<UiText text={" · Excluded: "} />{o.excluded_count ?? <UiText text={"Unknown"} />}<UiText text={" · Retained: "} />{o.retained_count ?? <UiText text={"Unknown"} />}</p>
        <p><UiText text={"Attempted: "} />{o.attempt_count}<UiText text={" · Started: "} /><ReportTime value={o.started_at} empty="Not started" /><UiText text={" · Ended: "} /><ReportTime value={o.ended_at} /></p>
        <p><UiText text={"Supplier observed: "} /><ReportTime value={o.supplier_observed_at} /><UiText text={" · Supplier updated: "} /><ReportTime value={o.supplier_updated_at} /></p>
        <ul>{o.limitations.map((item, i) => <li key={i}>{item}</li>)}</ul>
      </article>)}
    </details>
  </UiElement>;
}
export function jointFactText(fact: JointFact): string {
  if (fact.kind === "steam_offer") return purchaseOfferText(JSON.parse(fact.statement) as SteamPurchaseOffer);
  if (fact.kind === "offer") {
    const offer = JSON.parse(fact.statement) as PriceOffer;
    return offer.shop.name + ": " + moneyLabel(offer.price.amount, offer.price.currency) + "; observed " + utcTimeLabel(offer.timestamp) + ".";
  }
  if (fact.kind === "critic_entry") {
    const row = JSON.parse(fact.statement) as CriticReview;
    return row.outlet_name + ": “" + row.snippet + "”";
  }
  return fact.statement;
}
export function JointCritic({ value }: { value: JointReportExport }) {
  const t = useUiCopy();
  const e = value.critic_evidence;
  if (!e) return null;
  const p = e.projection;
  const dates = p.reviews.flatMap(row => row.published_date ? [row.published_date] : []).sort();
  const firstDate = dates[0], lastDate = dates.at(-1);
  const period = firstDate === lastDate ? firstDate : `${firstDate} – ${lastDate}`;
  return <>
    <p><UiText text={"OpenCritic professional critics · mixed-platform aggregates. High/low are score order, not sentiment or player satisfaction."} /></p>
    <dl className={styles.metrics}>
      <div><dt><UiText text={"Top Critic Average"} /></dt><dd><UiText text={scoreLabel(p.top_critic_average, 2)} /></dd></div>
      <div><dt><UiText text={"All numeric review average"} /></dt><dd><UiText text={scoreLabel(p.all_numeric_review_average, 2)} /></dd></div>
      <div><dt><UiText text={"Critics recommend"} /></dt><dd><UiText text={percentLabel(p.critics_recommend_percent, 2)} /></dd></div>
      <div><dt><UiText text={"All / Top Critic reviews"} /></dt><dd>{p.all_review_count ?? <UiText text={"Unknown"} />} / {p.top_critic_review_count ?? <UiText text={"Unknown"} />}</dd></div>
    </dl>
    <p><UiText text={"Display values are rounded to two decimals. Numeric and recommendation denominators: unknown."} /></p>
    {p.reviews.length > 0 && <p>{period
      ? t("Publication dates of saved reviews · {period} ({dated}/{total} dated).", { period, dated: dates.length, total: p.reviews.length })
      : t("The saved reviews have no recorded publication dates.")}</p>}
    <details><summary><UiText text={"Exact stored metrics and source times"} /></summary><dl>
      <dt><UiText text={"Top Critic Average"} /></dt><dd>{p.top_critic_average ?? <UiText text={"Unknown"} />}</dd>
      <dt><UiText text={"All numeric review average"} /></dt><dd>{p.all_numeric_review_average ?? <UiText text={"Unknown"} />}</dd>
      <dt><UiText text={"Critics recommend percent"} /></dt><dd>{p.critics_recommend_percent ?? <UiText text={"Unknown"} />}</dd>
      <dt><UiText text={"Retrieved"} /></dt><dd><ReportTime value={p.retrieved_at} /></dd><dt><UiText text={"Supplier update"} /></dt><dd><ReportTime value={p.provider_updated_at} /></dd>
    </dl></details>
    {(["high", "low"] as const).map((band) => <section key={band} aria-label={t("{value1} score excerpts", { value1: t(band) })}>
      <h4>{band === "high" ? <UiText text={"High"} /> : <UiText text={"Low"} />}<UiText text={" score excerpts"} /></h4>
      {!e.selection[band].length && <p><UiText text={"No eligible excerpt retained for this band."} /></p>}
      {e.selection[band].map((id) => {
        const fact = value.report.structured_facts.find((f) => f.fact_id === id)!;
        const row = p.reviews[Number(fact.locator.split("/")[2])];
        return <blockquote key={id}>
          <SavedTranslation value={value} unitId={id} original={row.snippet ?? ""} originalLanguage={row.language} />
          <cite><a href={row.external_url} target="_blank" rel="noopener noreferrer">{row.outlet_name}</a></cite>
          <p><UiText text={"Score: "} />{originalScoreLabel(row.original_numeric_score,
            row.score_format_short_name ?? row.score_format_name, t("Unknown"), t("Scale unknown"))}<UiText text={"; normalized: "} /><UiText text={scoreLabel(row.normalized_score)} /> · {row.published_date ?? <UiText text={"Date unknown"} />} · {row.platforms?.join(", ") ?? <UiText text={"Platforms unknown"} />}</p>
          <details><summary><UiText text={"Fact: "} /></summary><p>{id}</p></details>
        </blockquote>;
      })}
    </section>)}
    {e.selection.opinion && (() => {
      const claim = value.report.report_claims.find(row => row.classification === "analysis_inference");
      return claim && value.presentation ? <SavedTranslation value={value} unitId={claim.claim_id}
        original={claim.statement} /> : <p><strong><UiText text={"Agent opinion based only on the selected excerpts: "} /></strong>{e.selection.opinion}</p>;
    })()}
    {p.limitation && <p>{p.limitation}</p>}
  </>;
}
export function JointPrices({ value }: { value: JointReportExport }) {
  const p = value.pricing;
  if (!p) return null;
  return <>
    <p><UiText text={"ITAD catalog mapping · US · selected Windows product · Steam 61 / GOG 35. Quotes preserve supplier precision and affiliate URLs. No currency conversion or price ranking. Catalog mapping does not independently verify equivalent shop SKUs or editions."} /></p>
    <p><UiText text={"Retrieved: "} /><ReportTime value={p.retrieved_at} /><UiText text={". Reopening does not refresh prices. Quotes are not checkout guarantees."} /></p>
    <div className={styles.metrics}>{p.offers.map((o) => <article className={styles.offer} key={o.shop.id}>
      <h4>{o.shop.name}{value.descriptor.scope.edition_base && " · " + p.title}</h4><p className={styles.price}><UiText text={moneyLabel(o.price.amount, o.price.currency)} /></p>
      <p><UiText text={"Prices are rounded to two decimals for display. Original supplier precision is retained in the JSON export."} /></p>
      <dl><dt><UiText text={"Regular price"} /></dt><dd><UiText text={moneyLabel(o.regular.amount, o.regular.currency)} /></dd>
        <dt><UiText text={"Supplier discount"} /></dt><dd><UiText text={percentLabel(o.cut)} /></dd><dt><UiText text={"Supplier timestamp"} /></dt><dd><ReportTime value={o.timestamp} /></dd>
        <dt><UiText text={"Expiry"} /></dt><dd><ReportTime value={o.expiry} /></dd>
        <dt><UiText text={"DRM"} /></dt><dd>{o.drm.map((d) => d.name).join(", ") || "Unspecified"}</dd>
        <dt><UiText text={"Platforms"} /></dt><dd>{o.platforms.map((d) => d.name).join(", ")}</dd>
        <dt><UiText text={"Exact stored discount"} /></dt><dd>{o.cut}</dd>
        <dt><UiText text={"amountInt / regular amountInt"} /></dt><dd>{o.price.amountInt} / {o.regular.amountInt}<UiText text={" (scale unspecified)"} /></dd>
      </dl>
      {Date.parse(p.retrieved_at) - Date.parse(o.timestamp) > 7 * 86400000 &&
        <p><UiText text={"Quote is more than seven days older than retrieval; freshness is not independently verified."} /></p>}
      <a href={o.url} target="_blank" rel="noopener noreferrer">{o.url}</a>
    </article>)}</div>
    {p.omissions.map((o) => <p key={o.shop_id}><UiText text={"Excluded shop "} />{o.shop_id}: <UiText text={o.reason.replaceAll("_", " ")} />.</p>)}
  </>;
}
