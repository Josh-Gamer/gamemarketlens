import type { JointClaim, JointReportExport } from "../jointReport";
import { moneyLabel, percentLabel, scoreLabel } from "./format";
import { UiText } from "../i18n/InterfaceLanguage";

/** The caller supplies a strictly validated saved report; no JSON guessing. */
export function JointReaderClaim({ value, claim }: { value: JointReportExport; claim: JointClaim }) {
  if (claim.classification === "analysis_inference") return <>{claim.statement}</>;
  const fact = value.report.structured_facts.find(row => row.fact_id === claim.fact_ids[0]);
  if (fact?.kind === "critic_entry" && fact.stream === "opencritic") {
    const row = value.critic_evidence?.projection.reviews.find((_, index) => fact.locator === `/reviews/${index}`);
    if (row) return <>
      {row.outlet_name}: {row.snippet}{" "}
      <UiText text={"Score: "} />{row.original_numeric_score ?? <UiText text={"Unknown"} />} {row.score_format_short_name ?? row.score_format_name ?? <UiText text={"Scale unknown"} />}
      <UiText text={"; normalized: "} /><UiText text={scoreLabel(row.normalized_score)} /> · {row.published_date ?? <UiText text={"Date unknown"} />} · {row.platforms?.join(", ") ?? <UiText text={"Platforms unknown"} />}
      {" · "}<UiText text={"Original language: "} />{row.language ?? <UiText text={"Unknown"} />}.{" "}
      <UiText text={"High/low are score order, not sentiment. See the critic chapter for the complete sample and qualifications."} />
    </>;
  }
  if (fact?.kind === "offer" && fact.stream === "itad") {
    const offer = value.pricing?.offers.find((_, index) => fact.locator === `/offers/${index}`);
    if (offer) return <>
      {offer.shop.name}: {moneyLabel(offer.price.amount, offer.price.currency)}.{" "}
      <UiText text={"Supplier observed: "} />{offer.timestamp}.{" "}
      <UiText text={"Dated US / USD / Windows offer. Display rounded to two decimals; see Pricing for exact terms, retrieval time and limitations. No checkout guarantee."} />
    </>;
  }
  if (fact?.kind === "critic_metric" && fact.stream === "opencritic" && value.critic_evidence) {
    const p = value.critic_evidence.projection;
    const metric = fact.locator === "/top_critic_average" ? ["Top Critic Average", scoreLabel(p.top_critic_average)] :
      fact.locator === "/all_numeric_review_average" ? ["All numeric review average", scoreLabel(p.all_numeric_review_average)] :
      fact.locator === "/critics_recommend_percent" ? ["Critics recommend", percentLabel(p.critics_recommend_percent)] : null;
    if (metric) return <>OpenCritic <UiText text={metric[0]} />: <UiText text={metric[1]} />.{" "}
      <UiText text={"Display values are rounded to one decimal. Numeric and recommendation denominators: unknown."} />{" "}
      <UiText text={"Mixed-platform aggregate; not player sentiment, sales or commercial success."} />
    </>;
  }
  if (fact && ["critic_entry", "critic_metric", "offer"].includes(fact.kind)) return <>
    <UiText text={"Reader presentation is limited for this saved observation. Inspect its ID in Evidence and the original JSON/Markdown."} />{" "}
    {claim.claim_id} / {fact.fact_id} / {fact.locator}
  </>;
  return <>{claim.statement}</>;
}
