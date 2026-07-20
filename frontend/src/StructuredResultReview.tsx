import Card from "@mui/material/Card";
import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";

import { StatusChip } from "./components/StatusChip";
import {
  lookupEvidenceReview,
  parseStructuredResultReview,
  type EvidenceId,
  type EvidenceReview,
  type EvidenceReviewIndex,
  type OpportunityRiskReviewItem,
  type StructuredResultReviewModel
} from "./resultReview";
import cardStyles from "./styles/shared/card.module.css";
import styles from "./styles/result-review.module.css";

interface EvidenceSelection {
  evidenceId: EvidenceId;
  originKey: string;
  triggerId: string;
}

interface EvidenceInteraction {
  idPrefix: string;
  selection: EvidenceSelection | null;
  evidenceById: EvidenceReviewIndex;
  openEvidence: (selection: EvidenceSelection) => void;
  closeEvidence: () => void;
}

const REVIEW_SECTIONS = [
  { key: "snapshot", label: "Executive snapshot" },
  { key: "scope", label: "Scope and dataset" },
  { key: "competitors", label: "Competitor summary" },
  { key: "themes", label: "Player feedback themes" },
  { key: "findings", label: "Opportunities and risks" },
  { key: "recommendations", label: "Recommendation candidates" }
] as const satisfies ReadonlyArray<{ key: string; label: string }>;

type ReviewSection = (typeof REVIEW_SECTIONS)[number];

function focusAndScrollToElement(target: HTMLElement | null): void {
  if (!target?.isConnected || target.closest("[hidden]")) return;
  target.focus();
  target.scrollIntoView?.({ behavior: "auto", block: "start" });
}

function OptionalText({ value }: { value: string | null }) {
  return <>{value ?? "Not supplied"}</>;
}

function EvidenceInspector({ evidence, interaction }: {
  evidence: EvidenceReview | null;
  interaction: EvidenceInteraction;
}) {
  const inspectorId = `${interaction.idPrefix}-evidence-inspector`;
  const headingId = `${inspectorId}-heading`;
  return <div aria-labelledby={headingId} className={styles.inspector} id={inspectorId} role="region">
    <div className={styles.inspectorHeading}>
      <h5 id={headingId} tabIndex={-1}>Evidence detail</h5>
      <button className={styles.closeButton} onClick={interaction.closeEvidence} type="button">Close</button>
    </div>
    {evidence ? <>
      <Metadata>
        <MetadataItem label="Evidence ID">{evidence.evidenceId}</MetadataItem>
        {evidence.kind === "competitor" ? <>
          <MetadataItem label="Name">{evidence.name}</MetadataItem>
          <MetadataItem label="Genre">{evidence.genre}</MetadataItem>
          <MetadataItem label="Platforms"><ul className={styles.plainList}>
            {evidence.platforms.map((platform, index) => <li key={`${platform}:${index}`}>{platform}</li>)}
          </ul></MetadataItem>
          <MetadataItem label="Positioning">{evidence.positioning}</MetadataItem>
          <MetadataItem label="Differentiators"><ul className={styles.plainList}>
            {evidence.differentiators.map((item, index) => <li key={`${item}:${index}`}>{item}</li>)}
          </ul></MetadataItem>
        </> : <MetadataItem label="Feedback text">{evidence.text}</MetadataItem>}
        <MetadataItem label="Source label">{evidence.sourceLabel}</MetadataItem>
        <MetadataItem label="Source URL"><span className={styles.sourceUrl}>
          <OptionalText value={evidence.sourceUrl} />
        </span></MetadataItem>
        <MetadataItem label="Source type"><OptionalText value={evidence.sourceType} /></MetadataItem>
      </Metadata>
      <p className={styles.boundaryNote}>
        This is accepted normalized current-run evidence. Source metadata is supplied metadata, not validation,
        credibility scoring, ranking, or freshness assessment.
      </p>
    </> : <p className={styles.inspectorUnavailable}>
      Evidence detail unavailable for this reference. It did not resolve to normalized current-run evidence detail.
      Raw JSON, Audit, and Sources remain separate inspection views: Audit is citation coverage and Sources is
      supplied source-metadata grouping; neither is evidence-detail authority or a validation, credibility,
      ranking, or freshness assessment.
    </p>}
  </div>;
}

function EvidenceLabels({ ids, interaction, originKey, label = "Evidence IDs" }: {
  ids: EvidenceId[];
  interaction: EvidenceInteraction;
  originKey: string;
  label?: string;
}) {
  const inspectorId = `${interaction.idPrefix}-evidence-inspector`;
  const selectedHere = interaction.selection?.originKey === originKey;
  const evidence = selectedHere
    ? lookupEvidenceReview(interaction.evidenceById, interaction.selection!.evidenceId)
    : null;
  return <div className={styles.evidenceControls}>
    <ul aria-label={label} className={styles.chipList}>
      {ids.map((id, index) => {
        const triggerId = `${interaction.idPrefix}-${originKey}-evidence-${index}`;
        const expanded = selectedHere && interaction.selection?.triggerId === triggerId;
        return <li key={`${id}:${index}`}><button
          aria-controls={inspectorId}
          aria-expanded={expanded}
          aria-label={`View evidence ${id}`}
          className={styles.evidenceButton}
          id={triggerId}
          onClick={() => interaction.openEvidence({ evidenceId: id, originKey, triggerId })}
          type="button"
        >{id}</button></li>;
      })}
    </ul>
    {selectedHere ? <EvidenceInspector evidence={evidence} interaction={interaction} /> : null}
  </div>;
}

function Metadata({ children }: { children: ReactNode }) {
  return <dl className={styles.metadata}>{children}</dl>;
}

function MetadataItem({ label, children }: { label: string; children: ReactNode }) {
  return <div><dt>{label}</dt><dd>{children}</dd></div>;
}

function FindingList({ items, emptyMessage, interaction, originGroup }: {
  items: OpportunityRiskReviewItem[];
  emptyMessage: string;
  interaction: EvidenceInteraction;
  originGroup: "opportunity" | "risk";
}) {
  if (items.length === 0) return <p className={styles.emptyState}>{emptyMessage}</p>;
  return <ul className={styles.cardList}>
    {items.map((item, index) => <li key={`${item.title}:${index}`}>
      <Card className={[cardStyles.panel, styles.card].join(" ")} component="article" variant="outlined">
        <div className={styles.cardHeading}><h5>{item.title}</h5>
          <StatusChip label={`Classification: ${item.classification}`} tone="info" /></div>
        <p>{item.analysis}</p>
        <EvidenceLabels ids={item.evidenceIds} interaction={interaction}
          originKey={`${originGroup}-${index}`} />
      </Card>
    </li>)}
  </ul>;
}

function ReviewIndex({ idPrefix }: { idPrefix: string }) {
  return <nav aria-label="Review sections" className={styles.reviewIndex}>
    <ul className={styles.reviewIndexList}>
      {REVIEW_SECTIONS.map((section) => <li key={section.key}>
        <button className={styles.reviewIndexButton}
          id={`${idPrefix}-index-${section.key}`}
          onClick={() => focusAndScrollToElement(document.getElementById(`${idPrefix}-${section.key}`))}
          type="button">{section.label}</button>
      </li>)}
    </ul>
  </nav>;
}

function ReviewBackControl({ idPrefix, section }: { idPrefix: string; section: ReviewSection }) {
  return <button aria-label={`Back to Review index from ${section.label}`}
    className={styles.reviewBack}
    onClick={() => focusAndScrollToElement(document.getElementById(`${idPrefix}-index-${section.key}`))}
    type="button">Back to Review index</button>;
}

function AvailableReview({ review, idPrefix, interaction }: {
  review: StructuredResultReviewModel;
  idPrefix: string;
  interaction: EvidenceInteraction;
}) {
  return <div className={styles.review}>
    <ReviewIndex idPrefix={idPrefix} />
    <section aria-labelledby={`${idPrefix}-snapshot`}>
      <div className={styles.sectionHeading}><h3 className={styles.sectionTarget} id={`${idPrefix}-snapshot`} tabIndex={-1}>Executive snapshot</h3>
        <StatusChip label={`Classification: ${review.executiveSnapshot.classification}`} tone="info" /></div>
      {review.executiveSnapshot.items.length === 0
        ? <p className={styles.emptyState}>No executive snapshot items were returned for this completed result.</p>
        : <ol className={styles.cardList}>
          {review.executiveSnapshot.items.map((item, index) => <li key={`${item.label}:${index}`}>
            <Card className={[cardStyles.panel, styles.card].join(" ")} component="article" variant="outlined">
              <div className={styles.cardHeading}><h4>{item.label}</h4>
                <StatusChip label={`Item type: ${item.itemType}`} tone="neutral" /></div>
              <p>{item.summary}</p>
              <EvidenceLabels ids={item.evidenceIds} interaction={interaction}
                originKey={`snapshot-${index}`} />
            </Card>
          </li>)}
        </ol>}
      <p className={styles.coverageNote}><strong>Coverage note:</strong> {review.executiveSnapshot.coverageNote}</p>
      <ReviewBackControl idPrefix={idPrefix} section={REVIEW_SECTIONS[0]} />
    </section>

    <section aria-labelledby={`${idPrefix}-scope`}>
      <h3 className={styles.sectionTarget} id={`${idPrefix}-scope`} tabIndex={-1}>Scope and dataset</h3>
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
      <ReviewBackControl idPrefix={idPrefix} section={REVIEW_SECTIONS[1]} />
    </section>

    <section aria-labelledby={`${idPrefix}-competitors`}>
      <h3 className={styles.sectionTarget} id={`${idPrefix}-competitors`} tabIndex={-1}>Competitor summary</h3>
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
            <EvidenceLabels ids={claim.evidenceIds} interaction={interaction}
              originKey={`competitor-claim-${index}`} />
          </Card>
        </li>)}
      </ul>
      <ReviewBackControl idPrefix={idPrefix} section={REVIEW_SECTIONS[2]} />
    </section>

    <section aria-labelledby={`${idPrefix}-themes`}>
      <h3 className={styles.sectionTarget} id={`${idPrefix}-themes`} tabIndex={-1}>Player feedback themes</h3>
      <ul className={styles.cardList}>
        {review.playerFeedbackThemes.map((theme, index) => <li key={`${theme.title}:${index}`}>
          <Card className={[cardStyles.panel, styles.card].join(" ")} component="article" variant="outlined">
            <div className={styles.cardHeading}><h4>{theme.title}</h4><div className={styles.chipRow}>
              <StatusChip label={`Sentiment: ${theme.sentiment}`} tone="neutral" />
              <StatusChip label={`Classification: ${theme.classification}`} tone="info" />
            </div></div>
            <p>{theme.analysis}</p>
            <EvidenceLabels ids={theme.evidenceIds} interaction={interaction}
              originKey={`feedback-theme-${index}`} />
          </Card>
        </li>)}
      </ul>
      <ReviewBackControl idPrefix={idPrefix} section={REVIEW_SECTIONS[3]} />
    </section>

    <section aria-labelledby={`${idPrefix}-findings`}>
      <h3 className={styles.sectionTarget} id={`${idPrefix}-findings`} tabIndex={-1}>Opportunities and risks</h3>
      <div className={styles.findingColumns}>
        <section aria-labelledby={`${idPrefix}-opportunities`}>
          <h4 id={`${idPrefix}-opportunities`}>Opportunities</h4>
          <FindingList emptyMessage="No opportunities were returned for this completed result."
            interaction={interaction} items={review.opportunities} originGroup="opportunity" />
        </section>
        <section aria-labelledby={`${idPrefix}-risks`}>
          <h4 id={`${idPrefix}-risks`}>Risks</h4>
          <FindingList emptyMessage="No risks were returned for this completed result."
            interaction={interaction} items={review.risks} originGroup="risk" />
        </section>
      </div>
      <ReviewBackControl idPrefix={idPrefix} section={REVIEW_SECTIONS[4]} />
    </section>

    <section aria-labelledby={`${idPrefix}-recommendations`}>
      <h3 className={styles.sectionTarget} id={`${idPrefix}-recommendations`} tabIndex={-1}>Recommendation candidates</h3>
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
              <EvidenceLabels ids={candidate.supportingEvidenceIds} interaction={interaction}
                label="Supporting evidence IDs" originKey={`recommendation-${index}`} />
            </Card>
          </li>)}
        </ol>}
      <ReviewBackControl idPrefix={idPrefix} section={REVIEW_SECTIONS[5]} />
    </section>
  </div>;
}

export function StructuredResultReview({ input, idPrefix }: { input: unknown; idPrefix: string }) {
  const parsed = useMemo(() => parseStructuredResultReview(input), [input]);
  const previousInput = useRef(input);
  const [selection, setSelection] = useState<EvidenceSelection | null>(null);
  const openEvidence = useCallback((nextSelection: EvidenceSelection) => {
    setSelection(nextSelection);
  }, []);
  const closeEvidence = useCallback(() => {
    const triggerId = selection?.triggerId;
    setSelection(null);
    if (!triggerId) return;
    const trigger = document.getElementById(triggerId);
    if (trigger instanceof HTMLElement && trigger.isConnected) trigger.focus();
  }, [selection]);

  useEffect(() => {
    if (previousInput.current === input) return;
    previousInput.current = input;
    setSelection(null);
  }, [input]);

  useEffect(() => {
    if (!selection) return;
    const heading = document.getElementById(`${idPrefix}-evidence-inspector-heading`);
    if (heading instanceof HTMLElement && heading.isConnected && !heading.closest("[hidden]")) heading.focus();
  }, [idPrefix, selection]);

  if (parsed.status === "unavailable") {
    return <section aria-labelledby={`${idPrefix}-unavailable`} className={styles.unavailable}>
      <h3 id={`${idPrefix}-unavailable`}>Structured review unavailable</h3>
      <p>The completed result is still available. Raw views and current-response downloads remain available.</p>
    </section>;
  }
  const interaction: EvidenceInteraction = {
    idPrefix,
    selection,
    evidenceById: parsed.review.evidenceById,
    openEvidence,
    closeEvidence
  };
  return <AvailableReview idPrefix={idPrefix} interaction={interaction} review={parsed.review} />;
}
