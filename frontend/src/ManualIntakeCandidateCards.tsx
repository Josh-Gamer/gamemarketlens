import Button from "@mui/material/Button";
import Card from "@mui/material/Card";
import CardContent from "@mui/material/CardContent";
import Checkbox from "@mui/material/Checkbox";
import Divider from "@mui/material/Divider";
import FormControl from "@mui/material/FormControl";
import FormControlLabel from "@mui/material/FormControlLabel";
import FormHelperText from "@mui/material/FormHelperText";
import InputLabel from "@mui/material/InputLabel";
import MenuItem from "@mui/material/MenuItem";
import Select from "@mui/material/Select";
import TextField from "@mui/material/TextField";
import Typography from "@mui/material/Typography";
import type { ReactNode } from "react";

import { StatusChip } from "./components/StatusChip";
import {
  missingCompetitorMappingFields,
  missingFeedbackMappingFields,
  type CompetitorMappingCandidate,
  type FeedbackMappingCandidate,
  type ManualIntakeReviewState
} from "./manualIntake";
import styles from "./styles/manual-intake-candidate-cards.module.css";
import buttonStyles from "./styles/shared/button.module.css";
import cardStyles from "./styles/shared/card.module.css";

const REVIEW_OPTIONS: ReadonlyArray<[ManualIntakeReviewState, string]> = [
  ["candidate", "Candidate"],
  ["approved_for_mapping", "Approved for mapping"],
  ["deferred", "Deferred"],
  ["excluded", "Excluded"]
];

type NoteUpdate = Partial<Pick<
  CompetitorMappingCandidate,
  "provenance_note" | "boundary_reuse_note" | "review_note" | "decision_reason"
>>;

function reviewStateLabel(state: ManualIntakeReviewState): string {
  const option = REVIEW_OPTIONS.find(([value]) => value === state);
  return option?.[1] ?? state;
}

function mappingReadinessMessage(
  state: ManualIntakeReviewState,
  missingFields: string[]
): string {
  if (state === "candidate") return "Not selected for mapping.";
  if (state === "approved_for_mapping") {
    return missingFields.length
      ? `Approved for mapping — missing: ${missingFields.join(", ")}.`
      : "Approved for mapping — ready for handoff.";
  }
  if (state === "deferred") return "Deferred — not included in handoff.";
  return "Excluded — not included in handoff.";
}

function CandidateFieldGrid({ children }: { children: ReactNode }) {
  return <div className={styles.fieldGrid}>{children}</div>;
}

function CandidateReviewControl({
  candidateId,
  prefix,
  state,
  onChange
}: {
  candidateId: string;
  prefix: string;
  state: ManualIntakeReviewState;
  onChange: (state: ManualIntakeReviewState) => void;
}) {
  const selectId = `${candidateId}-review-state`;
  const labelId = `${selectId}-label`;
  const helperId = `${selectId}-helper`;

  return (
    <FormControl className={styles.field} size="small">
      <InputLabel id={labelId}>Review state</InputLabel>
      <Select
        aria-describedby={helperId}
        aria-label={`${prefix} review state`}
        id={selectId}
        label="Review state"
        MenuProps={{ transitionDuration: 0 }}
        onChange={(event) => onChange(event.target.value as ManualIntakeReviewState)}
        value={state}
      >
        {REVIEW_OPTIONS.map(([value, label]) => (
          <MenuItem key={value} value={value}>{label}</MenuItem>
        ))}
      </Select>
      <FormHelperText id={helperId}>
        Approved for mapping controls inclusion in the generated CSV only. It is not evidence acceptance.
      </FormHelperText>
    </FormControl>
  );
}

function CandidateNotes({
  prefix,
  candidate,
  onChange
}: {
  prefix: string;
  candidate: CompetitorMappingCandidate | FeedbackMappingCandidate;
  onChange: (update: NoteUpdate) => void;
}) {
  return (
    <div className={styles.noteGrid}>
      <TextField
        className={[styles.field, styles.multiline].join(" ")}
        id={`${candidate.id}-provenance-note`}
        label="Provenance note (optional)"
        minRows={3}
        multiline
        onChange={(event) => onChange({ provenance_note: event.target.value })}
        slotProps={{ htmlInput: { "aria-label": `${prefix} provenance note` } }}
        value={candidate.provenance_note}
      />
      <TextField
        className={[styles.field, styles.multiline].join(" ")}
        id={`${candidate.id}-boundary-reuse-note`}
        label="Boundary / reuse note (optional)"
        minRows={3}
        multiline
        onChange={(event) => onChange({ boundary_reuse_note: event.target.value })}
        slotProps={{ htmlInput: { "aria-label": `${prefix} boundary or reuse note` } }}
        value={candidate.boundary_reuse_note}
      />
      <TextField
        className={[styles.field, styles.multiline].join(" ")}
        id={`${candidate.id}-review-note`}
        label="Review note (optional)"
        minRows={3}
        multiline
        onChange={(event) => onChange({ review_note: event.target.value })}
        slotProps={{ htmlInput: { "aria-label": `${prefix} review note` } }}
        value={candidate.review_note}
      />
      <TextField
        className={[styles.field, styles.multiline].join(" ")}
        id={`${candidate.id}-decision-reason`}
        label="Deferral / exclusion reason (optional; for Deferred or Excluded decisions only)"
        minRows={3}
        multiline
        onChange={(event) => onChange({ decision_reason: event.target.value })}
        slotProps={{
          htmlInput: { "aria-label": `${prefix} deferral or exclusion reason` }
        }}
        value={candidate.decision_reason}
      />
      <Typography className={styles.noteBoundary} component="p">
        Analyst-only notes are optional, stay in this volatile workbench, and are excluded from generated files. Changing review state does not clear existing note values.
      </Typography>
    </div>
  );
}

function CandidateCardShell({
  candidateId,
  candidateType,
  index,
  isCollapsed,
  missingFields,
  primaryLabel,
  reviewState,
  selected,
  children,
  onRemove,
  onSelectionChange,
  onToggle
}: {
  candidateId: string;
  candidateType: "Competitor" | "Feedback";
  index: number;
  isCollapsed: boolean;
  missingFields: string[];
  primaryLabel: string;
  reviewState: ManualIntakeReviewState;
  selected: boolean;
  children: ReactNode;
  onRemove: () => void;
  onSelectionChange: (selected: boolean) => void;
  onToggle: () => void;
}) {
  const prefix = `${candidateType} candidate ${index + 1}`;
  const detailsId = `${candidateId}-details`;
  const readiness = mappingReadinessMessage(reviewState, missingFields);
  const approvedAndIncomplete =
    reviewState === "approved_for_mapping" && missingFields.length > 0;

  return (
    <Card
      className={[cardStyles.panel, styles.card].join(" ")}
      component="fieldset"
    >
      <legend className={styles.legend}>{prefix}</legend>
      <CardContent className={styles.content}>
        <div className={styles.heading}>
          <div className={styles.identity}>
            <StatusChip
              label={reviewStateLabel(reviewState)}
              tone={reviewState === "approved_for_mapping" ? "success" : "neutral"}
            />
            <Typography className={styles.primaryHeading} component="h3" variant="h3">
              {primaryLabel}
            </Typography>
          </div>
          <FormControlLabel
            className={styles.selection}
            control={<Checkbox
              checked={selected}
              id={`${candidateId}-selected`}
              onChange={(event) => onSelectionChange(event.target.checked)}
            />}
            label={`Select ${prefix}`}
          />
          <div className={styles.actions}>
            <Button
              aria-controls={detailsId}
              aria-expanded={!isCollapsed}
              aria-label={`${isCollapsed ? "Expand" : "Collapse"} ${prefix.toLowerCase()}`}
              className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
              onClick={onToggle}
              type="button"
            >
              {isCollapsed ? "Expand" : "Collapse"}
            </Button>
            <Button
              aria-label={`Remove ${prefix.toLowerCase()}`}
              className={buttonStyles.button}
              color="error"
              onClick={onRemove}
              type="button"
              variant="outlined"
            >
              Remove {prefix.toLowerCase()}
            </Button>
          </div>
        </div>
        {isCollapsed ? (
          <div
            aria-label={`${prefix} summary`}
            className={styles.summary}
            role="group"
          >
            <strong>{primaryLabel}</strong>
            <span>Original card: {prefix}</span>
            <span>Candidate type: {candidateType}</span>
            <span>Review state: {reviewStateLabel(reviewState)}</span>
            <span>Mapping readiness: {readiness}</span>
          </div>
        ) : null}
        <div className={styles.details} hidden={isCollapsed} id={detailsId}>
          {children}
          <Typography
            className={[
              styles.readiness,
              approvedAndIncomplete ? styles.incomplete : ""
            ].filter(Boolean).join(" ")}
            component="p"
          >
            {readiness}
          </Typography>
        </div>
      </CardContent>
    </Card>
  );
}

export function CompetitorCandidateCard({
  candidate,
  index,
  isCollapsed,
  selected,
  onChange,
  onRemove,
  onSelectionChange,
  onToggle
}: {
  candidate: CompetitorMappingCandidate;
  index: number;
  isCollapsed: boolean;
  selected: boolean;
  onChange: (update: Partial<CompetitorMappingCandidate>) => void;
  onRemove: () => void;
  onSelectionChange: (selected: boolean) => void;
  onToggle: () => void;
}) {
  const prefix = `Competitor candidate ${index + 1}`;
  const missingFields = missingCompetitorMappingFields(candidate);
  const approvedAndIncomplete =
    candidate.review_state === "approved_for_mapping" && missingFields.length > 0;
  const sourceUrlHelperId = `${candidate.id}-source-url-helper`;

  return (
    <CandidateCardShell
      candidateId={candidate.id}
      candidateType="Competitor"
      index={index}
      isCollapsed={isCollapsed}
      missingFields={missingFields}
      onRemove={onRemove}
      onSelectionChange={onSelectionChange}
      onToggle={onToggle}
      primaryLabel={candidate.name.trim() || "Unnamed competitor"}
      reviewState={candidate.review_state}
      selected={selected}
    >
      <CandidateFieldGrid>
        <TextField
          className={styles.field}
          error={approvedAndIncomplete && missingFields.includes("Name")}
          id={`${candidate.id}-name`}
          label="Name (required)"
          onChange={(event) => onChange({ name: event.target.value })}
          slotProps={{ htmlInput: { "aria-label": `${prefix} name` } }}
          value={candidate.name}
        />
        <TextField
          className={styles.field}
          error={approvedAndIncomplete && missingFields.includes("Genre")}
          id={`${candidate.id}-genre`}
          label="Genre (required)"
          onChange={(event) => onChange({ genre: event.target.value })}
          slotProps={{ htmlInput: { "aria-label": `${prefix} genre` } }}
          value={candidate.genre}
        />
        <TextField
          className={[styles.field, styles.multiline].join(" ")}
          error={approvedAndIncomplete && missingFields.includes("Platforms")}
          id={`${candidate.id}-platforms`}
          label="Platforms (required; one value per line)"
          minRows={3}
          multiline
          onChange={(event) => onChange({ platforms: event.target.value })}
          slotProps={{ htmlInput: { "aria-label": `${prefix} platforms` } }}
          value={candidate.platforms}
        />
        <TextField
          className={[styles.field, styles.multiline].join(" ")}
          error={approvedAndIncomplete && missingFields.includes("Positioning")}
          id={`${candidate.id}-positioning`}
          label="Positioning (required)"
          minRows={3}
          multiline
          onChange={(event) => onChange({ positioning: event.target.value })}
          slotProps={{ htmlInput: { "aria-label": `${prefix} positioning` } }}
          value={candidate.positioning}
        />
        <TextField
          className={[styles.field, styles.multiline].join(" ")}
          error={approvedAndIncomplete && missingFields.includes("Differentiators")}
          id={`${candidate.id}-differentiators`}
          label="Differentiators (required; one value per line)"
          minRows={3}
          multiline
          onChange={(event) => onChange({ differentiators: event.target.value })}
          slotProps={{ htmlInput: { "aria-label": `${prefix} differentiators` } }}
          value={candidate.differentiators}
        />
        <TextField
          className={styles.field}
          error={approvedAndIncomplete && missingFields.includes("Source label")}
          id={`${candidate.id}-source-label`}
          label="Source label (required)"
          onChange={(event) => onChange({ source_label: event.target.value })}
          slotProps={{ htmlInput: { "aria-label": `${prefix} source label` } }}
          value={candidate.source_label}
        />
        <TextField
          className={styles.field}
          error={approvedAndIncomplete && missingFields.includes("Source URL")}
          helperText="Required for competitor mapping metadata. The URL is not fetched or validated."
          id={`${candidate.id}-source-url`}
          label="Source URL (required)"
          onChange={(event) => onChange({ source_url: event.target.value })}
          slotProps={{
            formHelperText: { id: sourceUrlHelperId },
            htmlInput: {
              "aria-describedby": sourceUrlHelperId,
              "aria-label": `${prefix} source URL`
            }
          }}
          value={candidate.source_url}
        />
        <TextField
          className={styles.field}
          id={`${candidate.id}-source-type`}
          label="Source type (optional)"
          onChange={(event) => onChange({ source_type: event.target.value })}
          slotProps={{ htmlInput: { "aria-label": `${prefix} source type` } }}
          value={candidate.source_type}
        />
        <CandidateReviewControl
          candidateId={candidate.id}
          onChange={(review_state) => onChange({ review_state })}
          prefix={prefix}
          state={candidate.review_state}
        />
      </CandidateFieldGrid>
      <Divider />
      <CandidateNotes candidate={candidate} onChange={onChange} prefix={prefix} />
    </CandidateCardShell>
  );
}

export function FeedbackCandidateCard({
  candidate,
  index,
  isCollapsed,
  selected,
  onChange,
  onRemove,
  onSelectionChange,
  onToggle
}: {
  candidate: FeedbackMappingCandidate;
  index: number;
  isCollapsed: boolean;
  selected: boolean;
  onChange: (update: Partial<FeedbackMappingCandidate>) => void;
  onRemove: () => void;
  onSelectionChange: (selected: boolean) => void;
  onToggle: () => void;
}) {
  const prefix = `Feedback candidate ${index + 1}`;
  const missingFields = missingFeedbackMappingFields(candidate);
  const approvedAndIncomplete =
    candidate.review_state === "approved_for_mapping" && missingFields.length > 0;

  return (
    <CandidateCardShell
      candidateId={candidate.id}
      candidateType="Feedback"
      index={index}
      isCollapsed={isCollapsed}
      missingFields={missingFields}
      onRemove={onRemove}
      onSelectionChange={onSelectionChange}
      onToggle={onToggle}
      primaryLabel={candidate.source_label.trim() || "Unnamed feedback source"}
      reviewState={candidate.review_state}
      selected={selected}
    >
      <CandidateFieldGrid>
        <TextField
          className={styles.field}
          error={approvedAndIncomplete && missingFields.includes("Source label")}
          id={`${candidate.id}-source-label`}
          label="Source label (required)"
          onChange={(event) => onChange({ source_label: event.target.value })}
          slotProps={{ htmlInput: { "aria-label": `${prefix} source label` } }}
          value={candidate.source_label}
        />
        <TextField
          className={styles.field}
          id={`${candidate.id}-source-url`}
          label="Source URL (optional)"
          onChange={(event) => onChange({ source_url: event.target.value })}
          slotProps={{ htmlInput: { "aria-label": `${prefix} source URL` } }}
          value={candidate.source_url}
        />
        <TextField
          className={styles.field}
          id={`${candidate.id}-source-type`}
          label="Source type (optional)"
          onChange={(event) => onChange({ source_type: event.target.value })}
          slotProps={{ htmlInput: { "aria-label": `${prefix} source type` } }}
          value={candidate.source_type}
        />
        <TextField
          className={[styles.field, styles.multiline, styles.wide].join(" ")}
          error={approvedAndIncomplete && missingFields.includes("Feedback")}
          id={`${candidate.id}-feedback`}
          label="Feedback (required)"
          minRows={4}
          multiline
          onChange={(event) => onChange({ feedback: event.target.value })}
          slotProps={{ htmlInput: { "aria-label": `${prefix} feedback` } }}
          value={candidate.feedback}
        />
        <CandidateReviewControl
          candidateId={candidate.id}
          onChange={(review_state) => onChange({ review_state })}
          prefix={prefix}
          state={candidate.review_state}
        />
      </CandidateFieldGrid>
      <Divider />
      <CandidateNotes candidate={candidate} onChange={onChange} prefix={prefix} />
    </CandidateCardShell>
  );
}
