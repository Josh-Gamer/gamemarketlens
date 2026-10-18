import type { JointClaim, JointReportExport } from "../jointReport";
import { moneyLabel, originalScoreLabel, percentLabel, scoreLabel } from "./format";
import { formatUi, UiText, useUiCopy } from "../i18n/InterfaceLanguage";
import { wikidataPublication } from "./wikidataPublication";
import { igdbReleases } from "./igdbReleases";
import { igdbMetadata } from "./igdbMetadata";
import { SavedTranslation } from "./SavedTranslation";
import { ReportTime } from "./ReportTime";
import { purchaseOwner } from "../steamPurchase";
import { purchaseOfferText } from "./steamPurchase";

/** The caller supplies a strictly validated saved report; no JSON guessing. */
export function JointReaderClaim({ value, claim }: { value: JointReportExport; claim: JointClaim }) {
  const copy = useUiCopy();
  if (claim.classification === "analysis_inference") return <SavedTranslation value={value}
    unitId={claim.claim_id} original={claim.statement} />;
  const fact = value.report.structured_facts.find(row => row.fact_id === claim.fact_ids[0]);
  const purchase = fact && claim.fact_ids.length === 1 && claim.statement === fact.statement
    ? purchaseOwner(value, fact) : null;
  if (purchase) return <>{purchaseOfferText(purchase, value.reader_language ?? value.presentation?.language ?? "en")}</>;
  const reportCopy: typeof copy = (text, values) => (value.presentation
    ? formatUi(text, value.presentation.language, values) : copy(text, values));
  const metadata = fact && claim.fact_ids.length === 1 && claim.statement === fact.statement
    ? igdbMetadata(value, fact, reportCopy) : null;
  if (metadata) return <div lang={value.presentation?.language}>
    <ul>{metadata.map((row, index) => <li key={index}>{row}</li>)}</ul>
    {claim.claim_id === value.report.report_claims.find(candidate => {
      const original = value.report.structured_facts.find(row => row.fact_id === candidate.fact_ids[0]);
      return candidate.classification !== "analysis_inference" && candidate.fact_ids.length === 1 &&
        original && candidate.statement === original.statement && igdbMetadata(value, original, reportCopy);
    })?.claim_id && <p>{reportCopy("IGDB-listed fields; source values are preserved. Read the exact saved statement and limitations in Evidence.")}</p>}
    <details><summary>{reportCopy("Read original text")}</summary><p>{fact!.statement}</p></details>
  </div>;
  if (fact && fact.kind !== "critic_entry" && value.presentation &&
      (value.presentation.translations.some(row => row.unit_id === fact.fact_id) ||
       value.presentation.untranslated_unit_ids.includes(fact.fact_id))) return <SavedTranslation
    value={value} unitId={fact.fact_id} original={fact.statement} originalLanguage={fact.language} />;
  const dates = fact && claim.fact_ids.length === 1 && claim.statement === fact.statement
    ? wikidataPublication(value, fact, copy) : null;
  if (dates) return <div>
    <strong><UiText text={"Publication dates recorded by Wikidata"} /></strong>
    <ul>{dates.map((row, index) => <li key={index}>{row}</li>)}</ul>
    <p><UiText text={"Dates and conditions are recorded by Wikidata, not independently verified. References listed by Wikidata were not independently opened."} /></p>
    <details><summary><UiText text={"Original saved date statement"} /></summary><p>{claim.statement}</p></details>
  </div>;
  const releases = fact && claim.fact_ids.length === 1 && claim.statement === fact.statement
    ? igdbReleases(value, fact, copy) : null;
  if (releases) return <div>
    <strong><UiText text={"Release dates recorded by IGDB"} /></strong>
    <ul>{releases.map((row, index) => <li key={index}>{row}</li>)}</ul>
    <p><UiText text={"Only release fields retained in this observation are shown. Source wording is preserved; these dates were not independently verified."} /></p>
    <details><summary><UiText text={"Original saved date statement"} /></summary><p>{claim.statement}</p></details>
  </div>;
  if (fact?.stream === "opencritic" && fact.kind === "critic_entry") {
    const row = value.critic_evidence?.projection.reviews.find((_, index) => fact.locator === `/reviews/${index}`);
    if (row) return <>
      {row.outlet_name}: <SavedTranslation value={value} unitId={fact.fact_id}
        original={row.snippet ?? ""} originalLanguage={row.language} />{" "}
      <UiText text={"Score: "} />{originalScoreLabel(row.original_numeric_score,
        row.score_format_short_name ?? row.score_format_name, copy("Unknown"), copy("Scale unknown"))}
      <UiText text={"; normalized: "} /><UiText text={scoreLabel(row.normalized_score)} /> · {row.published_date ?? <UiText text={"Date unknown"} />} · {row.platforms?.join(", ") ?? <UiText text={"Platforms unknown"} />}
      {" · "}<UiText text={"Original language: "} />{row.language ?? <UiText text={"Unknown"} />}.{" "}
      <UiText text={"High/low are score order, not sentiment. See the critic chapter for the complete sample and qualifications."} />
    </>;
  }
  if (fact?.kind === "offer" && fact.stream === "itad") {
    const offer = value.pricing?.offers.find((_, index) => fact.locator === `/offers/${index}`);
    if (offer) return <>
      {offer.shop.name}: {moneyLabel(offer.price.amount, offer.price.currency)}.{" "}
      <UiText text={"Supplier observed: "} /><ReportTime value={offer.timestamp} />.{" "}
      <UiText text={"Dated US / USD / Windows offer. Display rounded to two decimals; see Pricing for exact terms, retrieval time and limitations. No checkout guarantee."} />
    </>;
  }
  if (fact?.kind === "critic_metric" && fact.stream === "opencritic" && value.critic_evidence) {
    const p = value.critic_evidence.projection;
    const metric = fact.locator === "/top_critic_average" ? ["Top Critic Average", scoreLabel(p.top_critic_average, 2)] :
      fact.locator === "/all_numeric_review_average" ? ["All numeric review average", scoreLabel(p.all_numeric_review_average, 2)] :
      fact.locator === "/critics_recommend_percent" ? ["Critics recommend", percentLabel(p.critics_recommend_percent, 2)] : null;
    if (metric) return <>OpenCritic <UiText text={metric[0]} />: <UiText text={metric[1]} />.{" "}
      <UiText text={"Display values are rounded to two decimals. Numeric and recommendation denominators: unknown."} />{" "}
      <UiText text={"Mixed-platform aggregate; not player sentiment, sales or commercial success."} />
    </>;
  }
  if (fact && ["critic_entry", "critic_metric", "offer"].includes(fact.kind)) return <>
    <UiText text={"Reader presentation is limited for this saved observation. Inspect its ID in Evidence and the original JSON/Markdown."} />{" "}
    {claim.claim_id} / {fact.fact_id} / {fact.locator}
  </>;
  return <>{claim.statement}</>;
}
