import Card from "@mui/material/Card";
import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";

import { StatusChip } from "./components/StatusChip";
import {
  RESULT_DECISION_DISPOSITIONS,
  RESULT_DECISION_DISPOSITION_LABELS,
  RESULT_DECISION_NOTE_MAX_LENGTH,
  createEmptyResultDecisionTriageState,
  groupResultDecisionTriage,
  hasMeaningfulResultDecision,
  summarizeResultDecisionTriage,
  type ResultDecisionDisposition,
  type ResultDecisionTriageState
} from "./resultDecisionTriage";
import {
  createResultShortlistKey,
  isResultShortlistKey,
  type ResultShortlistFamily,
  type ResultShortlistKey
} from "./resultShortlist";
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

interface ShortlistInteraction {
  state: ResultDecisionTriageState;
  toggle: (key: ResultShortlistKey, selected: boolean) => void;
  remove: (key: ResultShortlistKey, originToggleId: string) => void;
  clear: () => void;
  updateDisposition: (key: ResultShortlistKey, disposition: ResultDecisionDisposition) => void;
  updateNote: (key: ResultShortlistKey, note: string) => boolean;
}

interface ReviewNavigationInteraction {
  status: string | null;
  openSource: (key: ResultShortlistKey, initiator: HTMLButtonElement) => void;
  returnToShortlist: (key: ResultShortlistKey, initiator: HTMLButtonElement) => void;
}

interface ResultShortlistIdentity {
  family: ResultShortlistFamily;
  index: number;
}

type ReviewNavigationTargetKind = "source-heading" | "shortlist-action";

interface StructuredResultReviewProps {
  input: unknown;
  idPrefix: string;
  decisionTriageState?: ResultDecisionTriageState;
  onDecisionDispositionChange?: (key: ResultShortlistKey, disposition: ResultDecisionDisposition) => void;
  onDecisionNoteChange?: (key: ResultShortlistKey, note: string) => boolean;
  onShortlistToggle?: (key: ResultShortlistKey, selected: boolean) => void;
  onShortlistRemove?: (key: ResultShortlistKey) => void;
  onShortlistClear?: () => void;
  onReviewAvailabilityChange?: (available: boolean) => void;
}

const EMPTY_DECISION_TRIAGE_STATE = createEmptyResultDecisionTriageState();
const NOOP_SHORTLIST_TOGGLE = () => undefined;
const NOOP_SHORTLIST_REMOVE = () => undefined;
const NOOP_SHORTLIST_CLEAR = () => undefined;
const NOOP_DECISION_DISPOSITION = () => undefined;
const NOOP_DECISION_NOTE = () => true;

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

function shortlistToggleId(idPrefix: string, family: ResultShortlistFamily, index: number): string {
  return `${idPrefix}-shortlist-toggle-${family}-${index}`;
}

function shortlistItemContext(family: ResultShortlistFamily, index: number, title: string): string {
  const familyLabel = family === "recommendation" ? "recommendation candidate" : family;
  return `${familyLabel} ${index + 1} "${title}"`;
}

function shortlistSourceActionId(idPrefix: string, family: ResultShortlistFamily, index: number): string {
  return `${idPrefix}-shortlist-source-action-${family}-${index}`;
}

function reviewSourceHeadingId(idPrefix: string, family: ResultShortlistFamily, index: number): string {
  return `${idPrefix}-review-source-heading-${family}-${index}`;
}

function reviewSourceBackId(idPrefix: string, family: ResultShortlistFamily, index: number): string {
  return `${idPrefix}-review-source-back-${family}-${index}`;
}

function parseResultShortlistIdentity(key: ResultShortlistKey): ResultShortlistIdentity | null {
  if (!isResultShortlistKey(key)) return null;
  const separator = key.indexOf(":");
  const family = key.slice(0, separator) as ResultShortlistFamily;
  const index = Number(key.slice(separator + 1));
  return createResultShortlistKey(family, index) === key ? { family, index } : null;
}

function resolveReviewSource(
  review: StructuredResultReviewModel,
  key: ResultShortlistKey
): (ResultShortlistIdentity & { title: string }) | null {
  const identity = parseResultShortlistIdentity(key);
  if (!identity) return null;
  const source = identity.family === "opportunity"
    ? review.opportunities[identity.index]
    : identity.family === "risk"
      ? review.risks[identity.index]
      : review.recommendationCandidates[identity.index];
  return source ? { ...identity, title: source.title } : null;
}

function isVisibleNavigationElement(element: HTMLElement | null): element is HTMLElement {
  return Boolean(element?.isConnected && !element.closest("[hidden]"));
}

function isReviewNavigationTarget(
  element: HTMLElement | null,
  kind: ReviewNavigationTargetKind
): element is HTMLElement {
  if (!isVisibleNavigationElement(element)
    || typeof element.scrollIntoView !== "function"
    || typeof element.focus !== "function") return false;
  if (kind === "source-heading") {
    return /^H[1-6]$/.test(element.tagName) && element.getAttribute("tabindex") === "-1";
  }
  return element instanceof HTMLButtonElement && element.type === "button" && !element.disabled;
}

function focusNavigationFallback(initiator: HTMLButtonElement, fallbackId: string): void {
  const fallback = document.getElementById(fallbackId);
  const candidates: Array<HTMLElement | null> = [initiator, fallback];
  for (const candidate of candidates) {
    if (!isVisibleNavigationElement(candidate)) continue;
    const focusable = candidate instanceof HTMLButtonElement
      ? candidate.type === "button" && !candidate.disabled
      : candidate.getAttribute("tabindex") === "-1";
    if (!focusable) continue;
    if (document.activeElement === candidate) return;
    try {
      candidate.focus({ preventScroll: true });
    } catch {
      continue;
    }
    if (document.activeElement === candidate) return;
  }
}

function moveReviewFocus({ target, kind, initiator, fallbackId }: {
  target: HTMLElement | null;
  kind: ReviewNavigationTargetKind;
  initiator: HTMLButtonElement;
  fallbackId: string;
}): boolean {
  if (isReviewNavigationTarget(target, kind)) {
    try {
      target.scrollIntoView({ behavior: "auto", block: "start" });
      if (!isReviewNavigationTarget(target, kind)) throw new Error("Navigation target changed");
      target.focus({ preventScroll: true });
      if (document.activeElement === target) return true;
    } catch {
      // The component-local status below reports the stopped navigation without exposing diagnostics.
    }
  }
  focusNavigationFallback(initiator, fallbackId);
  return false;
}

function ShortlistToggle({ family, index, title, idPrefix, interaction }: {
  family: ResultShortlistFamily;
  index: number;
  title: string;
  idPrefix: string;
  interaction: ShortlistInteraction;
}) {
  const key = createResultShortlistKey(family, index);
  if (!key) return null;
  const checked = interaction.state.shortlistSelection.has(key);
  const decision = interaction.state.decisionByKey.get(key);
  const destructive = checked && decision ? hasMeaningfulResultDecision(decision) : false;
  const context = shortlistItemContext(family, index, title);
  const accessibleName = checked
    ? `Remove ${context} from Analyst shortlist${destructive
      ? " and discard its current-response disposition and analyst note"
      : ""}`
    : `Add ${context} to Analyst shortlist`;
  return <label className={styles.shortlistToggle}>
    <input
      aria-label={accessibleName}
      checked={checked}
      id={shortlistToggleId(idPrefix, family, index)}
      onChange={(event) => interaction.toggle(key, event.currentTarget.checked)}
      type="checkbox"
    />
    <span>Analyst shortlist</span>
  </label>;
}

function ReviewSourceBackControl({ family, index, title, idPrefix, navigation, shortlistInteraction }: {
  family: ResultShortlistFamily;
  index: number;
  title: string;
  idPrefix: string;
  navigation: ReviewNavigationInteraction;
  shortlistInteraction: ShortlistInteraction;
}) {
  const key = createResultShortlistKey(family, index);
  if (!key || !shortlistInteraction.state.shortlistSelection.has(key)) return null;
  const context = shortlistItemContext(family, index, title);
  return <button
    aria-label={`Back to shortlist decision for ${context}`}
    className={styles.sourceBack}
    id={reviewSourceBackId(idPrefix, family, index)}
    onClick={(event) => navigation.returnToShortlist(key, event.currentTarget)}
    type="button"
  >Back to shortlist decision</button>;
}

function AnalystShortlist({ review, idPrefix, interaction, navigation }: {
  review: StructuredResultReviewModel;
  idPrefix: string;
  interaction: ShortlistInteraction;
  navigation: ReviewNavigationInteraction;
}) {
  const [noteErrors, setNoteErrors] = useState<ReadonlyMap<ResultShortlistKey, string>>(
    () => new Map<ResultShortlistKey, string>()
  );
  const groups = groupResultDecisionTriage(review, interaction.state);
  const summary = summarizeResultDecisionTriage(review, interaction.state);
  const hasDecisions = groups.some((group) => group.items.some((item) =>
    hasMeaningfulResultDecision(item.decision)
  ));
  const headingId = `${idPrefix}-shortlist-heading`;

  useEffect(() => {
    setNoteErrors((current) => {
      const retained = [...current].filter(([key]) => interaction.state.shortlistSelection.has(key));
      return retained.length === current.size ? current : new Map(retained);
    });
  }, [interaction.state.shortlistSelection]);

  function updateNote(key: ResultShortlistKey, note: string): void {
    const accepted = interaction.updateNote(key, note);
    setNoteErrors((current) => {
      const next = new Map(current);
      if (accepted) next.delete(key);
      else next.set(key, "Analyst note must be 500 characters or fewer; the previous valid note was kept.");
      return next;
    });
  }

  const clearLabel = hasDecisions
    ? "Clear all shortlisted items and discard current-response dispositions and analyst notes"
    : undefined;
  return <section aria-labelledby={headingId} className={styles.shortlistSummary}>
    <div className={styles.shortlistHeading}>
      <div>
        <h3 id={headingId} tabIndex={-1}>Analyst shortlist</h3>
        <p aria-live="polite" className={styles.shortlistCount}>
          {summary.selected} selected, {summary.assessed} assessed, {summary.notAssessed} not assessed
        </p>
      </div>
      <button aria-label={clearLabel} disabled={summary.selected === 0}
        onClick={interaction.clear} type="button">
        {hasDecisions ? "Clear all and discard decisions" : "Clear all"}
      </button>
    </div>
    <p className={styles.boundaryNote}>
      This is analyst-owned triage for the current response only. It is not saved, is not part of the analysis,
      and does not change evidence, exports, downloads, saved records, or analyzer output. “Hold for later review”
      does not create a durable queue. Refresh, remount, or a new successful response clears this state.
    </p>
    {navigation.status ? <p aria-live="polite" className={styles.navigationStatus} role="status">
      {navigation.status}
    </p> : null}
    <div className={styles.shortlistGroups}>
      {groups.map((group) => <section aria-labelledby={`${idPrefix}-shortlist-${group.family}`}
        className={styles.shortlistGroup} key={group.family}>
        <h4 id={`${idPrefix}-shortlist-${group.family}`}>{group.label}</h4>
        {group.items.length === 0
          ? <p className={styles.emptyState}>No selected {group.label.toLowerCase()}.</p>
          : <ul aria-label={`Selected ${group.label.toLowerCase()}`} className={styles.shortlistItems}>
            {group.items.map((item) => {
              const context = shortlistItemContext(item.family, item.index, item.title);
              const dispositionId = `${idPrefix}-decision-disposition-${item.family}-${item.index}`;
              const noteId = `${idPrefix}-decision-note-${item.family}-${item.index}`;
              const noteHelperId = `${noteId}-helper`;
              const noteCounterId = `${noteId}-counter`;
              const noteErrorId = `${noteId}-error`;
              const noteError = noteErrors.get(item.key);
              const destructive = hasMeaningfulResultDecision(item.decision);
              return <li className={styles.decisionItem} key={item.key}>
                <div className={styles.decisionItemHeading}>
                  <div>
                    <h5>{item.title}</h5>
                    <p>{context[0].toUpperCase() + context.slice(1)}</p>
                  </div>
                  <div className={styles.decisionItemActions}>
                    <button
                      aria-label={`Review source item for ${context}`}
                      className={styles.sourceNavigation}
                      id={shortlistSourceActionId(idPrefix, item.family, item.index)}
                      onClick={(event) => navigation.openSource(item.key, event.currentTarget)}
                      type="button"
                    >Review source item</button>
                    <button
                      aria-label={`Remove ${context} from Analyst shortlist${destructive
                        ? " and discard its current-response disposition and analyst note"
                        : ""}`}
                      id={`${idPrefix}-shortlist-remove-${item.family}-${item.index}`}
                      onClick={() => interaction.remove(
                        item.key,
                        shortlistToggleId(idPrefix, item.family, item.index)
                      )}
                      type="button"
                    >{destructive ? "Remove and discard decision" : "Remove"}</button>
                  </div>
                </div>
                <div className={styles.decisionField}>
                  <label htmlFor={dispositionId}>Disposition for {context}</label>
                  <select id={dispositionId} onChange={(event) => interaction.updateDisposition(
                    item.key,
                    event.currentTarget.value as ResultDecisionDisposition
                  )} value={item.decision.disposition}>
                    {RESULT_DECISION_DISPOSITIONS.map((disposition) => <option key={disposition}
                      value={disposition}>{RESULT_DECISION_DISPOSITION_LABELS[disposition]}</option>)}
                  </select>
                </div>
                <div className={styles.decisionField}>
                  <label htmlFor={noteId}>Analyst note for {context} (optional)</label>
                  <textarea
                    aria-describedby={`${noteHelperId} ${noteCounterId}${noteError ? ` ${noteErrorId}` : ""}`}
                    aria-invalid={Boolean(noteError)}
                    id={noteId}
                    maxLength={RESULT_DECISION_NOTE_MAX_LENGTH}
                    onChange={(event) => updateNote(item.key, event.currentTarget.value)}
                    rows={4}
                    value={item.decision.note}
                  />
                  <div className={styles.noteMeta}>
                    <p id={noteHelperId}>Current response only. Not saved. Not part of the analysis. Maximum 500 characters.</p>
                    <p id={noteCounterId}>{item.decision.note.length} / 500</p>
                  </div>
                  {noteError ? <p className={styles.noteError} id={noteErrorId}>{noteError}</p> : null}
                </div>
              </li>;
            })}
          </ul>}
      </section>)}
    </div>
  </section>;
}

function FindingList({
  items,
  emptyMessage,
  interaction,
  navigation,
  originGroup,
  idPrefix,
  shortlistInteraction
}: {
  items: OpportunityRiskReviewItem[];
  emptyMessage: string;
  interaction: EvidenceInteraction;
  navigation: ReviewNavigationInteraction;
  originGroup: "opportunity" | "risk";
  idPrefix: string;
  shortlistInteraction: ShortlistInteraction;
}) {
  if (items.length === 0) return <p className={styles.emptyState}>{emptyMessage}</p>;
  return <ul className={styles.cardList}>
    {items.map((item, index) => <li key={`${originGroup}:${index}`}>
      <Card className={[cardStyles.panel, styles.card].join(" ")} component="article" variant="outlined">
        <div className={styles.cardHeading}><h5 className={styles.sourceHeading}
          id={reviewSourceHeadingId(idPrefix, originGroup, index)} tabIndex={-1}>{item.title}</h5>
          <div className={styles.chipRow}>
            <StatusChip label={`Classification: ${item.classification}`} tone="info" />
            <ShortlistToggle family={originGroup} idPrefix={idPrefix} index={index}
              interaction={shortlistInteraction} title={item.title} />
          </div></div>
        <p>{item.analysis}</p>
        <EvidenceLabels ids={item.evidenceIds} interaction={interaction}
          originKey={`${originGroup}-${index}`} />
        <ReviewSourceBackControl family={originGroup} idPrefix={idPrefix} index={index}
          navigation={navigation} shortlistInteraction={shortlistInteraction} title={item.title} />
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

function AvailableReview({ review, idPrefix, interaction, navigation, shortlistInteraction }: {
  review: StructuredResultReviewModel;
  idPrefix: string;
  interaction: EvidenceInteraction;
  navigation: ReviewNavigationInteraction;
  shortlistInteraction: ShortlistInteraction;
}) {
  return <div className={styles.review}>
    <ReviewIndex idPrefix={idPrefix} />
    <AnalystShortlist idPrefix={idPrefix} interaction={shortlistInteraction}
      navigation={navigation} review={review} />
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
            idPrefix={idPrefix} interaction={interaction} items={review.opportunities}
            navigation={navigation} originGroup="opportunity" shortlistInteraction={shortlistInteraction} />
        </section>
        <section aria-labelledby={`${idPrefix}-risks`}>
          <h4 id={`${idPrefix}-risks`}>Risks</h4>
          <FindingList emptyMessage="No risks were returned for this completed result."
            idPrefix={idPrefix} interaction={interaction} items={review.risks}
            navigation={navigation} originGroup="risk" shortlistInteraction={shortlistInteraction} />
        </section>
      </div>
      <ReviewBackControl idPrefix={idPrefix} section={REVIEW_SECTIONS[4]} />
    </section>

    <section aria-labelledby={`${idPrefix}-recommendations`}>
      <h3 className={styles.sectionTarget} id={`${idPrefix}-recommendations`} tabIndex={-1}>Recommendation candidates</h3>
      {review.recommendationCandidates.length === 0
        ? <p className={styles.emptyState}>No recommendation candidates were returned for this completed result.</p>
        : <ol className={styles.cardList}>
          {review.recommendationCandidates.map((candidate, index) => <li key={`recommendation:${index}`}>
            <Card className={[cardStyles.panel, styles.card].join(" ")} component="article" variant="outlined">
              <div className={styles.cardHeading}><h4 className={styles.sourceHeading}
                id={reviewSourceHeadingId(idPrefix, "recommendation", index)} tabIndex={-1}>{candidate.title}</h4>
                <div className={styles.chipRow}>
                  <StatusChip label={`Type: ${candidate.recommendationType}`} tone="neutral" />
                  <StatusChip label={`Classification: ${candidate.classification}`} tone="info" />
                  <ShortlistToggle family="recommendation" idPrefix={idPrefix} index={index}
                    interaction={shortlistInteraction} title={candidate.title} />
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
              <ReviewSourceBackControl family="recommendation" idPrefix={idPrefix} index={index}
                navigation={navigation} shortlistInteraction={shortlistInteraction} title={candidate.title} />
            </Card>
          </li>)}
        </ol>}
      <ReviewBackControl idPrefix={idPrefix} section={REVIEW_SECTIONS[5]} />
    </section>
  </div>;
}

export function StructuredResultReview({
  input,
  idPrefix,
  decisionTriageState = EMPTY_DECISION_TRIAGE_STATE,
  onDecisionDispositionChange = NOOP_DECISION_DISPOSITION,
  onDecisionNoteChange = NOOP_DECISION_NOTE,
  onShortlistToggle = NOOP_SHORTLIST_TOGGLE,
  onShortlistRemove = NOOP_SHORTLIST_REMOVE,
  onShortlistClear = NOOP_SHORTLIST_CLEAR,
  onReviewAvailabilityChange
}: StructuredResultReviewProps) {
  const parsed = useMemo(() => parseStructuredResultReview(input), [input]);
  const previousInput = useRef(input);
  const pendingShortlistFocus = useRef<{ targetId: string; fallbackId: string } | null>(null);
  const [selection, setSelection] = useState<EvidenceSelection | null>(null);
  const [navigationStatus, setNavigationStatus] = useState<string | null>(null);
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
  const removeShortlistItem = useCallback((key: ResultShortlistKey, originToggleId: string) => {
    pendingShortlistFocus.current = {
      targetId: originToggleId,
      fallbackId: `${idPrefix}-shortlist-heading`
    };
    onShortlistRemove(key);
  }, [idPrefix, onShortlistRemove]);
  const clearShortlist = useCallback(() => {
    pendingShortlistFocus.current = {
      targetId: `${idPrefix}-shortlist-heading`,
      fallbackId: `${idPrefix}-shortlist-heading`
    };
    onShortlistClear();
  }, [idPrefix, onShortlistClear]);
  const openReviewSource = useCallback((key: ResultShortlistKey, initiator: HTMLButtonElement) => {
    const source = parsed.status === "available" ? resolveReviewSource(parsed.review, key) : null;
    const selected = source ? decisionTriageState.shortlistSelection.has(key) : false;
    const target = source && selected
      ? document.getElementById(reviewSourceHeadingId(idPrefix, source.family, source.index))
      : null;
    const moved = moveReviewFocus({
      target,
      kind: "source-heading",
      initiator,
      fallbackId: `${idPrefix}-shortlist-heading`
    });
    setNavigationStatus(moved && source
      ? `Opened source item for ${shortlistItemContext(source.family, source.index, source.title)}.`
      : "Navigation stopped. The requested source item is unavailable in the current Structured Review.");
  }, [decisionTriageState.shortlistSelection, idPrefix, parsed]);
  const returnToShortlist = useCallback((key: ResultShortlistKey, initiator: HTMLButtonElement) => {
    const source = parsed.status === "available" ? resolveReviewSource(parsed.review, key) : null;
    const selected = source ? decisionTriageState.shortlistSelection.has(key) : false;
    const target = source && selected
      ? document.getElementById(shortlistSourceActionId(idPrefix, source.family, source.index))
      : null;
    const moved = moveReviewFocus({
      target,
      kind: "shortlist-action",
      initiator,
      fallbackId: `${idPrefix}-shortlist-heading`
    });
    setNavigationStatus(moved && source
      ? `Returned to shortlist decision for ${shortlistItemContext(source.family, source.index, source.title)}.`
      : "Navigation stopped. The matching shortlist decision is unavailable in the current Structured Review.");
  }, [decisionTriageState.shortlistSelection, idPrefix, parsed]);

  useEffect(() => {
    if (previousInput.current === input) return;
    previousInput.current = input;
    pendingShortlistFocus.current = null;
    setSelection(null);
    setNavigationStatus(null);
  }, [input]);

  useEffect(() => {
    if (!selection) return;
    const heading = document.getElementById(`${idPrefix}-evidence-inspector-heading`);
    if (heading instanceof HTMLElement && heading.isConnected && !heading.closest("[hidden]")) heading.focus();
  }, [idPrefix, selection]);

  useEffect(() => {
    onReviewAvailabilityChange?.(parsed.status === "available");
  }, [onReviewAvailabilityChange, parsed.status]);

  useEffect(() => {
    const pending = pendingShortlistFocus.current;
    if (!pending) return;
    pendingShortlistFocus.current = null;
    const target = document.getElementById(pending.targetId);
    const fallback = document.getElementById(pending.fallbackId);
    if (target instanceof HTMLElement && target.isConnected && !target.closest("[hidden]")) target.focus();
    else if (fallback instanceof HTMLElement && fallback.isConnected && !fallback.closest("[hidden]")) fallback.focus();
  }, [decisionTriageState.shortlistSelection]);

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
  const shortlistInteraction: ShortlistInteraction = {
    state: decisionTriageState,
    toggle: onShortlistToggle,
    remove: removeShortlistItem,
    clear: clearShortlist,
    updateDisposition: onDecisionDispositionChange,
    updateNote: onDecisionNoteChange
  };
  const navigation: ReviewNavigationInteraction = {
    status: navigationStatus,
    openSource: openReviewSource,
    returnToShortlist
  };
  return <AvailableReview idPrefix={idPrefix} interaction={interaction} navigation={navigation}
    review={parsed.review} shortlistInteraction={shortlistInteraction} />;
}
