import type { CriticEvidence, CriticQuoteFact } from "./opencriticEvidence";
import styles from "./OpenCriticEvidence.module.css";
import { UiElement, UiText, useUiCopy } from "./i18n/InterfaceLanguage";
import { originalScoreLabel } from "./presentation/format";
import { ReportTime } from "./presentation/ReportTime";

export function OpenCriticEvidence({ evidence }: { evidence: CriticEvidence }) {
  const t = useUiCopy();
  const { source, selection, facts, claims } = evidence;
  const snapshot = source.projection;
  const quotations = facts.filter((f): f is CriticQuoteFact => f.classification === "quotation");
  const opinion = claims.find((c) => c.classification === "analysis_inference");
  const quote = (id: string) => quotations.find((f) => f.fact_id === id)!;
  return <UiElement as={"section"} textProps={["aria-label"]} aria-label="OpenCritic professional critic evidence" className={styles.appendix}>
    <h3><UiText text={"Professional critic evidence — "} /><UiText text={snapshot.coverage} /></h3>
    <p><a href={snapshot.canonical_url} target="_blank" rel="noopener noreferrer"><UiText text={"OpenCritic: "} />{snapshot.title}</a>
      {" "}<UiText text={"— professional critic review aggregator. Game ID "} />{snapshot.binding.opencritic_game_id}.</p>
    <p><UiText text={"Game scope: "} />{snapshot.game_platforms?.join(", ") || <UiText text={"Unknown"} />}<UiText text={". These aggregates retain the supplier platform scope; they are not a PC-only rating."} /></p>
    <p><UiText text={"Retrieved UTC: "} /><ReportTime value={snapshot.retrieved_at} /><UiText text={". Provider game updated: "} /><ReportTime value={snapshot.provider_updated_at} empty="Not supplied" /><UiText text={". New reviews need not update that date. Reopening does not refresh the evidence."} /></p>
    <dl className={styles.metrics}>
      <dt><UiText text={"Top Critic Average (0–100)"} /></dt><dd>{snapshot.top_critic_average ?? <UiText text={"Not supplied"} />}</dd>
      <dt><UiText text={"All numeric review average (0–100)"} /></dt><dd>{snapshot.all_numeric_review_average ?? <UiText text={"Not supplied"} />}</dd>
      <dt><UiText text={"Critics recommend"} /></dt><dd>{snapshot.critics_recommend_percent === null ? <UiText text={"Not supplied"} /> : Math.round(Number(snapshot.critics_recommend_percent)) + "% (rounded as documented)"}</dd>
      <dt><UiText text={"All review count"} /></dt><dd>{snapshot.all_review_count ?? <UiText text={"Not supplied"} />}</dd>
      <dt><UiText text={"Top Critic review count"} /></dt><dd>{snapshot.top_critic_review_count ?? <UiText text={"Not supplied"} />}</dd>
    </dl>
    <p><UiText text={"The numeric-score and recommendation denominators are unknown. Neither review count substitutes for them. Unscored reviews are not zero-score reviews."} /></p>
    <p><UiText text={"First score-descending and score-ascending pages: "} />{snapshot.returned_review_count}<UiText text={" entries returned,"} />{" "}{snapshot.reviews.length}<UiText text={" retained, "} />{snapshot.excluded_review_count}<UiText text={" excluded or duplicate. Only the first ten returned entries per page are inspected; later entries are excluded. Up to five inspected entries per page and one per outlet are retained, with the high page taking priority. These examples are not a random or representative sample."} /></p>
    {snapshot.limitation && <p><UiText text={"Acquisition limitation: "} /><UiText text={snapshot.limitation.replaceAll("_", " ")} />.</p>}
    <p><UiText text={"High and low refer to relative score order. A high-score excerpt can include criticism and a low-score excerpt can include praise. Only the supplied short excerpts were read; full articles were not fetched."} /></p>
    {(["high", "low"] as const).map((band) => <section key={band} aria-label={band === "high" ? "Higher-score excerpts" : "Lower-score excerpts"}>
      <h4>{band === "high" ? <UiText text={"Higher-score excerpts"} /> : <UiText text={"Lower-score excerpts"} />}</h4>
      {selection[band].length === 0 && <p><UiText text={"No qualifying excerpt was selected from this bounded page."} /></p>}
      <div className={styles.quotes}>{selection[band].map((id) => {
        const fact = quote(id), row = snapshot.reviews[Number(fact.pointer.split("/")[2])];
        const original = row.original_numeric_score === null ? null :
          row.score_decimals === null ? row.original_numeric_score :
          Number(row.original_numeric_score).toFixed(row.score_decimals);
        return <article className={styles.quote} key={id}>
          <h5>{row.outlet_name}</h5>
          <p><UiText text={"Normalized score: "} />{row.normalized_score ?? <UiText text={"Not supplied"} />}/100.
            {" "}<UiText text={"Original numeric verdict calculated using supplier base: "} />{originalScoreLabel(
              original, row.score_format_short_name ?? row.score_format_name, t("Not supplied"), t("Scale not supplied"))}.</p>
          <p><UiText text={"Published: "} />{row.published_date ?? <UiText text={"Not supplied"} />}<UiText text={" · Platforms: "} />{row.platforms?.join(", ") || <UiText text={"Not supplied"} />}.
            {" "}<UiText text={"Excerpt language: "} />{row.language ?? <UiText text={"Not supplied"} />}.</p>
          <blockquote cite={row.external_url}>{fact.quote}</blockquote>
          <a href={row.external_url} target="_blank" rel="noopener noreferrer"><UiText text={"Original review — "} />{row.outlet_name}</a>
          <details><summary><UiText text={"Quotation evidence"} /></summary>
            <p><UiText text={"Source: "} />{source.source_id}<UiText text={" → Fact: "} />{id}<UiText text={" → Claim: "} />{claims.find((c) => c.fact_ids[0] === id)?.claim_id}</p>
            <p><UiText text={"Whitelisted projection: "} />{fact.pointer}<UiText text={". Quotation is preserved verbatim."} /></p>
          </details>
        </article>;
      })}</div>
    </section>)}
    <UiElement as={"section"} textProps={["aria-label"]} aria-label="Agent subjective opinion" className={styles.opinion}>
      <h4><UiText text={"Agent subjective opinion"} /></h4>
      <p>{opinion?.statement ?? <UiText text={"Insufficient eligible excerpt evidence for a subjective opinion."} />}</p>
      {opinion && <p><UiText text={"Evidence: "} />{opinion.fact_ids.join(", ")}.</p>}
    </UiElement>
    <details><summary><UiText text={"Source and metric provenance"} /></summary>
      <p><UiText text={"Object: "} />{source.research_object_id}<UiText text={" · Report: "} />{source.report_id}<UiText text={" · Source: "} />{source.source_id}.</p>
      <p><UiText text={"IGDB "} />{snapshot.binding.igdb_id}<UiText text={" → OpenCritic "} />{snapshot.binding.opencritic_game_id}<UiText text={"; selected revision "} />{snapshot.binding.selection_revision}.
        {snapshot.binding.selection_method === "official_steam_cross_id" ? " Official cross-ID binding through Steam " + snapshot.binding.steam_app_id + "." : <UiText text={" The author explicitly confirmed this candidate game ID and edition. An official cross-ID link was unavailable; title alone did not establish identity."} />}</p>
      <p><UiText text={"Canonical projection SHA-256: "} />{source.projection_sha256}.</p>
      {facts.filter((f) => f.classification === "provider_metric").map((fact) => <p key={fact.fact_id}>
        {fact.label}: {fact.value} ({fact.unit_and_denominator}<UiText text={"); supplier field "} />{fact.provider_pointer};
        {" "}<UiText text={"Fact "} />{fact.fact_id}<UiText text={" → Claim "} />{claims.find((c) => c.fact_ids[0] === fact.fact_id)?.claim_id}.
      </p>)}
      <p><UiText text={"Original JSON contains the bounded retained entries, supplied score format and recommendation signal. An individual npScore of 100 means recommends; other supplied values do not offer a recommendation. This signal is not used to recalculate the official percentage."} /></p>
    </details>
  </UiElement>;
}
