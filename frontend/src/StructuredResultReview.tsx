import Card from "@mui/material/Card";
import Chip from "@mui/material/Chip";
import { useMemo, type ReactNode } from "react";

import { StatusChip } from "./components/StatusChip";
import {
  parseStructuredResultReview,
  type EvidenceId,
  type OpportunityRiskReviewItem,
  type StructuredResultReviewModel
} from "./resultReview";
import cardStyles from "./styles/shared/card.module.css";
import styles from "./styles/result-review.module.css";

function EvidenceLabels({ ids, label = "Evidence IDs" }: { ids: EvidenceId[]; label?: string }) {
  return <ul aria-label={label} className={styles.chipList}>
    {ids.map((id) => <li key={id}><Chip label={id} size="small" /></li>)}
  </ul>;
}

function Metadata({ children }: { children: ReactNode }) {
  return <dl className={styles.metadata}>{children}</dl>;
}

function MetadataItem({ label, children }: { label: string; children: ReactNode }) {
  return <div><dt>{label}</dt><dd>{children}</dd></div>;
}

function FindingList({ items, emptyMessage }: {
  items: OpportunityRiskReviewItem[];
  emptyMessage: string;
}) {
  if (items.length === 0) return <p className={styles.emptyState}>{emptyMessage}</p>;
  return <ul className={styles.cardList}>
    {items.map((item, index) => <li key={`${item.title}:${index}`}>
      <Card className={[cardStyles.panel, styles.card].join(" ")} component="article" variant="outlined">
        <div className={styles.cardHeading}><h5>{item.title}</h5>
          <StatusChip label={`Classification: ${item.classification}`} tone="info" /></div>
        <p>{item.analysis}</p>
        <EvidenceLabels ids={item.evidenceIds} />
      </Card>
    </li>)}
  </ul>;
}

function AvailableReview({ review, idPrefix }: { review: StructuredResultReviewModel; idPrefix: string }) {
  return <div className={styles.review}>
    <section aria-labelledby={`${idPrefix}-snapshot`}>
      <div className={styles.sectionHeading}><h3 id={`${idPrefix}-snapshot`}>Executive snapshot</h3>
        <StatusChip label={`Classification: ${review.executiveSnapshot.classification}`} tone="info" /></div>
      {review.executiveSnapshot.items.length === 0
        ? <p className={styles.emptyState}>No executive snapshot items were returned for this completed result.</p>
        : <ol className={styles.cardList}>
          {review.executiveSnapshot.items.map((item, index) => <li key={`${item.label}:${index}`}>
            <Card className={[cardStyles.panel, styles.card].join(" ")} component="article" variant="outlined">
              <div className={styles.cardHeading}><h4>{item.label}</h4>
                <StatusChip label={`Item type: ${item.itemType}`} tone="neutral" /></div>
              <p>{item.summary}</p>
              <EvidenceLabels ids={item.evidenceIds} />
            </Card>
          </li>)}
        </ol>}
      <p className={styles.coverageNote}><strong>Coverage note:</strong> {review.executiveSnapshot.coverageNote}</p>
    </section>

    <section aria-labelledby={`${idPrefix}-scope`}>
      <h3 id={`${idPrefix}-scope`}>Scope and dataset</h3>
      <p>These fields are supplied scope. This bounded dataset is not representative market research.</p>
      <Metadata>
        <MetadataItem label="Game / project name">{review.scope.projectName}</MetadataItem>
        <MetadataItem label="Target market">{review.scope.targetMarket}</MetadataItem>
        <MetadataItem label="Platforms">{review.scope.platforms.join(", ")}</MetadataItem>
        <MetadataItem label="Genre">{review.scope.genre}</MetadataItem>
        <MetadataItem label="Audience">{review.scope.audience}</MetadataItem>
        <MetadataItem label="Business question">{review.scope.businessQuestion}</MetadataItem>
        <MetadataItem label="Competitor count">{review.scope.competitorCount}</MetadataItem>
        <MetadataItem label="Feedback count">{review.scope.feedbackCount}</MetadataItem>
        <MetadataItem label="Game source label">{review.scope.gameSourceLabel}</MetadataItem>
      </Metadata>
      <p className={styles.boundaryNote}>The complete report limitation wording remains available in the raw Markdown view.</p>
    </section>

    <section aria-labelledby={`${idPrefix}-competitors`}>
      <h3 id={`${idPrefix}-competitors`}>Competitor summary</h3>
      <p>{review.competitorSummary.overview}</p>
      <Metadata>
        <MetadataItem label="Provider">{review.competitorSummary.provider}</MetadataItem>
        <MetadataItem label="Model">{review.competitorSummary.model}</MetadataItem>
        <MetadataItem label="Prompt version">{review.competitorSummary.promptVersion}</MetadataItem>
      </Metadata>
      <ul className={styles.cardList}>
        {review.competitorSummary.claims.map((claim, index) => <li key={`${claim.text}:${index}`}>
          <Card className={[cardStyles.panel, styles.card].join(" ")} component="article" variant="outlined">
            <h4>Claim {index + 1}</h4>
            <p>{claim.text}</p>
            <EvidenceLabels ids={claim.evidenceIds} />
          </Card>
        </li>)}
      </ul>
    </section>

    <section aria-labelledby={`${idPrefix}-themes`}>
      <h3 id={`${idPrefix}-themes`}>Player feedback themes</h3>
      <ul className={styles.cardList}>
        {review.playerFeedbackThemes.map((theme, index) => <li key={`${theme.title}:${index}`}>
          <Card className={[cardStyles.panel, styles.card].join(" ")} component="article" variant="outlined">
            <div className={styles.cardHeading}><h4>{theme.title}</h4><div className={styles.chipRow}>
              <StatusChip label={`Sentiment: ${theme.sentiment}`} tone="neutral" />
              <StatusChip label={`Classification: ${theme.classification}`} tone="info" />
            </div></div>
            <p>{theme.analysis}</p>
            <EvidenceLabels ids={theme.evidenceIds} />
          </Card>
        </li>)}
      </ul>
    </section>

    <section aria-labelledby={`${idPrefix}-findings`}>
      <h3 id={`${idPrefix}-findings`}>Opportunities and risks</h3>
      <div className={styles.findingColumns}>
        <section aria-labelledby={`${idPrefix}-opportunities`}>
          <h4 id={`${idPrefix}-opportunities`}>Opportunities</h4>
          <FindingList emptyMessage="No opportunities were returned for this completed result." items={review.opportunities} />
        </section>
        <section aria-labelledby={`${idPrefix}-risks`}>
          <h4 id={`${idPrefix}-risks`}>Risks</h4>
          <FindingList emptyMessage="No risks were returned for this completed result." items={review.risks} />
        </section>
      </div>
    </section>

    <section aria-labelledby={`${idPrefix}-recommendations`}>
      <h3 id={`${idPrefix}-recommendations`}>Recommendation candidates</h3>
      {review.recommendationCandidates.length === 0
        ? <p className={styles.emptyState}>No recommendation candidates were returned for this completed result.</p>
        : <ol className={styles.cardList}>
          {review.recommendationCandidates.map((candidate, index) => <li key={`${candidate.title}:${index}`}>
            <Card className={[cardStyles.panel, styles.card].join(" ")} component="article" variant="outlined">
              <div className={styles.cardHeading}><h4>{candidate.title}</h4><div className={styles.chipRow}>
                <StatusChip label={`Type: ${candidate.recommendationType}`} tone="neutral" />
                <StatusChip label={`Classification: ${candidate.classification}`} tone="info" />
              </div></div>
              <Metadata>
                <MetadataItem label="Rationale">{candidate.rationale}</MetadataItem>
                <MetadataItem label="Caveat">{candidate.caveat}</MetadataItem>
                <MetadataItem label="Derived from"><ul className={styles.plainList}>
                  {candidate.derivedFrom.map((item, derivedIndex) => <li key={`${item}:${derivedIndex}`}>{item}</li>)}
                </ul></MetadataItem>
              </Metadata>
              <EvidenceLabels ids={candidate.supportingEvidenceIds} label="Supporting evidence IDs" />
            </Card>
          </li>)}
        </ol>}
    </section>
  </div>;
}

export function StructuredResultReview({ input, idPrefix }: { input: unknown; idPrefix: string }) {
  const parsed = useMemo(() => parseStructuredResultReview(input), [input]);
  if (parsed.status === "unavailable") {
    return <section aria-labelledby={`${idPrefix}-unavailable`} className={styles.unavailable}>
      <h3 id={`${idPrefix}-unavailable`}>Structured review unavailable</h3>
      <p>The completed result is still available. Raw views and current-response downloads remain available.</p>
    </section>;
  }
  return <AvailableReview idPrefix={idPrefix} review={parsed.review} />;
}
