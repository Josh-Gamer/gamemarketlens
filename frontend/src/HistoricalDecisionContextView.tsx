import { useId, useRef, useState, type RefObject } from "react";

import {
  buildHistoricalDecisionCards,
  buildHistoricalEvidenceCards,
  filterHistoricalDecisionCards,
  filterHistoricalEvidenceCards,
  HISTORICAL_DISPOSITION_LABELS
} from "./historicalDecisionContext";

import styles from "./HistoricalDecisionContextView.module.css";
import type {
  DecisionContinuityTriageItem,
  ProjectDecisionContextData,
  SavedDecisionFinding,
  SavedDecisionRecommendation
} from "./types";

function DecisionMeta({ decision }: { decision: DecisionContinuityTriageItem }) {
  return <div className={styles.decisionMeta}>
    <p><strong>Disposition:</strong> {HISTORICAL_DISPOSITION_LABELS[decision.disposition]}</p>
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
  const [query, setQuery] = useState("");
  const idPrefix = useId();
  const searchInputRef = useRef<HTMLInputElement>(null);
  const scopeHeadingRef = useRef<HTMLHeadingElement>(null);
  const shortlistHeadingRef = useRef<HTMLHeadingElement>(null);
  const evidenceHeadingRef = useRef<HTMLHeadingElement>(null);
  const retentionHeadingRef = useRef<HTMLHeadingElement>(null);
  const scopeIndexRef = useRef<HTMLButtonElement>(null);
  const shortlistIndexRef = useRef<HTMLButtonElement>(null);
  const evidenceIndexRef = useRef<HTMLButtonElement>(null);
  const retentionIndexRef = useRef<HTMLButtonElement>(null);
  const snapshot = data.snapshot;
  const trace = snapshot.safe_analysis_trace;
  const decisionCards = buildHistoricalDecisionCards(
    snapshot.opportunities,
    snapshot.risks,
    snapshot.recommendations,
    data.decision.items
  );
  const evidenceCards = buildHistoricalEvidenceCards(
    snapshot.competitor_evidence,
    snapshot.feedback_evidence
  );
  const matchedDecisionCards = filterHistoricalDecisionCards(decisionCards, query);
  const matchedEvidenceCards = filterHistoricalEvidenceCards(evidenceCards, query);
  const sectionIds = {
    scope: `${idPrefix}-scope`,
    shortlist: `${idPrefix}-shortlist`,
    evidence: `${idPrefix}-evidence`,
    retention: `${idPrefix}-retention`
  };

  function navigateToSection(heading: HTMLHeadingElement | null): void {
    heading?.scrollIntoView?.({ behavior: "auto", block: "start" });
    heading?.focus({ preventScroll: true });
  }

  function returnToIndex(button: HTMLButtonElement | null): void {
    button?.focus();
  }

  function clearQuery(): void {
    setQuery("");
    searchInputRef.current?.focus({ preventScroll: true });
  }

  return <section aria-labelledby={`${idPrefix}-historical-decision-heading`} className={styles.view}>
    <div className={styles.header}>
      <div>
        <p className={styles.eyebrow}>Historical saved context · read only</p>
        <h3 id={`${idPrefix}-historical-decision-heading`} ref={headingRef} tabIndex={-1}>{data.project.title}</h3>
      </div>
      <button type="button" onClick={onClose}>Back to project record</button>
    </div>
    <div className={styles.notice} role="status">
      <p><strong>This is historical saved context, not current analysis.</strong> No rerun occurred.</p>
      <p>Evidence is shown as it was saved. No freshness or external verification claim is made.</p>
    </div>
    <div className={styles.findPanel}>
      <label className={styles.findLabel} htmlFor={`${idPrefix}-find-input`}>
        Find within saved decision context
      </label>
      <div className={styles.findControls}>
        <input aria-describedby={`${idPrefix}-find-summary`} id={`${idPrefix}-find-input`}
          onChange={(event) => setQuery(event.target.value)} ref={searchInputRef} type="search" value={query} />
        <button disabled={query === ""} onClick={clearQuery} type="button">Clear</button>
      </div>
      <p className={styles.findSummary} id={`${idPrefix}-find-summary`} role="status">
        {matchedDecisionCards.length} of {decisionCards.length} saved decision cards · {matchedEvidenceCards.length} of {evidenceCards.length} referenced evidence cards
      </p>
    </div>
    <nav aria-labelledby={`${idPrefix}-index-heading`} className={styles.index}>
      <h3 id={`${idPrefix}-index-heading`}>Historical context index</h3>
      <ol className={styles.indexList}>
        <li><button aria-controls={sectionIds.scope} onClick={() => navigateToSection(scopeHeadingRef.current)}
          ref={scopeIndexRef} type="button">Scope and capture metadata</button></li>
        <li><button aria-controls={sectionIds.shortlist} onClick={() => navigateToSection(shortlistHeadingRef.current)}
          ref={shortlistIndexRef} type="button">Saved shortlist and decisions</button></li>
        <li><button aria-controls={sectionIds.evidence} onClick={() => navigateToSection(evidenceHeadingRef.current)}
          ref={evidenceIndexRef} type="button">Referenced normalized evidence</button></li>
        <li><button aria-controls={sectionIds.retention} onClick={() => navigateToSection(retentionHeadingRef.current)}
          ref={retentionIndexRef} type="button">Retention and privacy</button></li>
      </ol>
    </nav>
    <section aria-labelledby={sectionIds.scope} className={styles.section}>
      <h3 id={sectionIds.scope} ref={scopeHeadingRef} tabIndex={-1}>Scope and capture metadata</h3>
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
      <button className={styles.backButton} onClick={() => returnToIndex(scopeIndexRef.current)} type="button">
        Back to historical context index
      </button>
    </section>
    <section aria-labelledby={sectionIds.shortlist} className={styles.section}>
      <h3 id={sectionIds.shortlist} ref={shortlistHeadingRef} tabIndex={-1}>Saved shortlist and decisions</h3>
      {matchedDecisionCards.length === 0
        ? <p className={styles.emptyState}>No saved decision cards match this find query.</p>
        : <div className={styles.itemGrid}>
          {matchedDecisionCards.map(({ item, decision }) => item.family === "recommendation"
            ? <RecommendationCard decision={decision} item={item} key={item.item_key} />
            : <FindingCard decision={decision} item={item} key={item.item_key} />)}
        </div>}
      <button className={styles.backButton} onClick={() => returnToIndex(shortlistIndexRef.current)} type="button">
        Back to historical context index
      </button>
    </section>
    <section aria-labelledby={sectionIds.evidence} className={styles.section}>
      <h3 id={sectionIds.evidence} ref={evidenceHeadingRef} tabIndex={-1}>Referenced normalized evidence</h3>
      {matchedEvidenceCards.length === 0
        ? <p className={styles.emptyState}>No referenced evidence cards match this find query.</p>
        : <div className={styles.evidenceGrid}>
          {matchedEvidenceCards.map((card) => card.family === "competitor"
            ? <article className={styles.evidenceCard} key={card.evidence.evidence_id}>
              <h4>{card.evidence.evidence_id} · {card.evidence.name}</h4>
              <p><strong>Genre:</strong> {card.evidence.genre}</p>
              <p><strong>Platforms:</strong> {card.evidence.platforms.join(", ")}</p>
              <p><strong>Positioning:</strong> {card.evidence.positioning}</p>
              <p><strong>Differentiators:</strong> {card.evidence.differentiators.join(", ")}</p>
              <p><strong>Source:</strong> {card.evidence.source_label} · {card.evidence.source_type ?? "Not supplied"}</p>
              <p className={styles.url}><strong>Source URL:</strong> {card.evidence.source_url}</p>
            </article>
            : <article className={styles.evidenceCard} key={card.evidence.evidence_id}>
              <h4>{card.evidence.evidence_id} · feedback</h4>
              <p>{card.evidence.text}</p>
              <p><strong>Source:</strong> {card.evidence.source_label} · {card.evidence.source_type ?? "Not supplied"}</p>
              <p className={styles.url}><strong>Source URL:</strong> {card.evidence.source_url ?? "Not supplied"}</p>
            </article>)}
        </div>}
      <button className={styles.backButton} onClick={() => returnToIndex(evidenceIndexRef.current)} type="button">
        Back to historical context index
      </button>
    </section>
    <section aria-labelledby={sectionIds.retention} className={`${styles.section} ${styles.retention}`}>
      <h3 id={sectionIds.retention} ref={retentionHeadingRef} tabIndex={-1}>Retention and privacy</h3>
      <p>This decision context is plaintext JSON with no application-layer encryption. It can contain sensitive analyst judgment, generated analysis, source URLs, and referenced normalized evidence.</p>
      <p>It is retained until explicit project or internal run deletion, with no automatic TTL. Backups and cloud sync are outside application control, and secure erase is not guaranteed. Raw uploads and full report exports are not stored.</p>
      <button className={styles.backButton} onClick={() => returnToIndex(retentionIndexRef.current)} type="button">
        Back to historical context index
      </button>
    </section>
  </section>;
}
