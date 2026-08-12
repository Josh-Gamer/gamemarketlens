import {
  type ChangeEvent,
  type FormEvent,
  useEffect,
  useRef,
  useState
} from "react";

import Button from "@mui/material/Button";
import Card from "@mui/material/Card";
import Typography from "@mui/material/Typography";

import {
  isAbortError,
  resolveGameIdentityMatches,
  runIgdbGameProfileResearchReport,
  runIgdbWikidataGameProfileResearchReport,
  runWikidataGameProfileResearchReport
} from "./api";
import {
  AutomaticResearchReportResult,
  type AutomaticReportResultTab
} from "./AutomaticResearchReportResult";
import type {
  SelectedAutomaticReportResearchObject,
  SelectedIgdbAutomaticResearchReportRunData,
  SelectedWikidataAutomaticReportResearchObject,
  SelectedWikidataAutomaticResearchReportRunData,
  SelectedIgdbWikidataAutomaticReportResearchObject,
  SelectedIgdbWikidataAutomaticResearchReportRunData
} from "./automaticResearchReport";
import { EnvelopeMessages } from "./EnvelopeMessages";
import {
  buildSelectedGameIdentity,
  type GameIdentityMatch,
  type GameIdentityMatchInputErrors,
  type GameIdentityMatchInputValues,
  type GameIdentityMatchResolveData,
  type ProviderIdentityRecord,
  type ProviderStatus,
  type SelectedGameIdentity,
  validateGameIdentityMatchInput
} from "./gameIdentityMatches";
import { StatusChip } from "./components/StatusChip";
import type { ApiEnvelope } from "./types";
import styles from "./GameMatchTechnicalPreviewWorkspace.module.css";
import buttonStyles from "./styles/shared/button.module.css";
import cardStyles from "./styles/shared/card.module.css";

type SearchState = "idle" | "pending" | "completed" | "failed" | "canceled";
type ReportState = "idle" | "pending" | "completed" | "failed";

const INITIAL_VALUES: GameIdentityMatchInputValues = {
  gameName: "",
  language: "en",
  platform: "",
  region: "",
  releaseOrEdition: ""
};

const providerLabel = (provider: "wikidata" | "igdb") =>
  provider === "wikidata" ? "Wikidata" : "IGDB";

function readableCode(value: string): string {
  return value.replaceAll("_", " ");
}

function capabilityLabel(value: boolean): string {
  return value ? "Yes" : "No";
}

function ProviderStatusRows({
  heading = "Provider status",
  searching = false,
  statuses
}: {
  heading?: string;
  searching?: boolean;
  statuses: ProviderStatus[];
}) {
  return <div aria-live="polite" className={styles.providerStatus} role="status">
    <Typography component="h3" variant="h3">{heading}</Typography>
    <dl className={styles.statusList}>
      {statuses.map((status) => <div className={styles.statusRow} key={status.provider}>
        <dt>{providerLabel(status.provider)}</dt>
        <dd>
          <StatusChip
            label={searching
              ? "Searching"
              : status.status === "completed"
              ? `Completed · ${status.record_count} records`
              : readableCode(status.status)}
            tone={searching
              ? "neutral"
              : status.status === "completed"
              ? "success"
              : status.status === "failed" || status.status === "unavailable"
                ? "error"
                : "neutral"}
          />
          {!searching && status.message ? <span>{status.message}</span> : null}
        </dd>
      </div>)}
    </dl>
  </div>;
}

function OriginalProviderRecord({ record }: { record: ProviderIdentityRecord }) {
  const nativeId = String(record.provider_record_id);
  return <Card className={[cardStyles.panel, cardStyles.compact, styles.record].join(" ")} component="article">
    <div className={styles.recordHeading}>
      <Typography component="h5" variant="h5">
        {providerLabel(record.provider)} original record
      </Typography>
      <StatusChip label={`Provider order ${record.provider_order + 1}`} tone="neutral" />
    </div>
    <dl className={styles.detailList}>
      <div><dt>Native ID</dt><dd>{nativeId}</dd></div>
      <div><dt>Title</dt><dd>{record.display_title}</dd></div>
      <div><dt>Candidate ID</dt><dd><code>{record.source_candidate_id}</code></dd></div>
      <div><dt>Game context</dt><dd>{readableCode(record.game_likeness)}</dd></div>
      {record.description ? <div><dt>Description</dt><dd>{record.description}</dd></div> : null}
      {record.first_release_year ? <div><dt>First release year</dt><dd>{record.first_release_year}</dd></div> : null}
      {record.entity_class ? <div><dt>Entity class</dt><dd>{record.entity_class}</dd></div> : null}
      {record.entity_status ? <div><dt>Entity status</dt><dd>{record.entity_status}</dd></div> : null}
      {record.platforms.length ? <div><dt>Platforms</dt><dd>{record.platforms.join(", ")}</dd></div> : null}
      {record.developers.length ? <div><dt>Developers</dt><dd>{record.developers.join(", ")}</dd></div> : null}
      {record.publishers.length ? <div><dt>Publishers</dt><dd>{record.publishers.join(", ")}</dd></div> : null}
      {record.aliases.length ? <div><dt>Aliases</dt><dd>{record.aliases.join(", ")}</dd></div> : null}
      {record.localized_titles.length ? <div><dt>Localized titles</dt><dd>{record.localized_titles.join(", ")}</dd></div> : null}
      <div><dt>Candidate record</dt><dd>{record.entity_url ? <a
        aria-label={`Open ${providerLabel(record.provider)} candidate record for ${record.display_title}`}
        href={record.entity_url}
        rel="noreferrer"
        target="_blank"
      >{record.entity_url}</a> : "No strict candidate URL supplied"}</dd></div>
      <div><dt>Trust boundary</dt><dd>
        Identity-provider discovery material only; not accepted evidence, source-truth verification, or provider-wide quality validation.
      </dd></div>
    </dl>
  </Card>;
}

function CapabilityRows({ match }: { match: GameIdentityMatch }) {
  const capability = match.capabilities;
  return <dl className={styles.capabilities}>
    <div><dt>Identity selectable</dt><dd>
      <strong>{capabilityLabel(capability.identity_selectable)}</strong>
      <span>{capability.identity_selectability_explanation}</span>
    </dd></div>
    <div><dt>Current runtime report supported</dt><dd>
      <strong>{capabilityLabel(capability.runtime_report_supported)}</strong>
      <span>{capability.runtime_report_explanation}</span>
    </dd></div>
    <div><dt>Source coverage available</dt><dd>
      {capability.source_coverage_available.map(providerLabel).join(" + ")}
      <span>Identity membership only; not report evidence.</span>
    </dd></div>
    <div><dt>Report generation ready</dt><dd>
      <strong>No</strong><span>{capability.report_generation_explanation}</span>
    </dd></div>
  </dl>;
}

function MatchCard({
  data,
  match,
  onSelect
}: {
  data: GameIdentityMatchResolveData;
  match: GameIdentityMatch;
  onSelect: (match: GameIdentityMatch, trigger: HTMLButtonElement) => void;
}) {
  const records = match.member_record_ids.map((recordId) =>
    data.provider_records.find((record) => record.record_id === recordId)!);
  return <Card className={[cardStyles.panel, styles.matchCard].join(" ")} component="article">
    <div className={styles.matchHeading}>
      <div>
        <Typography component="h4" variant="h4">{match.display_title}</Typography>
        <div className={styles.badges}>
          <StatusChip label={readableCode(match.match_classification)} tone={match.presentation_group === "primary" ? "success" : "neutral"} />
          <StatusChip label={readableCode(match.game_likeness)} tone={match.game_likeness === "likely_non_game" ? "error" : "neutral"} />
          {records.map((record) => <StatusChip key={record.record_id} label={providerLabel(record.provider)} tone="neutral" />)}
          <StatusChip label={`${records.length} source${records.length === 1 ? "" : "s"}`} tone="neutral" />
        </div>
      </div>
      {match.capabilities.identity_selectable ? <Button
        className={[buttonStyles.button, buttonStyles.primary].join(" ")}
        onClick={(event) => onSelect(match, event.currentTarget)}
        type="button"
        variant="contained"
      >Select {match.display_title}</Button> : null}
    </div>
    <ul className={styles.reasonList}>
      {match.match_explanations.map((explanation) => <li key={explanation}>{explanation}</li>)}
      {match.ambiguity_notes.map((note) => <li key={note}>{note}</li>)}
      {match.relation_notes.map((note) => <li key={note}>{note}</li>)}
    </ul>
    {!match.capabilities.identity_selectable ? <p className={styles.disabledReason}>
      Not selectable: {match.capabilities.identity_selectability_explanation}
    </p> : null}
    <CapabilityRows match={match} />
    <details className={styles.originalRecords}>
      <summary>Original provider records retained ({records.length})</summary>
      <div className={styles.recordGrid}>
        {records.map((record) => <OriginalProviderRecord key={record.record_id} record={record} />)}
      </div>
    </details>
  </Card>;
}

function SelectedSummary({
  selected,
  headingRef,
  onClear
}: {
  selected: SelectedGameIdentity;
  headingRef: React.RefObject<HTMLHeadingElement | null>;
  onClear: () => void;
}) {
  return <Card aria-labelledby="selected-game-identity-heading" className={[cardStyles.panel, styles.selected].join(" ")} component="section">
    <Typography component="h3" id="selected-game-identity-heading" ref={headingRef} tabIndex={-1} variant="h3">
      Selected game identity
    </Typography>
    <Typography component="p"><strong>{selected.displayTitle}</strong></Typography>
    <dl className={styles.detailList}>
      <div><dt>Match ID</dt><dd><code>{selected.selectedMatchId}</code></dd></div>
      <div><dt>Aggregation revision</dt><dd><code>{selected.aggregationRevision}</code></dd></div>
      <div><dt>Selection revision</dt><dd>{selected.selectionRevision}</dd></div>
      <div><dt>Source references</dt><dd>{selected.sourceReferences.map((reference) =>
        `${providerLabel(reference.provider)} ${String(reference.providerRecordId)}`).join(" · ")}</dd></div>
      <div><dt>Identity selectable</dt><dd>{capabilityLabel(selected.capabilities.identity_selectable)}</dd></div>
      <div><dt>Current runtime report supported</dt><dd>{capabilityLabel(selected.capabilities.runtime_report_supported)}</dd></div>
      <div><dt>Source coverage available</dt><dd>{selected.capabilities.source_coverage_available.map(providerLabel).join(" + ")}</dd></div>
      <div><dt>Report generation ready</dt><dd>No</dd></div>
    </dl>
    <Typography component="p">This selection is volatile scope, not evidence.</Typography>
    <Button className={[buttonStyles.button, buttonStyles.secondary].join(" ")} onClick={onClear} type="button">
      Clear selected game
    </Button>
  </Card>;
}

export function GameMatchTechnicalPreviewWorkspace({ active }: { active: boolean }) {
  const [values, setValues] = useState<GameIdentityMatchInputValues>(INITIAL_VALUES);
  const [inputErrors, setInputErrors] = useState<GameIdentityMatchInputErrors>({});
  const [state, setState] = useState<SearchState>("idle");
  const [result, setResult] = useState<GameIdentityMatchResolveData | null>(null);
  const [envelope, setEnvelope] = useState<ApiEnvelope<GameIdentityMatchResolveData> | null>(null);
  const [selected, setSelected] = useState<SelectedGameIdentity | null>(null);
  const [announcement, setAnnouncement] = useState("");
  const [reportState, setReportState] = useState<ReportState>("idle");
  const [reportResult, setReportResult] = useState<
    SelectedIgdbAutomaticResearchReportRunData |
    SelectedWikidataAutomaticResearchReportRunData |
    SelectedIgdbWikidataAutomaticResearchReportRunData | null
  >(null);
  const [reportEnvelope, setReportEnvelope] = useState<ApiEnvelope<
    SelectedIgdbAutomaticResearchReportRunData |
    SelectedWikidataAutomaticResearchReportRunData |
    SelectedIgdbWikidataAutomaticResearchReportRunData
  > | null>(null);
  const [reportTargetKey, setReportTargetKey] = useState<string | null>(null);
  const [activeReportTab, setActiveReportTab] = useState<AutomaticReportResultTab>("report");
  const [inspectedClaimId, setInspectedClaimId] = useState<string | null>(null);
  const controllerRef = useRef<AbortController | null>(null);
  const reportControllerRef = useRef<AbortController | null>(null);
  const requestRevision = useRef(0);
  const reportRequestRevision = useRef(0);
  const selectionRevision = useRef(0);
  const resultsHeading = useRef<HTMLHeadingElement>(null);
  const selectedHeading = useRef<HTMLHeadingElement>(null);
  const resolveButton = useRef<HTMLButtonElement>(null);
  const lastSelectButton = useRef<HTMLButtonElement | null>(null);
  const inspectorOpener = useRef<HTMLButtonElement | null>(null);

  useEffect(() => () => {
    requestRevision.current += 1;
    controllerRef.current?.abort();
    reportRequestRevision.current += 1;
    reportControllerRef.current?.abort();
  }, []);

  useEffect(() => {
    if (state === "completed" && result) resultsHeading.current?.focus();
  }, [result, state]);

  useEffect(() => {
    if (selected) selectedHeading.current?.focus();
  }, [selected]);

  function invalidateForInputEdit(): void {
    requestRevision.current += 1;
    controllerRef.current?.abort();
    controllerRef.current = null;
    setInputErrors({});
    setState("idle");
    setResult(null);
    setEnvelope(null);
    setSelected(null);
    clearReport(true);
    setAnnouncement("Preview inputs changed. Resolve game matches again.");
  }

  function clearReport(clearCompleted: boolean): void {
    reportRequestRevision.current += 1;
    reportControllerRef.current?.abort();
    reportControllerRef.current = null;
    setReportState("idle");
    setReportEnvelope(null);
    setInspectedClaimId(null);
    inspectorOpener.current = null;
    if (clearCompleted) {
      setReportResult(null);
      setReportTargetKey(null);
      setActiveReportTab("report");
    }
  }

  function updateValue(field: keyof GameIdentityMatchInputValues) {
    return (event: ChangeEvent<HTMLInputElement>) => {
      invalidateForInputEdit();
      setValues((current) => ({ ...current, [field]: event.target.value }));
    };
  }

  async function submit(event: FormEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault();
    const validation = validateGameIdentityMatchInput(values);
    setInputErrors(validation.errors);
    if (!validation.request) {
      requestRevision.current += 1;
      controllerRef.current?.abort();
      setSelected(null);
      clearReport(true);
      setResult(null);
      setEnvelope(null);
      setState("failed");
      setAnnouncement("Match search was not sent because the form is invalid.");
      return;
    }
    controllerRef.current?.abort();
    const controller = new AbortController();
    controllerRef.current = controller;
    const revision = ++requestRevision.current;
    setSelected(null);
    clearReport(true);
    setState("pending");
    setAnnouncement("Searching Wikidata and IGDB through one aggregate request.");
    try {
      const nextEnvelope = await resolveGameIdentityMatches(
        validation.request,
        controller.signal
      );
      if (controller.signal.aborted || revision !== requestRevision.current) return;
      setEnvelope(nextEnvelope);
      if (nextEnvelope.data) {
        setResult(nextEnvelope.data);
        setState("completed");
        setAnnouncement(
          `${nextEnvelope.data.matches.length} provider-neutral match results ready.`
        );
      } else {
        setState("failed");
        setAnnouncement("The match search failed safely. A prior result remains reviewable.");
      }
    } catch (error) {
      if (!isAbortError(error) && revision === requestRevision.current) {
        setState("failed");
        setAnnouncement("The match search failed safely. A prior result remains reviewable.");
      }
    } finally {
      if (revision === requestRevision.current) controllerRef.current = null;
    }
  }

  function cancel(): void {
    requestRevision.current += 1;
    controllerRef.current?.abort();
    controllerRef.current = null;
    setSelected(null);
    clearReport(true);
    setState("canceled");
    setAnnouncement("Match search canceled. The prior result remains reviewable.");
    globalThis.setTimeout(() => resolveButton.current?.focus(), 0);
  }

  function clearPreview(): void {
    requestRevision.current += 1;
    controllerRef.current?.abort();
    controllerRef.current = null;
    setValues(INITIAL_VALUES);
    setInputErrors({});
    setState("idle");
    setResult(null);
    setEnvelope(null);
    setSelected(null);
    clearReport(true);
    setAnnouncement("Game match technical preview cleared.");
    globalThis.setTimeout(() => resolveButton.current?.focus(), 0);
  }

  function selectMatch(match: GameIdentityMatch, trigger: HTMLButtonElement): void {
    if (!result) return;
    lastSelectButton.current = trigger;
    selectionRevision.current += 1;
    const next = buildSelectedGameIdentity(result, match, selectionRevision.current);
    clearReport(true);
    setSelected(next);
    setAnnouncement(`${next.displayTitle} selected as volatile game identity scope.`);
  }

  function clearSelected(): void {
    clearReport(true);
    setSelected(null);
    setAnnouncement("Selected game identity cleared.");
    globalThis.setTimeout(() => {
      if (lastSelectButton.current?.isConnected) lastSelectButton.current.focus();
      else resultsHeading.current?.focus();
    }, 0);
  }

  function igdbReportSelection(): SelectedAutomaticReportResearchObject | null {
    if (!selected || !result || !selected.capabilities.identity_selectable ||
        !selected.capabilities.runtime_report_supported ||
        selected.capabilities.source_coverage_available.length !== 1 ||
        selected.capabilities.source_coverage_available[0] !== "igdb" ||
        selected.matchClassification !== "single_source" ||
        !Number.isSafeInteger(selected.igdbId) || selected.igdbId === null ||
        selected.igdbId < 1 || selected.wikidataQid !== null) return null;
    return {
      provider: "igdb",
      sourceGameId: selected.igdbId,
      title: selected.displayTitle,
      selectionRevision: selected.selectionRevision
    };
  }

  function wikidataReportSelection(): SelectedWikidataAutomaticReportResearchObject | null {
    if (!selected || !result || !selected.capabilities.runtime_report_supported ||
        selected.capabilities.source_coverage_available.length !== 1 ||
        selected.capabilities.source_coverage_available[0] !== "wikidata" ||
        !selected.wikidataQid) return null;
    return {
      wikidataQid: selected.wikidataQid,
      selectedTitle: selected.displayTitle,
      selectedMatchId: selected.selectedMatchId,
      aggregationRevision: selected.aggregationRevision,
      selectionRevision: selected.selectionRevision,
      requestedLanguage: result.requested_language
    };
  }

  function combinedReportSelection(): SelectedIgdbWikidataAutomaticReportResearchObject | null {
    if (!selected || !result || !selected.capabilities.identity_selectable ||
        !selected.capabilities.runtime_report_supported ||
        selected.capabilities.source_coverage_available.join(",") !== "wikidata,igdb" ||
        !["strong_match", "possible_match"].includes(selected.matchClassification)) return null;
    const wikidata = selected.sourceReferences.find((item) => item.provider === "wikidata");
    const igdb = selected.sourceReferences.find((item) => item.provider === "igdb");
    if (!wikidata || !igdb || typeof wikidata.providerRecordId !== "string" ||
        typeof igdb.providerRecordId !== "number") return null;
    return {
      selectedMatchId: selected.selectedMatchId,
      selectedTitle: selected.displayTitle,
      matchClassification: selected.matchClassification as "strong_match" | "possible_match",
      aggregationRevision: selected.aggregationRevision,
      selectionRevision: selected.selectionRevision,
      memberSourceReferences: [wikidata, igdb],
      requestedLanguage: result.requested_language
    };
  }

  function igdbReportSelectionKey(
    value: SelectedAutomaticReportResearchObject,
    identity: SelectedGameIdentity
  ): string {
    return ["igdb", identity.selectedMatchId, identity.aggregationRevision,
      String(value.selectionRevision), String(value.sourceGameId), value.title].join("|");
  }

  function wikidataReportSelectionKey(
    value: SelectedWikidataAutomaticReportResearchObject
  ): string {
    return ["wikidata", value.selectedMatchId, value.aggregationRevision,
      String(value.selectionRevision), value.wikidataQid,
      value.requestedLanguage].join("|");
  }

  function combinedReportSelectionKey(
    value: SelectedIgdbWikidataAutomaticReportResearchObject
  ): string {
    return ["combined", value.selectedMatchId, value.matchClassification,
      value.aggregationRevision, String(value.selectionRevision),
      value.requestedLanguage, ...value.memberSourceReferences.map((reference) =>
        `${reference.provider}:${reference.recordId}:${String(reference.providerRecordId)}:${reference.selectedRecordTitle}`)
    ].join("|");
  }

  async function generateIgdbReport(): Promise<void> {
    const reportSelection = igdbReportSelection();
    if (!reportSelection || !selected) return;
    const key = igdbReportSelectionKey(reportSelection, selected);
    const hasCompatibleReport = reportResult?.operation ===
      "research_report_igdb_game_profile_run" && reportTargetKey === key;
    const failureAnnouncement = hasCompatibleReport
      ? "The IGDB-only report failed safely. A prior compatible report remains reviewable."
      : "The IGDB-only report failed safely. No automatic report was published.";
    reportControllerRef.current?.abort();
    const controller = new AbortController();
    reportControllerRef.current = controller;
    const revision = ++reportRequestRevision.current;
    setReportState("pending");
    setReportEnvelope(null);
    setAnnouncement(`Generating an IGDB-only report for ${reportSelection.title}.`);
    try {
      const nextEnvelope = await runIgdbGameProfileResearchReport(
        reportSelection,
        controller.signal
      );
      if (controller.signal.aborted || revision !== reportRequestRevision.current) return;
      setReportEnvelope(nextEnvelope);
      if (nextEnvelope.data) {
        setReportResult(nextEnvelope.data);
        setReportTargetKey(key);
        setReportState("completed");
        setActiveReportTab("report");
        setInspectedClaimId(null);
        inspectorOpener.current = null;
        setAnnouncement("IGDB-only automatic report ready.");
        globalThis.setTimeout(() =>
          document.getElementById("automatic-report-result-heading")?.focus(), 0);
      } else {
        setReportState("failed");
        setAnnouncement(failureAnnouncement);
      }
    } catch (error) {
      if (!isAbortError(error) && revision === reportRequestRevision.current) {
        setReportState("failed");
        setAnnouncement(failureAnnouncement);
      }
    } finally {
      if (revision === reportRequestRevision.current) reportControllerRef.current = null;
    }
  }

  async function generateWikidataReport(): Promise<void> {
    const reportSelection = wikidataReportSelection();
    if (!reportSelection) return;
    const key = wikidataReportSelectionKey(reportSelection);
    const hasCompatibleReport = reportResult?.operation ===
      "research_report_wikidata_game_profile_run" && reportTargetKey === key;
    const failureAnnouncement = hasCompatibleReport
      ? "The Wikidata-only report failed safely. A prior compatible report remains reviewable."
      : "The Wikidata-only report failed safely. No automatic report was published.";
    reportControllerRef.current?.abort();
    const controller = new AbortController();
    reportControllerRef.current = controller;
    const revision = ++reportRequestRevision.current;
    setReportState("pending");
    setReportEnvelope(null);
    setAnnouncement(`Generating a Wikidata-only report for ${reportSelection.selectedTitle}.`);
    try {
      const nextEnvelope = await runWikidataGameProfileResearchReport(
        reportSelection,
        controller.signal
      );
      if (controller.signal.aborted || revision !== reportRequestRevision.current) return;
      setReportEnvelope(nextEnvelope);
      if (nextEnvelope.data) {
        setReportResult(nextEnvelope.data);
        setReportTargetKey(key);
        setReportState("completed");
        setActiveReportTab("report");
        setInspectedClaimId(null);
        inspectorOpener.current = null;
        setAnnouncement("Wikidata-only automatic report ready.");
        globalThis.setTimeout(() =>
          document.getElementById("automatic-report-result-heading")?.focus(), 0);
      } else {
        setReportState("failed");
        setAnnouncement(failureAnnouncement);
      }
    } catch (error) {
      if (!isAbortError(error) && revision === reportRequestRevision.current) {
        setReportState("failed");
        setAnnouncement(failureAnnouncement);
      }
    } finally {
      if (revision === reportRequestRevision.current) reportControllerRef.current = null;
    }
  }

  function invalidateCombinedSelection(): void {
    requestRevision.current += 1;
    controllerRef.current?.abort();
    controllerRef.current = null;
    reportRequestRevision.current += 1;
    reportControllerRef.current?.abort();
    reportControllerRef.current = null;
    setState("idle");
    setResult(null);
    setEnvelope(null);
    setSelected(null);
    lastSelectButton.current = null;
    setReportState("idle");
    setReportEnvelope(null);
    setReportResult(null);
    setReportTargetKey(null);
    setActiveReportTab("report");
    setInspectedClaimId(null);
    inspectorOpener.current = null;
    setAnnouncement(
      "Fresh source identity no longer matches the selected game. " +
      "Resolve game matches and select again."
    );
    globalThis.setTimeout(() => resolveButton.current?.focus(), 0);
  }

  async function generateCombinedReport(): Promise<void> {
    const reportSelection = combinedReportSelection();
    if (!reportSelection) return;
    const key = combinedReportSelectionKey(reportSelection);
    const hasCompatibleReport = reportResult?.operation ===
      "research_report_igdb_wikidata_game_profile_run" && reportTargetKey === key;
    const failureAnnouncement = hasCompatibleReport
      ? "The combined report failed safely. A prior compatible report remains reviewable."
      : "The combined report failed safely. No automatic report was published.";
    reportControllerRef.current?.abort();
    const controller = new AbortController();
    reportControllerRef.current = controller;
    const revision = ++reportRequestRevision.current;
    setReportState("pending");
    setReportEnvelope(null);
    setAnnouncement(`Generating the combined report for ${reportSelection.selectedTitle}.`);
    try {
      const nextEnvelope = await runIgdbWikidataGameProfileResearchReport(
        reportSelection,
        controller.signal
      );
      if (controller.signal.aborted || revision !== reportRequestRevision.current) return;
      setReportEnvelope(nextEnvelope);
      if (nextEnvelope.data) {
        setReportResult(nextEnvelope.data);
        setReportTargetKey(key);
        setReportState("completed");
        setActiveReportTab("report");
        setInspectedClaimId(null);
        inspectorOpener.current = null;
        setAnnouncement("Combined IGDB and Wikidata automatic report ready.");
        globalThis.setTimeout(() =>
          document.getElementById("automatic-report-result-heading")?.focus(), 0);
      } else if (nextEnvelope.errors.some((error) =>
        error.category === "source_identity_mismatch")) {
        invalidateCombinedSelection();
      } else {
        setReportState("failed");
        setAnnouncement(failureAnnouncement);
      }
    } catch (error) {
      if (!isAbortError(error) && revision === reportRequestRevision.current) {
        setReportState("failed");
        setAnnouncement(failureAnnouncement);
      }
    } finally {
      if (revision === reportRequestRevision.current) reportControllerRef.current = null;
    }
  }

  function changeReportTab(tab: AutomaticReportResultTab): void {
    setActiveReportTab(tab);
    setInspectedClaimId(null);
    inspectorOpener.current = null;
  }

  function inspectReportEvidence(claimId: string, opener: HTMLButtonElement): void {
    inspectorOpener.current = opener;
    setInspectedClaimId(claimId);
  }

  function closeReportInspector(): void {
    setInspectedClaimId(null);
    const opener = inspectorOpener.current;
    inspectorOpener.current = null;
    globalThis.setTimeout(() => opener?.isConnected && opener.focus(), 0);
  }

  const pendingStatuses: ProviderStatus[] = ["wikidata", "igdb"].map((provider) => ({
    provider: provider as "wikidata" | "igdb",
    status: "empty",
    record_count: 0,
    warning_categories: [],
    error_category: null,
    message: "Searching"
  }));
  const primaryMatches = result?.matches.filter((match) => match.presentation_group === "primary") ?? [];
  const secondaryMatches = result?.matches.filter((match) => match.presentation_group === "secondary") ?? [];
  const igdbSelection = igdbReportSelection();
  const wikidataSelection = wikidataReportSelection();
  const combinedSelection = combinedReportSelection();
  const currentReportKey = igdbSelection && selected ?
    igdbReportSelectionKey(igdbSelection, selected) :
    wikidataSelection ? wikidataReportSelectionKey(wikidataSelection) :
    combinedSelection ? combinedReportSelectionKey(combinedSelection) : null;
  const expectedReportOperation = igdbSelection ?
    "research_report_igdb_game_profile_run" :
    wikidataSelection ? "research_report_wikidata_game_profile_run" :
    combinedSelection ? "research_report_igdb_wikidata_game_profile_run" : null;
  const compatibleReport = reportResult && currentReportKey && expectedReportOperation &&
    reportResult.operation === expectedReportOperation && reportTargetKey === currentReportKey ?
    reportResult : null;

  return <section
    aria-labelledby="game-match-technical-preview-heading"
    className={styles.workspace}
    hidden={!active}
  >
    <Card className={[cardStyles.panel, styles.introduction].join(" ")} component="section">
      <Typography className={styles.eyebrow} component="p">Isolated technical preview</Typography>
      <Typography component="h2" id="game-match-technical-preview-heading" tabIndex={-1} variant="h2">
        Provider-neutral game match technical preview
      </Typography>
      <Typography component="p">
        This deterministic-only workspace calls the current bounded Wikidata and IGDB identity services through one backend operation. It does not change the primary Research a game route.
      </Typography>
      <ul className={styles.boundaries}>
        <li>Match aggregation itself makes no agent, LLM, or report call.</li>
        <li>Original provider records remain inspectable; discovery records are not evidence.</li>
        <li>Explicit IGDB-only and Wikidata-only selections can run their existing bounded G4 and G11B report paths in this preview.</li>
        <li>An explicit selectable IGDB + Wikidata match can run the G11C conflict-aware report. Selection and report remain volatile current-response state.</li>
      </ul>
    </Card>

    <Card className={[cardStyles.panel, styles.formCard].join(" ")} component="section">
      <Typography component="h3" variant="h3">Resolve bounded identity matches</Typography>
      <form aria-label="Resolve provider-neutral game matches" className={styles.form} onSubmit={(event) => void submit(event)}>
        <label htmlFor="game-match-name">Game name</label>
        <input
          aria-describedby={inputErrors.gameName ? "game-match-name-error" : undefined}
          aria-invalid={Boolean(inputErrors.gameName)}
          id="game-match-name"
          onChange={updateValue("gameName")}
          value={values.gameName}
        />
        {inputErrors.gameName ? <p className={styles.fieldError} id="game-match-name-error">{inputErrors.gameName}</p> : null}

        <label htmlFor="game-match-language">Preferred language</label>
        <input
          aria-describedby={inputErrors.language ? "game-match-language-error" : undefined}
          aria-invalid={Boolean(inputErrors.language)}
          id="game-match-language"
          onChange={updateValue("language")}
          value={values.language}
        />
        {inputErrors.language ? <p className={styles.fieldError} id="game-match-language-error">{inputErrors.language}</p> : null}

        <details className={styles.hints}>
          <summary>Optional IGDB hints</summary>
          <div className={styles.hintGrid}>
            <div>
              <label htmlFor="game-match-platform">Platform</label>
              <input aria-describedby={inputErrors.platform ? "game-match-platform-error" : undefined} aria-invalid={Boolean(inputErrors.platform)} id="game-match-platform" onChange={updateValue("platform")} value={values.platform} />
              {inputErrors.platform ? <p className={styles.fieldError} id="game-match-platform-error">{inputErrors.platform}</p> : null}
            </div>
            <div>
              <label htmlFor="game-match-region">Region</label>
              <input aria-describedby={inputErrors.region ? "game-match-region-error" : undefined} aria-invalid={Boolean(inputErrors.region)} id="game-match-region" onChange={updateValue("region")} value={values.region} />
              {inputErrors.region ? <p className={styles.fieldError} id="game-match-region-error">{inputErrors.region}</p> : null}
            </div>
            <div>
              <label htmlFor="game-match-edition">Release or edition</label>
              <input aria-describedby={inputErrors.releaseOrEdition ? "game-match-edition-error" : undefined} aria-invalid={Boolean(inputErrors.releaseOrEdition)} id="game-match-edition" onChange={updateValue("releaseOrEdition")} value={values.releaseOrEdition} />
              {inputErrors.releaseOrEdition ? <p className={styles.fieldError} id="game-match-edition-error">{inputErrors.releaseOrEdition}</p> : null}
            </div>
          </div>
        </details>
        <div className={styles.actions}>
          <Button className={[buttonStyles.button, buttonStyles.primary].join(" ")} disabled={state === "pending"} ref={resolveButton} type="submit" variant="contained">
            Resolve game matches
          </Button>
          {state === "pending" ? <Button className={[buttonStyles.button, buttonStyles.secondary].join(" ")} onClick={cancel} type="button">
            Cancel match search
          </Button> : null}
          <Button className={[buttonStyles.button, buttonStyles.secondary].join(" ")} disabled={state === "pending"} onClick={clearPreview} type="button">
            Clear preview
          </Button>
        </div>
      </form>
    </Card>

    {state === "pending" ? <ProviderStatusRows heading="Current provider status" searching statuses={pendingStatuses} /> : null}
    {result ? <>
      {state === "pending" ? <Typography component="p">
        Previous completed result remains reviewable while this new request is pending.
      </Typography> : null}
      <ProviderStatusRows
        heading={state === "pending" ? "Previous result provider status" : "Provider status"}
        statuses={result.provider_statuses}
      />
    </> : null}
    <EnvelopeMessages errors={envelope?.errors ?? []} label="Game match preview messages" warnings={envelope?.warnings ?? []} />

    {result ? <section aria-labelledby="game-match-results-heading" className={styles.results}>
      <div className={styles.resultHeading}>
        <Typography component="h3" id="game-match-results-heading" ref={resultsHeading} tabIndex={-1} variant="h3">
          Unified game identity matches
        </Typography>
        <StatusChip label={`${result.provider_records.length} original records retained`} tone="neutral" />
      </div>
      {primaryMatches.length ? <div className={styles.matchList}>
        {primaryMatches.map((match) => <MatchCard data={result} key={match.match_id} match={match} onSelect={selectMatch} />)}
      </div> : <Typography component="p">No identity-selectable matches are available.</Typography>}
      <section aria-labelledby="game-match-secondary-heading" className={styles.secondary}>
        <div className={styles.resultHeading}>
          <Typography component="h3" id="game-match-secondary-heading" variant="h3">Ambiguous and other results</Typography>
          <StatusChip label={String(secondaryMatches.length)} tone="neutral" />
        </div>
        {secondaryMatches.length ? <div className={styles.matchList}>
          {secondaryMatches.map((match) => <MatchCard data={result} key={match.match_id} match={match} onSelect={selectMatch} />)}
        </div> : <Typography component="p">No secondary results.</Typography>}
      </section>
    </section> : null}

    {selected ? <SelectedSummary headingRef={selectedHeading} onClear={clearSelected} selected={selected} /> : null}
    {igdbSelection ? <Card className={[cardStyles.panel, styles.selected].join(" ")} component="section">
      <Typography component="h3" variant="h3">IGDB-only automatic report</Typography>
      <Typography component="p">
        Uses the existing G4 fresh exact-ID IGDB profile path and configured bounded two-call automatic-report path. It adds no Wikidata, Steam, or another source and remains volatile and current-response-only.
      </Typography>
      <Button
        className={[buttonStyles.button, buttonStyles.primary].join(" ")}
        disabled={reportState === "pending"}
        onClick={() => void generateIgdbReport()}
        type="button"
        variant="contained"
      >{reportState === "pending" ? "Generating IGDB report…" : "Generate IGDB-only report"}</Button>
      {reportState === "pending" && compatibleReport ? <Typography component="p">
        The previous compatible report remains reviewable while this attempt runs.
      </Typography> : null}
      {reportState === "failed" ? <EnvelopeMessages
        errors={reportEnvelope?.errors ?? []}
        label="IGDB report messages"
        warnings={reportEnvelope?.warnings ?? []}
      /> : null}
    </Card> : null}
    {wikidataSelection ? <Card className={[cardStyles.panel, styles.selected].join(" ")} component="section">
      <Typography component="h3" variant="h3">Wikidata-only automatic report</Typography>
      <Typography component="p">
        Uses one fresh exact-QID Wikidata entity snapshot and the configured bounded two-call OpenAI report path. It does not combine IGDB or any second source.
      </Typography>
      <Button
        className={[buttonStyles.button, buttonStyles.primary].join(" ")}
        disabled={reportState === "pending"}
        onClick={() => void generateWikidataReport()}
        type="button"
        variant="contained"
      >{reportState === "pending" ? "Generating Wikidata report…" : "Generate Wikidata-only report"}</Button>
      {reportState === "pending" && reportResult ? <Typography component="p">
        The previous compatible report remains reviewable while this attempt runs.
      </Typography> : null}
      {reportState === "failed" ? <EnvelopeMessages
        errors={reportEnvelope?.errors ?? []}
        label="Wikidata report messages"
        warnings={reportEnvelope?.warnings ?? []}
      /> : null}
    </Card> : null}
    {combinedSelection ? <Card className={[cardStyles.panel, styles.selected].join(" ")} component="section">
      <Typography component="h3" variant="h3">Combined IGDB + Wikidata automatic report</Typography>
      <Typography component="p">
        Fresh exact-ID IGDB and exact-QID Wikidata profiles remain separate sources. Ordinary failure may publish a truthful one-source partial; source-local drift or a contradicted strong relation publishes no report.
      </Typography>
      <Button
        className={[buttonStyles.button, buttonStyles.primary].join(" ")}
        disabled={reportState === "pending"}
        onClick={() => void generateCombinedReport()}
        type="button"
        variant="contained"
      >{reportState === "pending" ? "Generating combined report…" : "Generate combined report"}</Button>
      {reportState === "pending" && compatibleReport ? <Typography component="p">
        The previous compatible report remains reviewable while this attempt runs.
      </Typography> : null}
      {reportState === "failed" ? <EnvelopeMessages
        errors={reportEnvelope?.errors ?? []}
        label="Combined report messages"
        warnings={reportEnvelope?.warnings ?? []}
      /> : null}
    </Card> : null}
    {compatibleReport ? <AutomaticResearchReportResult
        activeTab={activeReportTab}
        data={compatibleReport}
        inspectedClaimId={inspectedClaimId}
        onCloseInspector={closeReportInspector}
        onInspect={inspectReportEvidence}
        onTabChange={changeReportTab}
      /> : null}
    <p aria-live="polite" className={styles.announcement} data-state={announcement ? "populated" : "empty"} role="status">
      {announcement}
    </p>
  </section>;
}
