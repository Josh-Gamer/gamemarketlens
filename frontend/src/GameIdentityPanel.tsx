import { useEffect, useRef, useState } from "react";
import Button from "@mui/material/Button";
import Card from "@mui/material/Card";
import CardContent from "@mui/material/CardContent";
import TextField from "@mui/material/TextField";
import Typography from "@mui/material/Typography";

import { isAbortError, resolveGameIdentity } from "./api";
import {
  IDENTITY_INFORMATION_URL,
  RESEARCH_OBJECTIVE_MAX_CODE_UNITS,
  rankGameIdentityCandidates,
  validateAnalystGameSetup,
  validateGameIdentityInput,
  validateResearchObjective,
  type ConfirmedGameSetup,
  type GameIdentityCandidate,
  type GameIdentityResolveRequest
} from "./gameIdentity";
import styles from "./GameIdentityPanel.module.css";
import buttonStyles from "./styles/shared/button.module.css";
import cardStyles from "./styles/shared/card.module.css";

const LIFECYCLE_STAGES = ["Connecting", "Validating", "Searching", "Cleaning up"] as const;
const IGNORE_CONFIRMED_SETUP_CHANGE = () => undefined;

type GameIdentityMode = "name" | "igdb_id" | "analyst_confirmed";

interface GameIdentityPanelProps {
  resetRevision: number;
  onConfirmedSetupChange?: (setup: ConfirmedGameSetup | null) => void;
}

interface IdentityInputs {
  gameName: string;
  igdbId: string;
  platform: string;
  region: string;
  language: string;
  releaseOrEdition: string;
}

const EMPTY_INPUTS: IdentityInputs = {
  gameName: "",
  igdbId: "",
  platform: "",
  region: "",
  language: "",
  releaseOrEdition: ""
};

function joined(values: string[]): string {
  return values.join(", ");
}

function contextName(candidate: GameIdentityCandidate): string | null {
  const context = candidate.version_or_parent_context;
  if (context.version_title) return context.version_title;
  if (context.version_parent) return `Version of ${context.version_parent.name}`;
  if (context.parent_game) return `Related to ${context.parent_game.name}`;
  return null;
}

function releaseLabel(candidate: GameIdentityCandidate): string[] {
  return candidate.release_context.releases.map((release) => [
    release.human,
    release.platform,
    release.region,
    release.status
  ].filter((value): value is string => Boolean(value)).join(" · ")).filter(Boolean);
}

export function GameIdentityPanel({
  resetRevision,
  onConfirmedSetupChange = IGNORE_CONFIRMED_SETUP_CHANGE
}: GameIdentityPanelProps) {
  const [mode, setMode] = useState<GameIdentityMode>("name");
  const [inputs, setInputs] = useState<IdentityInputs>(EMPTY_INPUTS);
  const [analystTitle, setAnalystTitle] = useState("");
  const [researchObjective, setResearchObjective] = useState("");
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [baseCandidates, setBaseCandidates] = useState<GameIdentityCandidate[]>([]);
  const [candidates, setCandidates] = useState<GameIdentityCandidate[]>([]);
  const [lastRequest, setLastRequest] = useState<GameIdentityResolveRequest | null>(null);
  const [confirmed, setConfirmed] = useState<GameIdentityCandidate | null>(null);
  const [confirmedSetup, setConfirmedSetup] = useState<ConfirmedGameSetup | null>(null);
  const [identityRevision, setIdentityRevision] = useState(0);
  const [warnings, setWarnings] = useState<string[]>([]);
  const [errors, setErrors] = useState<string[]>([]);
  const [loading, setLoading] = useState(false);
  const [status, setStatus] = useState("No game identity lookup has been run.");
  const abortRef = useRef<AbortController | null>(null);
  const requestRevisionRef = useRef(0);
  const selectionRevisionRef = useRef(0);
  const previousResetRevisionRef = useRef(resetRevision);
  const setupChangeRef = useRef(onConfirmedSetupChange);
  setupChangeRef.current = onConfirmedSetupChange;
  const focusResultsRef = useRef(false);
  const focusSearchRef = useRef(false);
  const nameInputRef = useRef<HTMLInputElement | null>(null);
  const exactIdInputRef = useRef<HTMLInputElement | null>(null);
  const analystTitleInputRef = useRef<HTMLInputElement | null>(null);
  const researchObjectiveInputRef = useRef<HTMLInputElement | null>(null);
  const platformInputRef = useRef<HTMLInputElement | null>(null);
  const regionInputRef = useRef<HTMLInputElement | null>(null);
  const languageInputRef = useRef<HTMLInputElement | null>(null);
  const releaseInputRef = useRef<HTMLInputElement | null>(null);
  const searchButtonRef = useRef<HTMLButtonElement | null>(null);
  const resultsHeadingRef = useRef<HTMLHeadingElement | null>(null);
  const confirmedHeadingRef = useRef<HTMLHeadingElement | null>(null);

  const publishConfirmedSetup = (setup: ConfirmedGameSetup | null) => {
    setConfirmedSetup(setup);
    setupChangeRef.current(setup);
  };

  const clearConfirmedSetup = () => {
    setConfirmed(null);
    publishConfirmedSetup(null);
  };

  const clearVolatileResult = () => {
    setBaseCandidates([]);
    setCandidates([]);
    setLastRequest(null);
    clearConfirmedSetup();
    setWarnings([]);
    setErrors([]);
  };

  const cancelActiveRequest = () => {
    requestRevisionRef.current += 1;
    abortRef.current?.abort();
    abortRef.current = null;
    setLoading(false);
  };

  useEffect(() => () => {
    requestRevisionRef.current += 1;
    abortRef.current?.abort();
    setupChangeRef.current(null);
  }, []);

  useEffect(() => {
    if (resetRevision === previousResetRevisionRef.current) return;
    previousResetRevisionRef.current = resetRevision;
    cancelActiveRequest();
    selectionRevisionRef.current = 0;
    setMode("name");
    setInputs(EMPTY_INPUTS);
    setAnalystTitle("");
    setResearchObjective("");
    setFieldErrors({});
    setIdentityRevision(0);
    clearVolatileResult();
    setStatus("Game identity and research setup state was cleared with the Manual Intake workspace.");
  }, [resetRevision]);

  useEffect(() => {
    if (confirmedSetup) confirmedHeadingRef.current?.focus();
  }, [confirmedSetup]);

  useEffect(() => {
    if (focusResultsRef.current && candidates.length > 0) {
      focusResultsRef.current = false;
      resultsHeadingRef.current?.focus();
    }
  }, [candidates]);

  useEffect(() => {
    if (!loading && focusSearchRef.current) {
      focusSearchRef.current = false;
      searchButtonRef.current?.focus();
    }
  }, [loading]);

  const reviseInput = (field: keyof IdentityInputs, value: string) => {
    const nextInputs = { ...inputs, [field]: value };
    setInputs(nextInputs);
    cancelActiveRequest();
    clearConfirmedSetup();
    setWarnings([]);
    setErrors([]);
    if (field === "gameName" || field === "igdbId") {
      setFieldErrors((current) => {
        if (!current[field]) return current;
        const next = { ...current };
        delete next[field];
        return next;
      });
      setBaseCandidates([]);
      setCandidates([]);
      setLastRequest(null);
      setStatus("Identity query changed. Run a new explicit lookup to publish candidates.");
      return;
    }

    if (mode === "analyst_confirmed") return;
    selectionRevisionRef.current += 1;
    const validation = validateGameIdentityInput(mode, nextInputs);
    setFieldErrors(validation.errors);
    if (validation.request?.mode === "name" && lastRequest?.mode === "name" &&
        validation.request.game_name === lastRequest.game_name && baseCandidates.length > 0) {
      setLastRequest(validation.request);
      setCandidates(rankGameIdentityCandidates(
        validation.request,
        baseCandidates,
        selectionRevisionRef.current
      ));
      setStatus(
        "Hints reranked the current candidates locally with zero network requests. Confirmation was cleared."
      );
      return;
    }
    setCandidates([]);
    setStatus(baseCandidates.length > 0
      ? "The changed hint is invalid, so no candidates are published for this revision."
      : "Hint changed. Run one explicit lookup to publish candidates for local reranking.");
  };

  const reviseAnalystTitle = (value: string) => {
    setAnalystTitle(value);
    clearConfirmedSetup();
    setFieldErrors((current) => {
      if (!current.analystTitle) return current;
      const next = { ...current };
      delete next.analystTitle;
      return next;
    });
    setStatus("Analyst-supplied title changed. Explicit setup confirmation is required.");
  };

  const reviseResearchObjective = (value: string) => {
    setResearchObjective(value);
    clearConfirmedSetup();
    const validation = validateResearchObjective(value);
    setFieldErrors((current) => {
      const next = { ...current };
      if (validation.error) next.researchObjective = validation.error;
      else delete next.researchObjective;
      return next;
    });
    setStatus(
      "Research objective changed. Existing candidates remain available, but explicit setup reconfirmation is required."
    );
  };

  const changeMode = (nextMode: GameIdentityMode) => {
    cancelActiveRequest();
    setMode(nextMode);
    setFieldErrors({});
    clearVolatileResult();
    setStatus(nextMode === "analyst_confirmed"
      ? "Analyst-confirmed mode selected. Enter a title and confirm it explicitly."
      : "Identity mode changed. No lookup has been run for this revision.");
  };

  const runLookup = async () => {
    if (mode === "analyst_confirmed") return;
    const validation = validateGameIdentityInput(mode, inputs);
    setFieldErrors(validation.errors);
    if (!validation.request) {
      setStatus("Fix the identity input fields before searching IGDB.");
      if (validation.errors.gameName || validation.errors.igdbId) {
        nameInputRef.current?.focus();
      } else if (validation.errors.platform) {
        platformInputRef.current?.focus();
      } else if (validation.errors.region) {
        regionInputRef.current?.focus();
      } else if (validation.errors.language) {
        languageInputRef.current?.focus();
      } else if (validation.errors.releaseOrEdition) {
        releaseInputRef.current?.focus();
      }
      return;
    }
    selectionRevisionRef.current = 0;
    clearVolatileResult();
    const revision = requestRevisionRef.current + 1;
    requestRevisionRef.current = revision;
    const controller = new AbortController();
    abortRef.current = controller;
    setLoading(true);
    setStatus(
      "Game identity lookup is active. The backend must complete all four bounded stages before publishing results."
    );
    try {
      const envelope = await resolveGameIdentity(
        validation.request as GameIdentityResolveRequest,
        controller.signal
      );
      if (revision !== requestRevisionRef.current) return;
      setWarnings(envelope.warnings.map((warning) => warning.message));
      setErrors(envelope.errors.map((error) => error.message));
      if (envelope.data && envelope.errors.length === 0 &&
          envelope.data.request_mode === validation.request.mode) {
        setBaseCandidates(envelope.data.candidates);
        setLastRequest(validation.request);
        setCandidates(envelope.data.candidates);
        focusResultsRef.current = envelope.data.candidates.length > 0;
        setStatus(envelope.data.candidates.length > 0
          ? `${envelope.data.candidates.length} identity candidate${envelope.data.candidates.length === 1 ? "" : "s"} published after cleanup. Confirmation is required.`
          : "The bounded lookup completed after cleanup with no matching identities.");
      } else {
        setBaseCandidates([]);
        setCandidates([]);
        setLastRequest(null);
        if (envelope.data && envelope.data.request_mode !== validation.request.mode) {
          setErrors(["The local backend returned an invalid response for a different request mode."]);
        }
        setStatus("The identity lookup did not publish candidates. Review the safe error below.");
      }
    } catch (error) {
      if (revision !== requestRevisionRef.current || isAbortError(error)) return;
      setErrors(["The local backend is unavailable. Start it and try the explicit lookup again."]);
      setStatus("The identity lookup did not publish candidates.");
    } finally {
      if (revision === requestRevisionRef.current) {
        abortRef.current = null;
        setLoading(false);
      }
    }
  };

  const cancelLookup = () => {
    focusSearchRef.current = true;
    cancelActiveRequest();
    clearVolatileResult();
    setStatus(
      "Lookup canceled in this browser. No candidates were accepted; the backend owns any required bounded cleanup."
    );
  };

  const confirmIdentity = (candidate: GameIdentityCandidate) => {
    const objective = validateResearchObjective(researchObjective);
    const objectiveError = objective.error;
    if (objectiveError) {
      setFieldErrors((current) => ({ ...current, researchObjective: objectiveError }));
      setStatus("Fix the research objective before confirming this IGDB candidate.");
      researchObjectiveInputRef.current?.focus();
      return;
    }
    const revision = identityRevision + 1;
    const setup: ConfirmedGameSetup = {
      title: candidate.canonical_title,
      businessQuestion: objective.businessQuestion,
      confirmationKind: "igdb_candidate",
      revision
    };
    setIdentityRevision(revision);
    setConfirmed(candidate);
    publishConfirmedSetup(setup);
    setStatus(
      `${candidate.canonical_title} is confirmed by the analyst for this volatile setup at revision ${revision}.`
    );
  };

  const confirmAnalystSetup = () => {
    const validation = validateAnalystGameSetup(analystTitle, researchObjective);
    setFieldErrors(validation.errors);
    if (!validation.title || Object.keys(validation.errors).length > 0) {
      setStatus("Fix the analyst-confirmed setup fields before confirming.");
      if (validation.errors.analystTitle) analystTitleInputRef.current?.focus();
      else researchObjectiveInputRef.current?.focus();
      return;
    }
    const revision = identityRevision + 1;
    const setup: ConfirmedGameSetup = {
      title: validation.title,
      businessQuestion: validation.businessQuestion,
      confirmationKind: "analyst_supplied",
      revision
    };
    setIdentityRevision(revision);
    setAnalystTitle(validation.title);
    setResearchObjective(validation.businessQuestion);
    setConfirmed(null);
    publishConfirmedSetup(setup);
    setStatus(
      `${validation.title} is analyst-confirmed without external verification at setup revision ${revision}.`
    );
  };

  const correctSetup = () => {
    const revision = identityRevision + 1;
    setIdentityRevision(revision);
    clearConfirmedSetup();
    setStatus(
      `Confirmed setup was reopened for correction at revision ${revision}. Editable values and any current candidates remain available.`
    );
    queueMicrotask(() => {
      if (mode === "analyst_confirmed") analystTitleInputRef.current?.focus();
      else if (mode === "igdb_id") exactIdInputRef.current?.focus();
      else nameInputRef.current?.focus();
    });
  };

  const clearSetup = () => {
    const revision = identityRevision + 1;
    setIdentityRevision(revision);
    setAnalystTitle("");
    setResearchObjective("");
    setFieldErrors({});
    clearConfirmedSetup();
    setStatus(`Confirmed setup and research objective were cleared at revision ${revision}.`);
    queueMicrotask(() => {
      if (mode === "analyst_confirmed") analystTitleInputRef.current?.focus();
      else if (mode === "igdb_id") exactIdInputRef.current?.focus();
      else nameInputRef.current?.focus();
    });
  };

  return (
    <Card
      component="section"
      className={`${cardStyles.card} ${styles.panel}`}
      aria-labelledby="game-identity-heading"
      aria-busy={loading}
    >
      <CardContent className={cardStyles.content}>
        <div className={styles.headingRow}>
          <div>
            <Typography component="h2" variant="h5" id="game-identity-heading">
              Game identity and research setup
            </Typography>
            <Typography component="p" color="text.secondary">
              Confirm a provider-independent title directly or use the optional IGDB helper. The confirmed setup stays in process memory and remains user-supplied scope, not evidence or analysis input.
            </Typography>
          </div>
          <a href={IDENTITY_INFORMATION_URL} target="_blank" rel="noreferrer" className={styles.sourceLink}>
            Optional source: IGDB
          </a>
        </div>

        <fieldset className={styles.modeGroup}>
          <legend>Setup mode</legend>
          <label>
            <input
              type="radio"
              name="game-identity-mode"
              checked={mode === "name"}
              onChange={() => changeMode("name")}
            />
            Name mode
          </label>
          <label>
            <input
              type="radio"
              name="game-identity-mode"
              checked={mode === "igdb_id"}
              onChange={() => changeMode("igdb_id")}
            />
            Exact IGDB ID mode
          </label>
          <label>
            <input
              type="radio"
              name="game-identity-mode"
              checked={mode === "analyst_confirmed"}
              onChange={() => changeMode("analyst_confirmed")}
            />
            Analyst-confirmed mode
          </label>
        </fieldset>

        {mode === "name" ? (
          <div className={styles.formGrid}>
            <TextField
              label="Game name"
              value={inputs.gameName}
              onChange={(event) => reviseInput("gameName", event.target.value)}
              error={Boolean(fieldErrors.gameName)}
              helperText={fieldErrors.gameName || "Required · 1–120 Unicode characters"}
              inputRef={nameInputRef}
              required
              fullWidth
            />
            <TextField
              label="Platform hint"
              value={inputs.platform}
              onChange={(event) => reviseInput("platform", event.target.value)}
              error={Boolean(fieldErrors.platform)}
              helperText={fieldErrors.platform || "Optional · used only for local ordering"}
              inputRef={platformInputRef}
              fullWidth
            />
            <TextField
              label="Region hint"
              value={inputs.region}
              onChange={(event) => reviseInput("region", event.target.value)}
              error={Boolean(fieldErrors.region)}
              helperText={fieldErrors.region || "Optional · 2–32 Unicode characters"}
              inputRef={regionInputRef}
              fullWidth
            />
            <TextField
              label="Language hint"
              value={inputs.language}
              onChange={(event) => reviseInput("language", event.target.value)}
              error={Boolean(fieldErrors.language)}
              helperText={fieldErrors.language || "Optional · tag such as en-US"}
              inputRef={languageInputRef}
              fullWidth
            />
            <TextField
              label="Release or edition hint"
              value={inputs.releaseOrEdition}
              onChange={(event) => reviseInput("releaseOrEdition", event.target.value)}
              error={Boolean(fieldErrors.releaseOrEdition)}
              helperText={fieldErrors.releaseOrEdition || "Optional · used only for local ordering"}
              inputRef={releaseInputRef}
              fullWidth
            />
          </div>
        ) : mode === "igdb_id" ? (
          <div className={styles.idField}>
            <TextField
              label="Exact IGDB ID"
              value={inputs.igdbId}
              onChange={(event) => reviseInput("igdbId", event.target.value)}
              error={Boolean(fieldErrors.igdbId)}
              helperText={fieldErrors.igdbId || "Required positive integer · no name fallback"}
              inputRef={exactIdInputRef}
              required
              fullWidth
            />
          </div>
        ) : (
          <div className={styles.analystSetup}>
            <Typography component="p" className={styles.trustLabel} id="analyst-confirmed-trust-label">
              Analyst-confirmed — not externally verified
            </Typography>
            <TextField
              aria-describedby="analyst-confirmed-trust-label"
              error={Boolean(fieldErrors.analystTitle)}
              fullWidth
              helperText={fieldErrors.analystTitle || "Required · 1–120 safe Unicode characters"}
              inputRef={analystTitleInputRef}
              label="Game title"
              onChange={(event) => reviseAnalystTitle(event.target.value)}
              required
              value={analystTitle}
            />
          </div>
        )}

        <div className={styles.objectiveField}>
          <TextField
            error={Boolean(fieldErrors.researchObjective)}
            fullWidth
            helperText={fieldErrors.researchObjective || `${researchObjective.length}/${RESEARCH_OBJECTIVE_MAX_CODE_UNITS} · Optional · copied to Custom Analysis as the business question`}
            inputRef={researchObjectiveInputRef}
            label="Research objective"
            multiline
            minRows={2}
            onChange={(event) => reviseResearchObjective(event.target.value)}
            value={researchObjective}
          />
        </div>

        <div className={styles.actions}>
          {mode === "analyst_confirmed" ? (
            <Button
              variant="contained"
              className={buttonStyles.primary}
              onClick={confirmAnalystSetup}
            >
              Confirm analyst-supplied setup
            </Button>
          ) : <>
            <Button
              variant="contained"
              className={buttonStyles.primary}
              onClick={() => void runLookup()}
              disabled={loading}
              ref={searchButtonRef}
            >
              Search IGDB
            </Button>
            {loading ? (
              <Button variant="outlined" className={buttonStyles.secondary} onClick={cancelLookup}>
                Cancel
              </Button>
            ) : null}
          </>}
        </div>

        {loading ? (
          <div className={styles.lifecycle} aria-describedby="identity-lifecycle-note">
            <Typography component="h3" variant="subtitle1">Bounded request lifecycle</Typography>
            <ol>
              {LIFECYCLE_STAGES.map((stage) => <li key={stage}>{stage}</li>)}
            </ol>
            <Typography component="p" id="identity-lifecycle-note" color="text.secondary">
              These are the fixed backend stages, not live per-stage telemetry. Results publish only after cleanup succeeds.
            </Typography>
          </div>
        ) : null}

        <p className={styles.liveStatus} aria-live="polite">{status}</p>
        {warnings.length > 0 ? (
          <div className={styles.notice}>
            <Typography component="h3" variant="subtitle1">Lookup notice</Typography>
            <ul>{warnings.map((warning) => <li key={warning}>{warning}</li>)}</ul>
          </div>
        ) : null}
        {errors.length > 0 ? (
          <div className={`${styles.notice} ${styles.errorNotice}`}>
            <Typography component="h3" variant="subtitle1">Lookup error</Typography>
            <ul>{errors.map((error) => <li key={error}>{error}</li>)}</ul>
          </div>
        ) : null}

        {confirmedSetup ? (
          <div className={styles.confirmedSummary}>
            <Typography component="h3" variant="h6" ref={confirmedHeadingRef} tabIndex={-1}>
              Confirmed game setup
            </Typography>
            <p className={styles.trustLabel}>
              {confirmedSetup.confirmationKind === "analyst_supplied"
                ? "Analyst-confirmed — not externally verified"
                : "IGDB candidate confirmed by analyst"}
            </p>
            <dl className={styles.setupDetails}>
              <div><dt>Game title</dt><dd>{confirmedSetup.title}</dd></div>
              <div><dt>Research objective</dt><dd>{confirmedSetup.businessQuestion || "None supplied"}</dd></div>
              <div><dt>Setup revision</dt><dd>{confirmedSetup.revision}</dd></div>
            </dl>
            {confirmed ? <p>
              IGDB review context: {confirmed.entity_class} · {confirmed.entity_status} · ID {confirmed.source_game_id}
            </p> : null}
            <div className={styles.actions}>
              <Button variant="outlined" className={buttonStyles.secondary} onClick={correctSetup}>
                Correct setup
              </Button>
              <Button variant="outlined" className={buttonStyles.secondary} onClick={clearSetup}>
                Clear setup
              </Button>
            </div>
          </div>
        ) : null}

        {candidates.length > 0 ? (
          <div className={styles.results}>
            <Typography component="h3" variant="h6" ref={resultsHeadingRef} tabIndex={-1}>Identity candidates</Typography>
            <div className={styles.candidateGrid}>
              {candidates.map((candidate) => {
                const releases = releaseLabel(candidate);
                const relation = contextName(candidate);
                return (
                  <Card component="article" className={`${cardStyles.card} ${styles.candidate}`} data-candidate-id={candidate.candidate_id} key={candidate.candidate_id}>
                    <CardContent className={cardStyles.content}>
                      <Typography component="h4" variant="h6">{candidate.canonical_title}</Typography>
                      <dl className={styles.details}>
                        <div><dt>Entity</dt><dd>{candidate.entity_class} · {candidate.entity_status}</dd></div>
                        {candidate.alternative_titles.length > 0 ? <div><dt>Aliases</dt><dd>{joined(candidate.alternative_titles)}</dd></div> : null}
                        {candidate.localized_titles.length > 0 ? <div><dt>Localized titles</dt><dd>{joined(candidate.localized_titles)}</dd></div> : null}
                        {relation ? <div><dt>Version / parent</dt><dd>{relation}</dd></div> : null}
                        {candidate.developer_names.length > 0 ? <div><dt>Developer</dt><dd>{joined(candidate.developer_names)}</dd></div> : null}
                        {candidate.publisher_names.length > 0 ? <div><dt>Publisher</dt><dd>{joined(candidate.publisher_names)}</dd></div> : null}
                        {candidate.platforms.length > 0 ? <div><dt>Platforms</dt><dd>{joined(candidate.platforms)}</dd></div> : null}
                        {releases.length > 0 ? <div><dt>Release context</dt><dd>{joined(releases)}</dd></div> : null}
                        <div><dt>Source</dt><dd>IGDB · ID {candidate.source_game_id}</dd></div>
                      </dl>
                      <div className={styles.reasonGrid}>
                        <div>
                          <Typography component="h5" variant="subtitle2">Match reasons</Typography>
                          <ul>{candidate.match_reasons.map((reason) => <li key={reason}>{reason}</li>)}</ul>
                        </div>
                        <div>
                          <Typography component="h5" variant="subtitle2">Ambiguity notes</Typography>
                          <ul>{candidate.ambiguity_notes.map((note) => <li key={note}>{note}</li>)}</ul>
                        </div>
                      </div>
                      <div className={styles.cardActions}>
                        <a href={IDENTITY_INFORMATION_URL} target="_blank" rel="noreferrer">Information source</a>
                        <Button
                          variant="contained"
                          className={buttonStyles.primary}
                          onClick={() => confirmIdentity(candidate)}
                        >
                          Confirm identity: {candidate.canonical_title}
                        </Button>
                      </div>
                    </CardContent>
                  </Card>
                );
              })}
            </div>
          </div>
        ) : null}
      </CardContent>
    </Card>
  );
}
