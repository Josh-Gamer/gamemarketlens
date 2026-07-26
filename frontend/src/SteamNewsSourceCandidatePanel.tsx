import type { RefObject } from "react";
import Alert from "@mui/material/Alert";
import Button from "@mui/material/Button";
import Card from "@mui/material/Card";
import CardContent from "@mui/material/CardContent";
import Typography from "@mui/material/Typography";

import { StatusChip } from "./components/StatusChip";
import type {
  SteamNewsCompetitorLink,
  SteamNewsReviewState
} from "./steamNewsSourceCandidates";
import type {
  ApiError,
  ApiWarning,
  SteamNewsCandidateFetchData,
  SteamNewsSourceCandidate
} from "./types";
import styles from "./styles/steam-news-source-candidates.module.css";
import alertStyles from "./styles/shared/alert.module.css";
import buttonStyles from "./styles/shared/button.module.css";
import cardStyles from "./styles/shared/card.module.css";

interface SteamNewsSourceCandidatePanelProps {
  appIdInput: string;
  inputError: string;
  loading: boolean;
  data: SteamNewsCandidateFetchData | null;
  warnings: ApiWarning[];
  errors: ApiError[];
  reviewStates: Readonly<Record<string, SteamNewsReviewState>>;
  linkedCompetitors: Readonly<Record<string, SteamNewsCompetitorLink>>;
  statusMessage: string;
  inputRef: RefObject<HTMLInputElement | null>;
  onInputChange: (value: string) => void;
  onFetch: () => void;
  onCancel: () => void;
  onClear: () => void;
  onReviewState: (candidateId: string, state: SteamNewsReviewState) => void;
  onCreateCompetitor: (candidate: SteamNewsSourceCandidate) => void;
  onCopySourceUrl: (candidate: SteamNewsSourceCandidate) => void;
}

function reviewLabel(state: SteamNewsReviewState): string {
  if (state === "deferred") return "Deferred";
  if (state === "excluded") return "Excluded";
  return "Candidate";
}

export function SteamNewsSourceCandidatePanel({
  appIdInput,
  inputError,
  loading,
  data,
  warnings,
  errors,
  reviewStates,
  linkedCompetitors,
  statusMessage,
  inputRef,
  onInputChange,
  onFetch,
  onCancel,
  onClear,
  onReviewState,
  onCreateCompetitor,
  onCopySourceUrl
}: SteamNewsSourceCandidatePanelProps) {
  return (
    <Card
      aria-labelledby="steam-news-source-heading"
      className={[cardStyles.panel, styles.panel].join(" ")}
      component="section"
    >
      <CardContent className={styles.content}>
        <div className={styles.heading}>
          <div className={styles.headingLead}>
            <Typography className={styles.eyebrow} component="p">
              Experimental official source intake
            </Typography>
            <Typography component="h2" id="steam-news-source-heading" variant="h2">
              Official Steam News sources
            </Typography>
          </div>
          <StatusChip label="Current response only" tone="info" />
        </div>
        <Typography className={styles.boundary} component="p">
          Fetches up to five recent public news candidates per AppID from one fixed official
          Steam News API method. Source candidates are not evidence and are never analyzed
          automatically.
        </Typography>
        <Typography className={styles.disclosure} component="p">
          Current response only. The application does not save fetched source candidates.
          Browser developer tools or network tooling may still display transient request/response data.
        </Typography>
        <form
          aria-describedby="steam-news-appids-help steam-news-source-boundary"
          className={styles.form}
          onSubmit={(event) => {
            event.preventDefault();
            onFetch();
          }}
        >
          <label className={styles.label} htmlFor="steam-news-appids">
            Steam AppIDs
          </label>
          <input
            aria-describedby="steam-news-appids-help steam-news-input-error"
            aria-invalid={Boolean(inputError)}
            className={styles.input}
            disabled={loading}
            id="steam-news-appids"
            onChange={(event) => onInputChange(event.target.value)}
            placeholder="440, 570"
            ref={inputRef}
            type="text"
            value={appIdInput}
          />
          <Typography className={styles.help} component="p" id="steam-news-appids-help">
            Enter 1–5 unique positive decimal AppIDs separated by commas or whitespace.
          </Typography>
          <Typography
            aria-live="assertive"
            className={styles.inputError}
            component="p"
            id="steam-news-input-error"
            role={inputError ? "alert" : undefined}
          >
            {inputError}
          </Typography>
          <div className={styles.actions}>
            <Button
              className={[buttonStyles.button, buttonStyles.primary].join(" ")}
              disabled={loading}
              type="submit"
              variant="contained"
            >
              Fetch news candidates
            </Button>
            <Button
              className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
              disabled={!loading}
              onClick={onCancel}
              type="button"
            >
              Cancel fetch
            </Button>
            <Button
              className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
              disabled={loading || (!data && warnings.length === 0 && errors.length === 0)}
              onClick={onClear}
              type="button"
            >
              Clear fetched sources
            </Button>
          </div>
        </form>
        <Typography className={styles.boundaryDetail} component="p" id="steam-news-source-boundary">
          Fetch does not follow source links, validate linked pages, approve evidence, save source
          candidates, or send source text to a model.
        </Typography>
        {loading ? <Typography aria-live="polite" className={styles.status} component="p" role="status">
          Fetching bounded Steam News candidates… Review and mapping actions are temporarily disabled.
        </Typography> : null}
        {warnings.length > 0 ? <Alert
          className={[alertStyles.alert, alertStyles.warning].join(" ")}
          role="status"
          severity="warning"
          variant="outlined"
        >
          <strong>Source warnings</strong>
          <ul className={styles.issueList}>
            {warnings.map((warning, index) => (
              <li key={`${warning.category}-${index}`}>{warning.message}</li>
            ))}
          </ul>
        </Alert> : null}
        {errors.length > 0 ? <Alert
          className={[alertStyles.alert, alertStyles.error].join(" ")}
          role="alert"
          severity="error"
          variant="outlined"
        >
          <strong>Source errors</strong>
          <ul className={styles.issueList}>
            {errors.map((error, index) => (
              <li key={`${error.category}-${error.field ?? "none"}-${index}`}>{error.message}</li>
            ))}
          </ul>
        </Alert> : null}
        {data ? <div className={styles.results}>
          <div className={styles.resultSummary}>
            <Typography component="h3">Current fetched response</Typography>
            <StatusChip
              label={`${data.total_candidate_count} candidate${data.total_candidate_count === 1 ? "" : "s"}`}
              tone={data.total_candidate_count > 0 ? "info" : "neutral"}
            />
          </div>
          <Typography className={styles.timestamp} component="p">
            Fetched at <time dateTime={data.fetched_at_utc}>{data.fetched_at_utc}</time>.
            This is collection time, not source freshness or verification.
          </Typography>
          {data.app_results.map((group) => (
            <section
              aria-labelledby={`steam-news-group-${group.app_id}`}
              className={styles.group}
              key={group.app_id}
            >
              <div className={styles.groupHeading}>
                <Typography component="h3" id={`steam-news-group-${group.app_id}`}>
                  AppID {group.app_id}
                </Typography>
                <StatusChip
                  label={`${group.candidate_count} item${group.candidate_count === 1 ? "" : "s"}`}
                  tone="neutral"
                />
              </div>
              {group.candidates.length === 0 ? <Typography className={styles.empty} component="p">
                No validated news items were returned for this AppID.
              </Typography> : <div className={styles.candidateList}>
                {group.candidates.map((candidate) => {
                  const reviewState = reviewStates[candidate.candidate_id] ?? "candidate";
                  const link = linkedCompetitors[candidate.candidate_id];
                  return <article className={styles.candidate} key={candidate.candidate_id}>
                    <div className={styles.candidateHeading}>
                      <Typography component="h4">{candidate.title}</Typography>
                      <StatusChip label={reviewLabel(reviewState)} tone="neutral" />
                    </div>
                    <dl className={styles.metadata}>
                      <div><dt>Feed</dt><dd>{candidate.feed_label}</dd></div>
                      <div><dt>Published</dt><dd><time dateTime={candidate.published_at_utc}>
                        {candidate.published_at_utc}
                      </time></dd></div>
                      <div><dt>Fetched</dt><dd><time dateTime={candidate.fetched_at_utc}>
                        {candidate.fetched_at_utc}
                      </time></dd></div>
                      <div><dt>Tags</dt><dd>{candidate.tags.length ? candidate.tags.join(", ") : "None supplied"}</dd></div>
                    </dl>
                    <Typography className={styles.excerpt} component="p">
                      {candidate.source_excerpt || "No excerpt supplied."}
                    </Typography>
                    <div className={styles.urlBlock}>
                      <span className={styles.urlLabel}>Source URL</span>
                      <span className={styles.sourceUrlText}>{candidate.source_url}</span>
                      <span className={styles.externalDisclosure}>
                        Opens an external site and leaves the local app.
                      </span>
                    </div>
                    <div aria-label={`Review actions for ${candidate.title}`} className={styles.actions} role="group">
                      <Button
                        className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
                        disabled={loading || reviewState === "candidate"}
                        onClick={() => onReviewState(candidate.candidate_id, "candidate")}
                        type="button"
                      >Candidate</Button>
                      <Button
                        className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
                        disabled={loading || reviewState === "deferred"}
                        onClick={() => onReviewState(candidate.candidate_id, "deferred")}
                        type="button"
                      >Defer</Button>
                      <Button
                        className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
                        disabled={loading || reviewState === "excluded"}
                        onClick={() => onReviewState(candidate.candidate_id, "excluded")}
                        type="button"
                      >Exclude</Button>
                      <a
                        aria-disabled={loading}
                        className={[buttonStyles.button, styles.linkAction].join(" ")}
                        href={loading ? undefined : candidate.source_url}
                        rel="noopener noreferrer"
                        tabIndex={loading ? -1 : undefined}
                        target="_blank"
                      >Open source</a>
                      <Button
                        className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
                        disabled={loading}
                        onClick={() => onCopySourceUrl(candidate)}
                        type="button"
                      >Copy source URL</Button>
                      <Button
                        className={[buttonStyles.button, buttonStyles.primary].join(" ")}
                        disabled={loading || Boolean(link)}
                        onClick={() => onCreateCompetitor(candidate)}
                        type="button"
                        variant="contained"
                      >{link ? `Created competitor candidate ${link.candidateNumber}` : "Create competitor candidate draft"}</Button>
                    </div>
                    {link ? <Typography className={styles.linked} component="p">
                      Linked to current authoritative competitor candidate {link.candidateNumber}.
                    </Typography> : null}
                  </article>;
                })}
              </div>}
            </section>
          ))}
        </div> : null}
        <Typography
          aria-label="Official Steam News source status"
          aria-live="polite"
          className={styles.status}
          component="p"
          role="status"
          tabIndex={-1}
        >
          {statusMessage}
        </Typography>
      </CardContent>
    </Card>
  );
}
