import { useEffect, useMemo, useRef, useState, type FormEvent } from "react";
import Button from "@mui/material/Button";
import Card from "@mui/material/Card";
import CardContent from "@mui/material/CardContent";
import TextField from "@mui/material/TextField";
import Typography from "@mui/material/Typography";

import { isAbortError, resolveGameIdentity, resolveWikidataIdentity } from "./api";
import type { SelectedAutomaticReportResearchObject } from "./automaticResearchReport";
import {
  IDENTITY_INFORMATION_URL,
  RESEARCH_OBJECTIVE_MAX_CODE_UNITS,
  validateGameIdentityInput,
  validateResearchObjective,
  type ConfirmedGameIdentity,
  type ExactGameIdentityRequest,
  type GameIdentityCandidate,
  type NameGameIdentityRequest
} from "./gameIdentity";
import {
  IDENTITY_PROVIDER_LABELS,
  IDENTITY_SEARCH_PROVIDERS,
  appendProgressiveResultGroup,
  arrivalLabel,
  initialProviderSearchStates,
  providerStatusLabel,
  type IdentitySearchProvider,
  type ProgressiveIdentityCandidate,
  type ProgressiveIdentityResultGroup,
  type ProviderSearchState
} from "./progressiveIdentitySearch";
import { presentIgdbCandidate } from "./igdbCandidatePresentation";
import {
  WIKIDATA_INFORMATION_URL,
  validateWikidataIdentityInput,
  type WikidataIdentityCandidate,
  type WikidataIdentityRequest
} from "./wikidataIdentity";
import styles from "./ProgressiveGameIdentityPanel.module.css";
import buttonStyles from "./styles/shared/button.module.css";
import cardStyles from "./styles/shared/card.module.css";

interface ProgressiveGameIdentityPanelProps {
  active?: boolean;
  resetRevision: number;
  confirmedIdentity: ConfirmedGameIdentity | null;
  researchObjective: string;
  onConfirmedIdentityChange: (identity: ConfirmedGameIdentity | null) => void;
  onExploreExamples?: () => void;
  onOpenAutomaticReport?: () => void;
  onOpenManualResearch?: () => void;
  onOpenManualTools?: () => void;
  onResearchObjectiveChange: (value: string) => void;
  showResearchObjective?: boolean;
  onSelectedAutomaticReportResearchObjectChange?: (
    selected: SelectedAutomaticReportResearchObject | null
  ) => void;
  selectedAutomaticReportResearchObject?: SelectedAutomaticReportResearchObject | null;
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
  language: "en",
  releaseOrEdition: ""
};

function manualTitle(value: string): string | null {
  const validation = validateGameIdentityInput("name", {
    gameName: value,
    igdbId: "",
    platform: "",
    region: "",
    language: "",
    releaseOrEdition: ""
  });
  return validation.request?.mode === "name" ? validation.request.game_name : null;
}

function providerFailure(
  provider: IdentitySearchProvider,
  warnings: string[],
  errors: Array<{ category: string; message: string }>
): ProviderSearchState {
  const unavailable = provider === "igdb" &&
    errors.some((error) => error.category === "identity_configuration");
  return {
    provider,
    status: unavailable ? "unavailable" : "failed",
    candidateCount: 0,
    arrivalSequence: null,
    warnings,
    error: unavailable
      ? "IGDB is not configured in this backend."
      : errors.map((error) => error.message).join(" ") ||
        `${IDENTITY_PROVIDER_LABELS[provider]} did not complete this search.`
  };
}

function joined(values: string[]): string {
  return values.join(", ");
}

export function ProgressiveGameIdentityPanel({
  active = true,
  resetRevision,
  confirmedIdentity,
  researchObjective,
  onConfirmedIdentityChange,
  onExploreExamples,
  onOpenAutomaticReport,
  onOpenManualResearch,
  onOpenManualTools,
  onResearchObjectiveChange,
  showResearchObjective = true,
  onSelectedAutomaticReportResearchObjectChange = () => undefined,
  selectedAutomaticReportResearchObject = null
}: ProgressiveGameIdentityPanelProps) {
  const [inputs, setInputs] = useState<IdentityInputs>(EMPTY_INPUTS);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [providers, setProviders] = useState(initialProviderSearchStates);
  const [groups, setGroups] = useState<ProgressiveIdentityResultGroup[]>([]);
  const [searchHasRun, setSearchHasRun] = useState(false);
  const [statusMessage, setStatusMessage] = useState(
    "No game identity search has been run."
  );
  const generationRef = useRef(0);
  const arrivalRef = useRef(0);
  const identityRevisionRef = useRef(confirmedIdentity?.revision ?? 0);
  const igdbControllerRef = useRef<AbortController | null>(null);
  const wikidataControllerRef = useRef<AbortController | null>(null);
  const previousResetRevisionRef = useRef(resetRevision);
  const nameInputRef = useRef<HTMLInputElement | null>(null);
  const searchButtonRef = useRef<HTMLButtonElement | null>(null);
  const confirmedHeadingRef = useRef<HTMLHeadingElement | null>(null);
  const identityChangeRef = useRef(onConfirmedIdentityChange);
  const objectiveChangeRef = useRef(onResearchObjectiveChange);
  const selectedResearchObjectChangeRef = useRef(
    onSelectedAutomaticReportResearchObjectChange
  );
  identityChangeRef.current = onConfirmedIdentityChange;
  objectiveChangeRef.current = onResearchObjectiveChange;
  selectedResearchObjectChangeRef.current =
    onSelectedAutomaticReportResearchObjectChange;

  const normalizedManualTitle = useMemo(
    () => manualTitle(inputs.gameName),
    [inputs.gameName]
  );
  const searching = IDENTITY_SEARCH_PROVIDERS.some(
    (provider) => providers[provider].status === "searching"
  );

  const updateProvider = (
    provider: IdentitySearchProvider,
    update: ProviderSearchState
  ) => {
    setProviders((current) => ({ ...current, [provider]: update }));
  };

  const abortActive = (markCanceled: boolean) => {
    generationRef.current += 1;
    igdbControllerRef.current?.abort();
    wikidataControllerRef.current?.abort();
    igdbControllerRef.current = null;
    wikidataControllerRef.current = null;
    if (markCanceled) {
      setProviders((current) => {
        const next = { ...current };
        for (const provider of IDENTITY_SEARCH_PROVIDERS) {
          if (current[provider].status === "searching") {
            next[provider] = { ...current[provider], status: "canceled" };
          }
        }
        return next;
      });
    }
  };

  const clearSearchContext = () => {
    setProviders(initialProviderSearchStates());
    setGroups([]);
    arrivalRef.current = 0;
  };

  const invalidateSearchContext = (message: string) => {
    abortActive(false);
    clearSearchContext();
    identityChangeRef.current(null);
    selectedResearchObjectChangeRef.current(null);
    setFieldErrors({});
    setSearchHasRun(false);
    setStatusMessage(message);
  };

  useEffect(() => {
    if (active) return;
    abortActive(true);
    setStatusMessage(
      "Search canceled because Manual Intake is no longer active."
    );
  }, [active]);

  useEffect(() => {
    if (resetRevision === previousResetRevisionRef.current) return;
    previousResetRevisionRef.current = resetRevision;
    abortActive(false);
    identityRevisionRef.current = 0;
    setInputs(EMPTY_INPUTS);
    setFieldErrors({});
    clearSearchContext();
    identityChangeRef.current(null);
    selectedResearchObjectChangeRef.current(null);
    objectiveChangeRef.current("");
    setSearchHasRun(false);
    setStatusMessage("Game identity and research objective were cleared.");
  }, [resetRevision]);

  useEffect(() => {
    identityRevisionRef.current = Math.max(
      identityRevisionRef.current,
      confirmedIdentity?.revision ?? 0
    );
    if (confirmedIdentity) confirmedHeadingRef.current?.focus();
  }, [confirmedIdentity]);

  useEffect(() => () => {
    generationRef.current += 1;
    igdbControllerRef.current?.abort();
    wikidataControllerRef.current?.abort();
    identityChangeRef.current(null);
    selectedResearchObjectChangeRef.current(null);
    objectiveChangeRef.current("");
  }, []);

  const publishGroup = (
    provider: IdentitySearchProvider,
    candidates: ProgressiveIdentityCandidate[],
    warnings: string[]
  ) => {
    const arrivalSequence = arrivalRef.current + 1;
    arrivalRef.current = arrivalSequence;
    const group: ProgressiveIdentityResultGroup = {
      provider,
      arrivalSequence,
      candidates,
      warnings
    };
    setGroups((current) => appendProgressiveResultGroup(current, group));
    updateProvider(provider, {
      provider,
      status: "completed",
      candidateCount: candidates.length,
      arrivalSequence,
      warnings,
      error: null
    });
  };

  const runWikidata = async (
    generation: number,
    request: WikidataIdentityRequest,
    controller: AbortController
  ) => {
    try {
      const envelope = await resolveWikidataIdentity(request, controller.signal);
      if (generation !== generationRef.current) return;
      const warnings = envelope.warnings.map((warning) => warning.message);
      if (envelope.data && envelope.errors.length === 0) {
        if (envelope.data.candidates.length === 0) {
          updateProvider("wikidata", {
            provider: "wikidata",
            status: "empty",
            candidateCount: 0,
            arrivalSequence: null,
            warnings,
            error: null
          });
          return;
        }
        publishGroup(
          "wikidata",
          envelope.data.candidates.map((candidate) => ({
            provider: "wikidata" as const,
            candidate
          })),
          warnings
        );
        return;
      }
      updateProvider(
        "wikidata",
        providerFailure("wikidata", warnings, envelope.errors)
      );
    } catch (error) {
      if (generation !== generationRef.current || isAbortError(error)) return;
      updateProvider(
        "wikidata",
        providerFailure("wikidata", [], [{
          category: "network_error",
          message: "The local backend is unavailable for Wikidata search."
        }])
      );
    } finally {
      if (wikidataControllerRef.current === controller) {
        wikidataControllerRef.current = null;
      }
    }
  };

  const runIgdb = async (
    generation: number,
    request: NameGameIdentityRequest | ExactGameIdentityRequest,
    controller: AbortController
  ) => {
    try {
      const envelope = await resolveGameIdentity(request, controller.signal);
      if (generation !== generationRef.current) return;
      const warnings = envelope.warnings.map((warning) => warning.message);
      if (envelope.data && envelope.errors.length === 0) {
        if (envelope.data.candidates.length === 0) {
          updateProvider("igdb", {
            provider: "igdb",
            status: "empty",
            candidateCount: 0,
            arrivalSequence: null,
            warnings,
            error: null
          });
          return;
        }
        publishGroup(
          "igdb",
          envelope.data.candidates.map((candidate) => ({
            provider: "igdb" as const,
            candidate
          })),
          warnings
        );
        return;
      }
      updateProvider("igdb", providerFailure("igdb", warnings, envelope.errors));
    } catch (error) {
      if (generation !== generationRef.current || isAbortError(error)) return;
      updateProvider(
        "igdb",
        providerFailure("igdb", [], [{
          category: "network_error",
          message: "The local backend is unavailable for IGDB search."
        }])
      );
    } finally {
      if (igdbControllerRef.current === controller) igdbControllerRef.current = null;
    }
  };

  const startNameSearch = (event?: FormEvent<HTMLFormElement>) => {
    event?.preventDefault();
    const wikidataValidation = validateWikidataIdentityInput(
      inputs.gameName,
      inputs.language
    );
    const igdbValidation = validateGameIdentityInput("name", inputs);
    const errors = {
      ...igdbValidation.errors,
      ...wikidataValidation.errors
    };
    setFieldErrors(errors);
    if (!wikidataValidation.request || igdbValidation.request?.mode !== "name") {
      setStatusMessage("Fix the game-name or advanced fields before searching.");
      nameInputRef.current?.focus();
      return;
    }

    abortActive(false);
    clearSearchContext();
    identityChangeRef.current(null);
    selectedResearchObjectChangeRef.current(null);
    setSearchHasRun(true);
    const generation = generationRef.current;
    const wikidataController = new AbortController();
    const igdbController = new AbortController();
    wikidataControllerRef.current = wikidataController;
    igdbControllerRef.current = igdbController;
    setProviders({
      wikidata: {
        provider: "wikidata",
        status: "searching",
        candidateCount: 0,
        arrivalSequence: null,
        warnings: [],
        error: null
      },
      igdb: {
        provider: "igdb",
        status: "searching",
        candidateCount: 0,
        arrivalSequence: null,
        warnings: [],
        error: null
      }
    });
    setStatusMessage(
      "Wikidata and configured IGDB are searching independently. Results appear as each source completes."
    );
    void runWikidata(generation, wikidataValidation.request, wikidataController);
    void runIgdb(generation, igdbValidation.request, igdbController);
  };

  const resolveExactIgdbId = () => {
    const validation = validateGameIdentityInput("igdb_id", inputs);
    setFieldErrors(validation.errors);
    if (validation.request?.mode !== "igdb_id") {
      setStatusMessage("Enter a valid exact IGDB ID before resolving it.");
      return;
    }
    abortActive(false);
    clearSearchContext();
    identityChangeRef.current(null);
    selectedResearchObjectChangeRef.current(null);
    setSearchHasRun(true);
    const generation = generationRef.current;
    const controller = new AbortController();
    igdbControllerRef.current = controller;
    setProviders({
      ...initialProviderSearchStates(),
      igdb: {
        provider: "igdb",
        status: "searching",
        candidateCount: 0,
        arrivalSequence: null,
        warnings: [],
        error: null
      }
    });
    setStatusMessage("Resolving the exact IGDB ID without calling Wikidata.");
    void runIgdb(generation, validation.request, controller);
  };

  const reviseInput = (field: keyof IdentityInputs, value: string) => {
    setInputs((current) => ({ ...current, [field]: value }));
    invalidateSearchContext(
      "Search inputs changed. Run a new explicit search; the research objective was preserved."
    );
  };

  const confirmIdentity = (
    title: string,
    confirmationKind: ConfirmedGameIdentity["confirmationKind"],
    igdbSourceGameId?: number
  ) => {
    abortActive(true);
    const revision = identityRevisionRef.current + 1;
    identityRevisionRef.current = revision;
    identityChangeRef.current({ title, confirmationKind, revision });
    selectedResearchObjectChangeRef.current(igdbSourceGameId === undefined ? null : {
      provider: "igdb",
      sourceGameId: igdbSourceGameId,
      title,
      selectionRevision: revision
    });
    setStatusMessage(
      `${title} is confirmed for this volatile setup. Pending source searches were canceled.`
    );
  };

  const confirmManualTitle = () => {
    if (!normalizedManualTitle) return;
    confirmIdentity(normalizedManualTitle, "analyst_supplied");
    onOpenManualResearch?.();
  };

  const cancelSearch = () => {
    abortActive(true);
    setStatusMessage(
      "Active source searches were canceled. Completed result groups remain reviewable."
    );
    queueMicrotask(() => searchButtonRef.current?.focus());
  };

  const changeGame = () => {
    identityChangeRef.current(null);
    selectedResearchObjectChangeRef.current(null);
    setStatusMessage(
      "Confirmed identity was reopened. Existing query, results, and objective were preserved."
    );
    queueMicrotask(() => nameInputRef.current?.focus());
  };

  const clearSetup = () => {
    abortActive(false);
    identityRevisionRef.current += 1;
    setInputs(EMPTY_INPUTS);
    setFieldErrors({});
    clearSearchContext();
    identityChangeRef.current(null);
    selectedResearchObjectChangeRef.current(null);
    objectiveChangeRef.current("");
    setSearchHasRun(false);
    setStatusMessage("Game setup and research objective were cleared.");
    queueMicrotask(() => nameInputRef.current?.focus());
  };

  const objectiveValidation = validateResearchObjective(researchObjective);

  return (
    <Card component="section" className={`${styles.panel} ${cardStyles.card}`}>
      <CardContent>
        <div className={styles.headingRow}>
          <div>
            <Typography component="h2" variant="h5">Find and confirm game</Typography>
            <Typography component="p" color="text.secondary">
              Confirmed titles scope analysis but are not accepted evidence or external verification.
            </Typography>
          </div>
        </div>

        <div className={styles.sourceIntro}>
          <p>Searches Wikidata and configured IGDB independently. Results appear as each source completes.</p>
          <nav aria-label="Identity provider information" className={styles.providerLinks}>
            <a className={styles.sourceLink} href={WIKIDATA_INFORMATION_URL}
              target="_blank" rel="noopener noreferrer">About Wikidata</a>
            <a className={styles.sourceLink} href={IDENTITY_INFORMATION_URL}
              target="_blank" rel="noopener noreferrer">About IGDB</a>
          </nav>
        </div>

        <form className={styles.searchForm} onSubmit={startNameSearch}>
          <TextField
            error={Boolean(fieldErrors.gameName)}
            fullWidth
            helperText={fieldErrors.gameName ?? "Enter one title; no search occurs while typing."}
            inputRef={nameInputRef}
            label="Game name"
            onChange={(event) => reviseInput("gameName", event.target.value)}
            value={inputs.gameName}
          />
          <div className={styles.actions}>
            <Button className={buttonStyles.primary}
              ref={searchButtonRef} type="submit" variant="contained">Search games</Button>
            {onExploreExamples ? <Button onClick={onExploreExamples} type="button" variant="outlined">
              Explore example analyses
            </Button> : null}
            {onOpenManualTools ? <Button onClick={onOpenManualTools} type="button" variant="outlined">
              Open manual research tools
            </Button> : null}
            {searching ? <Button onClick={cancelSearch} type="button">Cancel search</Button> : null}
          </div>

          <details className={styles.manualFallback}>
            <summary>Can't find the right game?</summary>
            <div className={styles.manualFallbackBody}>
              <p>
                Use the entered title for Manual research and Custom Analysis. This does not
                enable the current automatic report.
              </p>
              <Button disabled={!normalizedManualTitle} onClick={confirmManualTitle}
                type="button" variant="outlined">
                {normalizedManualTitle
                  ? `Use “${normalizedManualTitle}” for manual research`
                  : "Use entered title for manual research"}
              </Button>
            </div>
          </details>

          <details className={styles.advanced}>
            <summary>Advanced search options</summary>
            <div className={styles.advancedGrid}>
              <TextField error={Boolean(fieldErrors.language)}
                helperText={fieldErrors.language ?? "Used by Wikidata and as the IGDB language hint."}
                label="Preferred language" onChange={(event) => reviseInput("language", event.target.value)}
                value={inputs.language} />
              <TextField error={Boolean(fieldErrors.platform)} helperText={fieldErrors.platform}
                label="IGDB platform hint" onChange={(event) => reviseInput("platform", event.target.value)}
                value={inputs.platform} />
              <TextField error={Boolean(fieldErrors.region)} helperText={fieldErrors.region}
                label="IGDB region hint" onChange={(event) => reviseInput("region", event.target.value)}
                value={inputs.region} />
              <TextField error={Boolean(fieldErrors.releaseOrEdition)}
                helperText={fieldErrors.releaseOrEdition} label="IGDB release or edition hint"
                onChange={(event) => reviseInput("releaseOrEdition", event.target.value)}
                value={inputs.releaseOrEdition} />
              <TextField error={Boolean(fieldErrors.igdbId)}
                helperText={fieldErrors.igdbId ?? "Calls only the existing exact-ID IGDB route."}
                label="Exact IGDB ID" onChange={(event) => reviseInput("igdbId", event.target.value)}
                value={inputs.igdbId} />
              <Button onClick={resolveExactIgdbId} type="button" variant="outlined">
                Resolve exact IGDB ID
              </Button>
            </div>
          </details>
        </form>

        {searchHasRun ? <div aria-live="polite" className={styles.statusPanel}>
          {IDENTITY_SEARCH_PROVIDERS.map((provider) => {
            const source = providers[provider];
            return <div className={styles.sourceStatusRow} key={provider}>
              <strong>{IDENTITY_PROVIDER_LABELS[provider]}</strong>
              <span>{providerStatusLabel(source)}</span>
              {source.error ? <span>{source.error}</span> : null}
            </div>;
          })}
          <p className={styles.statusMessage}>{statusMessage}</p>
        </div> : null}

        {confirmedIdentity ? <div className={styles.confirmedSummary}>
          <Typography component="h3" ref={confirmedHeadingRef} tabIndex={-1} variant="h6">
            Confirmed game: {confirmedIdentity.title}
          </Typography>
          <p>{confirmedIdentity.confirmationKind === "analyst_supplied"
            ? "Analyst-confirmed — not externally verified"
            : "Analyst-confirmed from a volatile provider candidate — not accepted evidence"}</p>
          <div className={styles.actions}>
            {selectedAutomaticReportResearchObject && onOpenAutomaticReport ? <Button
              onClick={onOpenAutomaticReport}
              type="button"
              variant="contained"
            >Continue to profile report</Button> : null}
            {!selectedAutomaticReportResearchObject && onOpenManualResearch ? <Button
              onClick={onOpenManualResearch}
              type="button"
              variant="contained"
            >Open Manual research</Button> : null}
            <Button onClick={changeGame} type="button">Change game</Button>
          </div>
          {showResearchObjective ? <div className={styles.objectiveField}>
            <TextField
              error={Boolean(objectiveValidation.error)}
              fullWidth
              helperText={objectiveValidation.error ??
                "Optional user-supplied research scope; never sent to identity providers."}
              label="Research objective"
              multiline
              onChange={(event) => objectiveChangeRef.current(event.target.value)}
              rows={3}
              slotProps={{ htmlInput: { maxLength: RESEARCH_OBJECTIVE_MAX_CODE_UNITS } }}
              value={researchObjective}
            />
            <p className={styles.counter}>{researchObjective.length} / {RESEARCH_OBJECTIVE_MAX_CODE_UNITS}</p>
          </div> : null}
        </div> : null}

        {groups.length > 0 ? <div aria-label="Progressive identity results" className={styles.results}>
          {groups.map((group) => <section className={styles.resultGroup}
            key={`${group.provider}-${group.arrivalSequence}`}>
            <div className={styles.groupHeading}>
              <Typography component="h3" variant="h6">
                {IDENTITY_PROVIDER_LABELS[group.provider]}
              </Typography>
              <span>{arrivalLabel(group.arrivalSequence)} · {group.candidates.length} candidate{group.candidates.length === 1 ? "" : "s"}</span>
            </div>
            <p>Arrival order records completion timing only; it is not a quality ranking.</p>
            {group.warnings.length > 0 ? <ul>
              {group.warnings.map((warning) => <li key={warning}>{warning}</li>)}
            </ul> : null}
            <div className={styles.candidateGrid}>
              {group.candidates.map((item) => item.provider === "wikidata"
                ? <WikidataCandidateCard candidate={item.candidate}
                    disabled={Boolean(confirmedIdentity)} key={item.candidate.candidate_id}
                    onConfirm={() => {
                      confirmIdentity(item.candidate.display_title, "wikidata_candidate");
                      onOpenManualResearch?.();
                    }} />
                : <IgdbCandidateCard candidate={item.candidate}
                    disabled={Boolean(confirmedIdentity)} key={item.candidate.candidate_id}
                    onConfirm={() => confirmIdentity(
                      item.candidate.canonical_title,
                      "igdb_candidate",
                      item.candidate.source_game_id
                    )} />)}
            </div>
          </section>)}
        </div> : null}

        <div className={styles.actions}>
          <Button onClick={clearSetup} type="button">Clear game setup</Button>
        </div>
      </CardContent>
    </Card>
  );
}

function WikidataCandidateCard({
  candidate,
  disabled,
  onConfirm
}: {
  candidate: WikidataIdentityCandidate;
  disabled: boolean;
  onConfirm: () => void;
}) {
  return <Card component="article" className={`${styles.candidate} ${cardStyles.card}`} variant="outlined">
    <CardContent>
      <Typography component="h4" variant="h6">{candidate.display_title}</Typography>
      {candidate.description ? <p>{candidate.description}</p> : <p>No provider description.</p>}
      <dl className={styles.details}>
        <div><dt>QID</dt><dd>{candidate.wikidata_id}</dd></div>
        <div><dt>Source</dt><dd>Wikidata</dd></div>
        <div><dt>License</dt><dd>CC0</dd></div>
      </dl>
      <p>
        Community-maintained discovery context. Using this result currently continues to
        Manual research and Custom Analysis; it does not enable the current automatic report.
      </p>
      <div className={styles.cardActions}>
        <a href={candidate.identity_provenance.entity_url} target="_blank"
          rel="noopener noreferrer">
          Open {candidate.wikidata_id} on Wikidata
        </a>
        <Button disabled={disabled} onClick={onConfirm} type="button" variant="contained">
          Use {candidate.display_title} for manual research
        </Button>
      </div>
    </CardContent>
  </Card>;
}

function IgdbCandidateCard({
  candidate,
  disabled,
  onConfirm
}: {
  candidate: GameIdentityCandidate;
  disabled: boolean;
  onConfirm: () => void;
}) {
  const presentation = presentIgdbCandidate(candidate);
  const hasRelationship = presentation.versionTitle !== null ||
    presentation.versionParent !== null || presentation.parentGame !== null;
  const disclosureName = `Review more IGDB context for ${candidate.canonical_title}, ` +
    `IGDB ID ${candidate.source_game_id}`;

  return <Card component="article" className={`${styles.candidate} ${cardStyles.card}`} variant="outlined">
    <CardContent>
      <Typography component="h4" variant="h6">{candidate.canonical_title}</Typography>
      <dl className={styles.details}>
        <div><dt>IGDB ID</dt><dd>{candidate.source_game_id}</dd></div>
        <div><dt>Type</dt><dd>{candidate.entity_class}</dd></div>
        <div><dt>Status</dt><dd>{candidate.entity_status}</dd></div>
        <div><dt>First release year</dt><dd>{presentation.firstReleaseYear}</dd></div>
        {presentation.versionTitle !== null
          ? <div><dt>Version / edition</dt><dd>{presentation.versionTitle}</dd></div>
          : null}
        {presentation.versionParent !== null
          ? <div><dt>Version parent</dt><dd>{presentation.versionParent}</dd></div>
          : null}
        {presentation.parentGame !== null
          ? <div><dt>Parent game</dt><dd>{presentation.parentGame}</dd></div>
          : null}
        {!hasRelationship ? <div className={styles.wideDetail}>
          <dt>Version / parent context</dt><dd>Not supplied by IGDB.</dd>
        </div> : null}
        {candidate.developer_names.length > 0
          ? <div><dt>Developers</dt><dd>{joined(candidate.developer_names)}</dd></div> : null}
        {candidate.publisher_names.length > 0
          ? <div><dt>Publishers</dt><dd>{joined(candidate.publisher_names)}</dd></div> : null}
        {candidate.platforms.length > 0
          ? <div><dt>Platforms</dt><dd>{joined(candidate.platforms)}</dd></div> : null}
      </dl>
      <p className={styles.trustBoundary}>
        IGDB and repository-projected identity context — not independent verification,
        accepted evidence, or quality scoring. Explicit analyst confirmation is required.
      </p>
      <p>
        Selecting this exact IGDB record makes the current automatic profile report eligible.
        Generation remains explicit.
      </p>
      <details className={styles.candidateDisclosure}>
        <summary>{disclosureName}</summary>
        <CandidateContextList heading="Alternative titles"
          values={presentation.alternativeTitles} />
        <CandidateContextList heading="Localized titles"
          values={presentation.localizedTitles} />
        <CandidateContextList heading="Why this IGDB result appeared"
          values={presentation.matchReasons} />
        <CandidateContextList heading="Ambiguity and limitations"
          values={presentation.ambiguityNotes} />
      </details>
      <div className={styles.cardActions}>
        {candidate.identity_provenance.entity_url ? <a
          href={candidate.identity_provenance.entity_url}
          target="_blank"
          rel="noopener noreferrer"
        >Open {candidate.canonical_title} on IGDB</a> : <p className={styles.linkUnavailable}>
          IGDB record link unavailable from this response.
        </p>}
        <Button disabled={disabled} onClick={onConfirm} type="button" variant="contained">
          Select {candidate.canonical_title} for report
        </Button>
      </div>
    </CardContent>
  </Card>;
}

function CandidateContextList({
  heading,
  values
}: {
  heading: string;
  values: string[];
}) {
  return <section className={styles.contextSection}>
    <h5>{heading}</h5>
    {values.length > 0 ? <ul>
      {values.map((value, index) => <li key={`${index}-${value}`}>{value}</li>)}
    </ul> : <p>Not supplied by IGDB.</p>}
  </section>;
}
