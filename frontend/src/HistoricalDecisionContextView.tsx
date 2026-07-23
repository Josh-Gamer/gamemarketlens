import type { RefObject } from "react";

import styles from "./HistoricalDecisionContextView.module.css";
import type {
  DecisionContinuityTriageItem,
  ProjectDecisionContextData,
  SavedDecisionFinding,
  SavedDecisionRecommendation
} from "./types";

const DISPOSITION_LABELS = {
  not_assessed: "Not assessed",
  advance: "Advance for follow-up",
  hold: "Hold for later review",
  no_current_follow_up: "No current follow-up"
} as const;

function DecisionMeta({ decision }: { decision: DecisionContinuityTriageItem }) {
  return <div className={styles.decisionMeta}>
    <p><strong>Disposition:</strong> {DISPOSITION_LABELS[decision.disposition]}</p>
    <div><strong>Analyst note:</strong>
      {decision.note === ""
        ? <p className={styles.emptyNote}>No analyst note saved.</p>
        : <p className={styles.note}>{decision.note}</p>}
    </div>
  </div>;
}

function FindingCard({ item, decision }: {
  item: SavedDecisionFinding;
  decision: DecisionContinuityTriageItem;
}) {
  return <article className={styles.itemCard}>
    <p className={styles.family}>{item.family}</p>
    <h4>{item.title}</h4>
    <p>{item.analysis}</p>
    <p><strong>Referenced evidence:</strong> {item.evidence_ids.join(", ")}</p>
    <DecisionMeta decision={decision} />
  </article>;
}

function RecommendationCard({ item, decision }: {
  item: SavedDecisionRecommendation;
  decision: DecisionContinuityTriageItem;
}) {
  return <article className={styles.itemCard}>
    <p className={styles.family}>recommendation</p>
    <h4>{item.title}</h4>
    <p><strong>Type:</strong> {item.recommendation_type}</p>
    <p><strong>Rationale:</strong> {item.rationale}</p>
    <p><strong>Caveat:</strong> {item.caveat}</p>
    <p><strong>Referenced evidence:</strong> {item.supporting_evidence_ids.join(", ")}</p>
    <p><strong>Derived from generated context:</strong> {item.derived_from.join(", ")}</p>
    <DecisionMeta decision={decision} />
  </article>;
}

export function HistoricalDecisionContextView({ data, headingRef, onClose }: {
  data: ProjectDecisionContextData;
  headingRef: RefObject<HTMLHeadingElement | null>;
  onClose: () => void;
}) {
  const decisionByKey = new Map(data.decision.items.map((item) => [item.item_key, item]));
  const snapshot = data.snapshot;
  const trace = snapshot.safe_analysis_trace;
  return <section aria-labelledby="historical-decision-heading" className={styles.view}>
    <div className={styles.header}>
      <div>
        <p className={styles.eyebrow}>Historical saved context · read only</p>
        <h3 id="historical-decision-heading" ref={headingRef} tabIndex={-1}>{data.project.title}</h3>
      </div>
      <button type="button" onClick={onClose}>Back to project record</button>
    </div>
    <div className={styles.notice} role="status">
      <p><strong>This is historical saved context, not current analysis.</strong> No rerun occurred.</p>
      <p>Evidence is shown as it was saved. No freshness or external verification claim is made.</p>
    </div>
    <dl className={styles.metaGrid}>
      <div><dt>Target market</dt><dd>{snapshot.scope_summary.target_market}</dd></div>
      <div><dt>Platforms</dt><dd>{snapshot.scope_summary.platforms.join(", ")}</dd></div>
      <div><dt>Genre</dt><dd>{snapshot.scope_summary.genre}</dd></div>
      <div><dt>Audience</dt><dd>{snapshot.scope_summary.audience}</dd></div>
      <div><dt>Business question</dt><dd>{snapshot.scope_summary.business_question}</dd></div>
      <div><dt>Dataset</dt><dd>{snapshot.scope_summary.competitor_count} competitors; {snapshot.scope_summary.feedback_count} feedback records</dd></div>
      <div><dt>Analysis timestamp</dt><dd>{snapshot.analysis_generated_at}</dd></div>
      <div><dt>Capture timestamp</dt><dd>{snapshot.captured_at}</dd></div>
      <div><dt>Provider / model</dt><dd>{trace.provider} / {trace.model}</dd></div>
      <div><dt>Prompt version</dt><dd>{trace.prompt_version}</dd></div>
      <div><dt>Feedback analyzer</dt><dd>{trace.feedback_analyzer_version}</dd></div>
      <div><dt>Opportunity/risk analyzer</dt><dd>{trace.opportunity_risk_analyzer_version}</dd></div>
      <div><dt>Recommendation analyzer</dt><dd>{trace.recommendation_candidate_analyzer_version}</dd></div>
      <div><dt>Executive snapshot analyzer</dt><dd>{trace.executive_snapshot_analyzer_version}</dd></div>
    </dl>
    <section aria-labelledby="historical-shortlist-heading">
      <h3 id="historical-shortlist-heading">Saved shortlist and decisions</h3>
      <div className={styles.itemGrid}>
        {[...snapshot.opportunities, ...snapshot.risks].map((item) =>
          <FindingCard decision={decisionByKey.get(item.item_key)!} item={item} key={item.item_key} />)}
        {snapshot.recommendations.map((item) =>
          <RecommendationCard decision={decisionByKey.get(item.item_key)!} item={item} key={item.item_key} />)}
      </div>
    </section>
    <section aria-labelledby="historical-evidence-heading">
      <h3 id="historical-evidence-heading">Referenced normalized evidence</h3>
      <div className={styles.evidenceGrid}>
        {snapshot.competitor_evidence.map((evidence) => <article className={styles.evidenceCard} key={evidence.evidence_id}>
          <h4>{evidence.evidence_id} · {evidence.name}</h4>
          <p><strong>Genre:</strong> {evidence.genre}</p>
          <p><strong>Platforms:</strong> {evidence.platforms.join(", ")}</p>
          <p><strong>Positioning:</strong> {evidence.positioning}</p>
          <p><strong>Differentiators:</strong> {evidence.differentiators.join(", ")}</p>
          <p><strong>Source:</strong> {evidence.source_label} · {evidence.source_type ?? "Not supplied"}</p>
          <p className={styles.url}><strong>Source URL:</strong> {evidence.source_url}</p>
        </article>)}
        {snapshot.feedback_evidence.map((evidence) => <article className={styles.evidenceCard} key={evidence.evidence_id}>
          <h4>{evidence.evidence_id} · feedback</h4>
          <p>{evidence.text}</p>
          <p><strong>Source:</strong> {evidence.source_label} · {evidence.source_type ?? "Not supplied"}</p>
          <p className={styles.url}><strong>Source URL:</strong> {evidence.source_url ?? "Not supplied"}</p>
        </article>)}
      </div>
    </section>
    <section aria-labelledby="historical-retention-heading" className={styles.retention}>
      <h3 id="historical-retention-heading">Retention and privacy</h3>
      <p>This decision context is plaintext JSON with no application-layer encryption. It can contain sensitive analyst judgment, generated analysis, source URLs, and referenced normalized evidence.</p>
      <p>It is retained until explicit project or internal run deletion, with no automatic TTL. Backups and cloud sync are outside application control, and secure erase is not guaranteed. Raw uploads and full report exports are not stored.</p>
    </section>
  </section>;
}
