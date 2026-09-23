import type { CriticEvidence, CriticQuoteFact } from "./opencriticEvidence";
import styles from "./OpenCriticEvidence.module.css";

export function OpenCriticEvidence({ evidence }: { evidence: CriticEvidence }) {
  const { source, selection, facts, claims } = evidence, snapshot = source.projection;
  const quotations = facts.filter((f): f is CriticQuoteFact => f.classification === "quotation");
  const opinion = claims.find((c) => c.classification === "analysis_inference");
  const quote = (id: string) => quotations.find((f) => f.fact_id === id)!;
  return <section aria-label="OpenCritic professional critic evidence" className={styles.appendix}>
    <h3>Professional critic evidence — {snapshot.coverage}</h3>
    <p><a href={snapshot.canonical_url} target="_blank" rel="noopener noreferrer">OpenCritic: {snapshot.title}</a>
      {" "}— professional critic review aggregator. Game ID {snapshot.binding.opencritic_game_id}.</p>
    <p>Game scope: {snapshot.game_platforms?.join(", ") || "Unknown"}.
      These aggregates retain the supplier platform scope; they are not a PC-only rating.</p>
    <p>Retrieved UTC: <time dateTime={snapshot.retrieved_at}>{snapshot.retrieved_at}</time>.
      Provider game updated: {snapshot.provider_updated_at ?? "Not supplied"}.
      New reviews need not update that date. Reopening does not refresh the evidence.</p>
    <dl className={styles.metrics}>
      <dt>Top Critic Average (0–100)</dt><dd>{snapshot.top_critic_average ?? "Not supplied"}</dd>
      <dt>All numeric review average (0–100)</dt><dd>{snapshot.all_numeric_review_average ?? "Not supplied"}</dd>
      <dt>Critics recommend</dt><dd>{snapshot.critics_recommend_percent === null ? "Not supplied" :
        Math.round(Number(snapshot.critics_recommend_percent)) + "% (rounded as documented)"}</dd>
      <dt>All review count</dt><dd>{snapshot.all_review_count ?? "Not supplied"}</dd>
      <dt>Top Critic review count</dt><dd>{snapshot.top_critic_review_count ?? "Not supplied"}</dd>
    </dl>
    <p>The numeric-score and recommendation denominators are unknown. Neither review count substitutes for them.
      Unscored reviews are not zero-score reviews.</p>
    <p>First score-descending and score-ascending pages: {snapshot.returned_review_count} entries returned,
      {" "}{snapshot.reviews.length} retained, {snapshot.excluded_review_count} excluded or duplicate.
      Only the first ten returned entries per page are inspected; later entries are excluded.
      Up to five inspected entries per page and one per outlet are retained, with the high page taking priority.
      These examples are not a random or representative sample.</p>
    {snapshot.limitation && <p>Acquisition limitation: {snapshot.limitation.replaceAll("_", " ")}.</p>}
    <p>High and low refer to relative score order. A high-score excerpt can include criticism and a low-score
      excerpt can include praise. Only the supplied short excerpts were read; full articles were not fetched.</p>
    {(["high", "low"] as const).map((band) => <section key={band} aria-label={band === "high" ? "Higher-score excerpts" : "Lower-score excerpts"}>
      <h4>{band === "high" ? "Higher-score excerpts" : "Lower-score excerpts"}</h4>
      {selection[band].length === 0 && <p>No qualifying excerpt was selected from this bounded page.</p>}
      <div className={styles.quotes}>{selection[band].map((id) => {
        const fact = quote(id), row = snapshot.reviews[Number(fact.pointer.split("/")[2])];
        const original = row.original_numeric_score === null ? "Not supplied" :
          row.score_decimals === null ? row.original_numeric_score :
          Number(row.original_numeric_score).toFixed(row.score_decimals);
        return <article className={styles.quote} key={id}>
          <h5>{row.outlet_name}</h5>
          <p>Normalized score: {row.normalized_score ?? "Not supplied"}/100.
            {" "}Original numeric verdict calculated using supplier base: {original}
            {" "}({row.score_format_short_name ?? "Scale not supplied"}).</p>
          <p>Published: {row.published_date ?? "Not supplied"} · Platforms: {row.platforms?.join(", ") || "Not supplied"}.
            {" "}Excerpt language: {row.language ?? "Not supplied"}.</p>
          <blockquote cite={row.external_url}>{fact.quote}</blockquote>
          <a href={row.external_url} target="_blank" rel="noopener noreferrer">Original review — {row.outlet_name}</a>
          <details><summary>Quotation evidence</summary>
            <p>Source: {source.source_id} → Fact: {id} → Claim: {claims.find((c) => c.fact_ids[0] === id)?.claim_id}</p>
            <p>Whitelisted projection: {fact.pointer}. Quotation is preserved verbatim.</p>
          </details>
        </article>;
      })}</div>
    </section>)}
    <section aria-label="Agent subjective opinion" className={styles.opinion}>
      <h4>Agent subjective opinion</h4>
      <p>{opinion?.statement ?? "Insufficient eligible excerpt evidence for a subjective opinion."}</p>
      {opinion && <p>Evidence: {opinion.fact_ids.join(", ")}.</p>}
    </section>
    <details><summary>Source and metric provenance</summary>
      <p>Object: {source.research_object_id} · Report: {source.report_id} · Source: {source.source_id}.</p>
      <p>IGDB {snapshot.binding.igdb_id} → OpenCritic {snapshot.binding.opencritic_game_id};
        selected revision {snapshot.binding.selection_revision}.
        {snapshot.binding.selection_method === "official_steam_cross_id"
          ? " Official cross-ID binding through Steam " + snapshot.binding.steam_app_id + "."
          : " The author explicitly confirmed this candidate game ID and edition. An official cross-ID link was unavailable; title alone did not establish identity."}</p>
      <p>Canonical projection SHA-256: {source.projection_sha256}.</p>
      {facts.filter((f) => f.classification === "provider_metric").map((fact) => <p key={fact.fact_id}>
        {fact.label}: {fact.value} ({fact.unit_and_denominator}); supplier field {fact.provider_pointer};
        {" "}Fact {fact.fact_id} → Claim {claims.find((c) => c.fact_ids[0] === fact.fact_id)?.claim_id}.
      </p>)}
      <p>Original JSON contains the bounded retained entries, supplied score format and recommendation signal.
        An individual npScore of 100 means recommends; other supplied values do not offer a recommendation.
        This signal is not used to recalculate the official percentage.</p>
    </details>
  </section>;
}
