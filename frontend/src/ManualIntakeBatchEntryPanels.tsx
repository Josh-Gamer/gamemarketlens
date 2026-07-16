import Alert from "@mui/material/Alert";
import Button from "@mui/material/Button";
import Card from "@mui/material/Card";
import TextField from "@mui/material/TextField";
import Typography from "@mui/material/Typography";
import type { RefObject } from "react";

import {
  MAX_COMPETITOR_BATCH_RECORDS,
  MAX_FEEDBACK_BATCH_RECORDS,
  type CompetitorBatchParseError,
  type FeedbackBatchParseError
} from "./manualIntake";
import styles from "./styles/manual-intake-batch.module.css";
import buttonStyles from "./styles/shared/button.module.css";

interface BatchError {
  code: string;
  lineNumber: number | null;
  message: string;
}

function BatchErrorSummary({
  errors,
  id,
  instruction,
  title,
  errorSummaryRef
}: {
  errors: ReadonlyArray<BatchError>;
  id: string;
  instruction: string;
  title: string;
  errorSummaryRef: RefObject<HTMLDivElement | null>;
}) {
  if (errors.length === 0) return null;
  return (
    <Alert
      className={styles.errorSummary}
      id={id}
      ref={errorSummaryRef}
      role="alert"
      severity="error"
      tabIndex={-1}
    >
      <Typography component="h4" variant="h3">{title}</Typography>
      <Typography component="p">{instruction}</Typography>
      <ul>
        {errors.map((error, index) => (
          <li key={`${error.code}:${error.lineNumber ?? "batch"}:${index}`}>
            {error.lineNumber === null ? "Batch" : `Line ${error.lineNumber}`}: {error.message}
          </li>
        ))}
      </ul>
    </Alert>
  );
}

export function CompetitorBatchEntryPanel({
  text,
  errors,
  statusMessage,
  errorSummaryRef,
  onSubmit,
  onTextChange
}: {
  text: string;
  errors: CompetitorBatchParseError[];
  statusMessage: string;
  errorSummaryRef: RefObject<HTMLDivElement | null>;
  onSubmit: () => void;
  onTextChange: (value: string) => void;
}) {
  const helpId = "competitor-batch-help";
  const errorId = "competitor-batch-errors";
  const describedBy = errors.length ? `${helpId} ${errorId}` : helpId;
  return (
    <Card
      aria-labelledby="competitor-batch-heading"
      className={styles.panel}
      component="section"
    >
      <Typography component="h3" id="competitor-batch-heading" variant="h3">
        Create competitor candidates in a batch
      </Typography>
      <div className={styles.help} id={helpId}>
        <Typography component="p">
          Copy 7 or 8 spreadsheet columns and paste one non-empty record per line in this exact
          order: <code>Name, Genre, Platforms, Positioning, Differentiators, Source label,
          Source URL</code>, then optional <code>Source type</code> as column 8.
        </Typography>
        <Typography component="p">
          Do not include a header row. Columns must be separated by real tabs. Use a literal
          <code>;</code> between Platforms values and between Differentiators values. Source URL
          is required text but is not fetched or validated. Order and duplicates are preserved.
          Maximum {MAX_COMPETITOR_BATCH_RECORDS} records.
        </Typography>
      </div>
      <TextField
        className={styles.textField}
        error={errors.length > 0}
        id="competitor-batch-text"
        label="Competitor batch"
        minRows={7}
        multiline
        onChange={(event) => onTextChange(event.target.value)}
        slotProps={{
          htmlInput: {
            "aria-describedby": describedBy,
            "aria-errormessage": errors.length ? errorId : undefined,
            "aria-invalid": errors.length > 0
          }
        }}
        value={text}
      />
      <Button
        className={[buttonStyles.button, buttonStyles.primary].join(" ")}
        disabled={text.trim() === ""}
        onClick={onSubmit}
        type="button"
      >
        Create competitor candidates
      </Button>
      <BatchErrorSummary
        errorSummaryRef={errorSummaryRef}
        errors={errors}
        id={errorId}
        instruction="Fix every listed error and submit the complete batch again."
        title="Competitor batch was not created"
      />
      <Typography aria-live="polite" className={styles.status} component="p" role="status">
        {statusMessage}
      </Typography>
    </Card>
  );
}

export function FeedbackBatchEntryPanel({
  text,
  errors,
  statusMessage,
  errorSummaryRef,
  onSubmit,
  onTextChange
}: {
  text: string;
  errors: FeedbackBatchParseError[];
  statusMessage: string;
  errorSummaryRef: RefObject<HTMLDivElement | null>;
  onSubmit: () => void;
  onTextChange: (value: string) => void;
}) {
  const helpId = "feedback-batch-help";
  const errorId = "feedback-batch-errors";
  const describedBy = errors.length ? `${helpId} ${errorId}` : helpId;
  return (
    <Card
      aria-labelledby="feedback-batch-heading"
      className={styles.panel}
      component="section"
    >
      <Typography component="h3" id="feedback-batch-heading" variant="h3">
        Create feedback candidates in a batch
      </Typography>
      <Typography className={styles.help} component="p" id={helpId}>
        Paste or enter one non-empty record per line in the exact format
        <code>&lt;source label&gt;&lt;TAB&gt;&lt;feedback&gt;</code>. A real tab is required;
        duplicates and input order are preserved. Maximum {MAX_FEEDBACK_BATCH_RECORDS} records.
      </Typography>
      <TextField
        className={styles.textField}
        error={errors.length > 0}
        id="feedback-batch-text"
        label="Feedback batch"
        minRows={7}
        multiline
        onChange={(event) => onTextChange(event.target.value)}
        slotProps={{
          htmlInput: {
            "aria-describedby": describedBy,
            "aria-errormessage": errors.length ? errorId : undefined,
            "aria-invalid": errors.length > 0
          }
        }}
        value={text}
      />
      <Button
        className={[buttonStyles.button, buttonStyles.primary].join(" ")}
        disabled={text.trim() === ""}
        onClick={onSubmit}
        type="button"
      >
        Create feedback candidates
      </Button>
      <BatchErrorSummary
        errorSummaryRef={errorSummaryRef}
        errors={errors}
        id={errorId}
        instruction="Fix every listed line and submit the complete batch again."
        title="Feedback batch was not created"
      />
      <Typography aria-live="polite" className={styles.status} component="p" role="status">
        {statusMessage}
      </Typography>
    </Card>
  );
}
