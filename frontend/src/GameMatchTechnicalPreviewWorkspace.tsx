import {
  type ChangeEvent,
  type FormEvent,
  useEffect,
  useLayoutEffect,
  useRef,
  useState
} from "react";

import Button from "./components/ui/button";
import { Card, Typography } from "./components/ui/surface";

import { isAbortError } from "./api";
import { isJointIdentity, type JointIdentity } from "./jointReport";
import { JointReportWorkspace } from "./JointReportWorkspace";
import { SteamCandidates } from "./SteamCandidatePanel";
import { useReportWorkflow, type WorkflowReply, type ReportCapture,
  type ProfileReport, type SteamReport } from "./reportWorkflow";
import {
  AutomaticResearchReportResult,
  type AutomaticReportResultTab
} from "./AutomaticResearchReportResult";
import { AutomaticResearchReportWorkspace } from "./AutomaticResearchReportWorkspace";
import type {
  SelectedReportCore,
  SelectedAutomaticReportResearchObject,
  SelectedIgdbSteamAutomaticReportResearchObject,
  SelectedWikidataAutomaticReportResearchObject,
  SelectedIgdbWikidataAutomaticReportResearchObject
} from "./automaticResearchReport";
import { EnvelopeMessages } from "./EnvelopeMessages";
import type { GameResearchDiagnosticsSnapshot } from "./gameResearchDiagnostics";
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
import { selectedHadesIgdbMember } from "./gameIdentityIgdbSelection";
import { StatusChip } from "./components/StatusChip";
// Shared notices above are presentation values, never filesystem wire envelopes.
import styles from "./GameMatchTechnicalPreviewWorkspace.module.css";
import buttonStyles from "./styles/shared/button.module.css";
import cardStyles from "./styles/shared/card.module.css";

type SearchState = "idle" | "pending" | "completed" | "failed" | "canceled";
type ReportState = "idle" | "pending" | "completed" | "failed";
type VisibleResultFamily = "profile" | "steam";

interface ProviderNeutralSteamBinding {
  selectedMatchId: string;
  aggregationRevision: string;
  selectionRevision: number;
  igdbMemberRecordId: string;
  igdbId: number;
  selectedIgdbTitle: string;
  steamAppId: number;
  steamExpectedTitle: string;
  bindingRevision: number;
}

interface GameResearchWorkspaceProps {
  active: boolean;
  onDiagnosticsChange?: (snapshot: GameResearchDiagnosticsSnapshot) => void;
  onUseManualResearch?: (title: string, sourceRevision: string) => void;
}

const INITIAL_VALUES: GameIdentityMatchInputValues = {
  gameName: "",
  language: "en",
  platform: "",
  region: "",
  releaseOrEdition: ""
};

const providerLabel = (provider: "wikidata" | "igdb") =>
  provider === "wikidata" ? "Wikidata" : "IGDB";

export function readableCode(value: string): string {
  return value.replaceAll("_", " ");
}

export function capabilityLabel(value: boolean): string {
  return value ? "Yes" : "No";
}

export function ProviderStatusRows({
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

export function OriginalProviderRecord({ record }: { record: ProviderIdentityRecord }) {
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

export function CapabilityRows({ match }: { match: GameIdentityMatch }) {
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
  onChange,
  onClear,
  onUseManualResearch,
  profileDispatchFamily,
  steamEligible
}: {
  selected: SelectedGameIdentity;
  headingRef: React.RefObject<HTMLHeadingElement | null>;
  onChange: () => void;
  onClear: () => void;
  onUseManualResearch?: () => void;
  profileDispatchFamily: "igdb" | "wikidata" | "igdb_wikidata" | null;
  steamEligible: boolean;
}) {
  return <Card aria-labelledby="selected-game-identity-heading" className={[cardStyles.panel, styles.selected].join(" ")} component="section">
    <Typography component="h3" id="selected-game-identity-heading" ref={headingRef} tabIndex={-1} variant="h3">
      Selected game identity
    </Typography>
    <Typography component="p"><strong>{selected.displayTitle}</strong></Typography>
    <dl className={styles.detailList}>
      <div><dt>Source coverage available</dt><dd>{selected.capabilities.source_coverage_available.map(providerLabel).join(" + ")}</dd></div>
      <div><dt>Match classification</dt><dd>{readableCode(selected.matchClassification)}</dd></div>
      <div><dt>Profile report</dt><dd>{profileDispatchFamily ? readableCode(profileDispatchFamily) : "Unavailable"}</dd></div>
      <div><dt>Steam-backed report</dt><dd>{steamEligible ? "Eligible after explicit binding" : "Unavailable for this selection"}</dd></div>
    </dl>
    <details className={styles.originalRecords}>
      <summary>Technical identity details</summary>
      <dl className={styles.detailList}>
        <div><dt>Match ID</dt><dd><code>{selected.selectedMatchId}</code></dd></div>
        <div><dt>Aggregation revision</dt><dd><code>{selected.aggregationRevision}</code></dd></div>
        <div><dt>Selection revision</dt><dd>{selected.selectionRevision}</dd></div>
        <div><dt>Source references</dt><dd>{selected.sourceReferences.map((reference) =>
          `${providerLabel(reference.provider)} ${String(reference.providerRecordId)}`).join(" · ")}</dd></div>
      </dl>
    </details>
    <Typography component="p">This volatile identity scope is not report evidence.</Typography>
    <div className={styles.actions}>
      <Button className={[buttonStyles.button, buttonStyles.secondary].join(" ")} onClick={onChange} type="button">Change game</Button>
      <Button className={[buttonStyles.button, buttonStyles.secondary].join(" ")} onClick={onClear} type="button">Clear game research</Button>
      {onUseManualResearch ? <Button className={[buttonStyles.button, buttonStyles.secondary].join(" ")} onClick={onUseManualResearch} type="button">Use selected game for Manual research</Button> : null}
    </div>
  </Card>;
}

export function GameResearchWorkspace({
  active,
  onDiagnosticsChange = () => undefined,
  onUseManualResearch
}: GameResearchWorkspaceProps) {
  const { kind: workflowKind, current: workflowCurrent, canGenerate, onInvalidation, resolveGameIdentityMatches, runIgdbGameProfileResearchReport,
    runItadPriceSnapshot, runAvailableReport, runWikidataGameProfileResearchReport, runIgdbWikidataGameProfileResearchReport } = useReportWorkflow();
  const [values, setValues] = useState<GameIdentityMatchInputValues>(INITIAL_VALUES);
  const [inputErrors, setInputErrors] = useState<GameIdentityMatchInputErrors>({});
  const [state, setState] = useState<SearchState>("idle");
  const [jointIdentity, setJointIdentity] = useState<JointIdentity | null>(null);
  const [jointReportAvailable, setJointReportAvailable] = useState(false);
  const [result, setResult] = useState<GameIdentityMatchResolveData | null>(null);
  const [envelope, setEnvelope] = useState<WorkflowReply<GameIdentityMatchResolveData> | null>(null);
  const [selected, setSelected] = useState<SelectedGameIdentity | null>(null);
  const [announcement, setAnnouncement] = useState("");
  const [reportState, setReportState] = useState<ReportState>("idle");
  const [reportResult, setReportResult] = useState<ProfileReport | null>(null);
  const [reportCapture, setReportCapture] = useState<ReportCapture | undefined>(undefined);
  const [reportEnvelope, setReportEnvelope] = useState<WorkflowReply<ProfileReport> | null>(null);
  const [reportTargetKey, setReportTargetKey] = useState<string | null>(null);
  const [steamBinding, setSteamBinding] = useState<ProviderNeutralSteamBinding | null>(null);
  const [steamResult, setSteamResult] = useState<SteamReport | null>(null);
  const [steamCapture, setSteamCapture] = useState<ReportCapture | undefined>(undefined);
  const [steamRunStatus, setSteamRunStatus] = useState<"idle" | "running" | "completed" | "failed">("idle");
  const [visibleResultFamily, setVisibleResultFamily] =
    useState<VisibleResultFamily>("profile");
  const [activeReportTab, setActiveReportTab] = useState<AutomaticReportResultTab>("report");
  const [inspectedClaimId, setInspectedClaimId] = useState<string | null>(null);
  const controllerRef = useRef<AbortController | null>(null);
  const reportControllerRef = useRef<AbortController | null>(null);
  const requestRevision = useRef(0);
  const reportRequestRevision = useRef(0);
  const selectionRevision = useRef(0);
  const bindingRevision = useRef(0);
  const resultsHeading = useRef<HTMLHeadingElement>(null);
  const selectedHeading = useRef<HTMLHeadingElement>(null);
  const resolveButton = useRef<HTMLButtonElement>(null);
  const lastSelectButton = useRef<HTMLButtonElement | null>(null);
  const inspectorOpener = useRef<HTMLButtonElement | null>(null);
  const manualScopeActionRevision = useRef(0);
  const alive = useRef(false);
  const activeWorkspace = useRef(active);
  activeWorkspace.current = active;
  function cancelPending(): void {
    requestRevision.current += 1; controllerRef.current?.abort();
    reportRequestRevision.current += 1; reportControllerRef.current?.abort();
    manualScopeActionRevision.current += 1;
  }
  function queueFocus(target: () => HTMLElement | null): void {
    const revisions = [requestRevision.current, reportRequestRevision.current, selectionRevision.current, bindingRevision.current];
    globalThis.setTimeout(() => {
      if (!alive.current || !activeWorkspace.current || !workflowCurrent() ||
          revisions.some((value, index) => value !== [requestRevision.current, reportRequestRevision.current, selectionRevision.current, bindingRevision.current][index])) return;
      const element = target();
      if (element?.isConnected && !element.closest("[hidden]")) element.focus();
    }, 0);
  }
  useEffect(() => {
    alive.current = true;
    const unregister = onInvalidation(cancelPending);
    return () => { alive.current = false; unregister(); cancelPending(); };
  }, [onInvalidation]);
  useEffect(() => {
    if (active) return;
    cancelPending();
    setState("idle"); setReportState("idle");
  }, [active]);
  useEffect(() => {
    if (active && workflowCurrent() && state === "completed" && result) queueFocus(() => resultsHeading.current);
  }, [active, result, state]);
  useEffect(() => {
    if (active && workflowCurrent() && selected) queueFocus(() => selectedHeading.current);
  }, [active, selected]);
  useLayoutEffect(() => {
    if (active && workflowCurrent() && reportState === "completed" && reportResult) {
      // Commit the result focus before the user can open an evidence inspector.
      const heading = document.getElementById("primary-game-research-report-result-heading");
      if (heading?.isConnected && !heading.closest("[hidden]")) heading.focus();
    }
  }, [active, reportResult, reportState]);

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
    clearSteamState();
    setAnnouncement("Search inputs changed. Search games again.");
  }

  function clearSteamState(): void {
    bindingRevision.current += 1;
    setSteamBinding(null);
    setSteamResult(null);
    setSteamCapture(undefined);
    setSteamRunStatus("idle");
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
      setJointIdentity(null);
      setJointReportAvailable(false);
      setReportResult(null);
      setReportCapture(undefined);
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

  function updateLanguage(event: ChangeEvent<HTMLSelectElement>): void {
    invalidateForInputEdit();
    setValues((current) => ({ ...current, language: event.target.value }));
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
      clearSteamState();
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
    clearSteamState();
    setState("pending");
    setAnnouncement("Looking up the game identity through the configured research service.");
    try {
      const nextEnvelope = await resolveGameIdentityMatches(
        validation.request,
        controller.signal
      );
      if (controller.signal.aborted || revision !== requestRevision.current) return;
      if (isJointIdentity(nextEnvelope.data)) {
        setJointIdentity(nextEnvelope.data); setResult(null); setEnvelope(null);
        setState("completed");
        setAnnouncement("Previously verified game identity ready. Generate a report to collect fresh evidence.");
        return;
      }
      const legacyData = nextEnvelope.data;
      setEnvelope({ ...nextEnvelope, data: legacyData });
      if (legacyData) {
        setResult(legacyData);
        setState("completed");
        setAnnouncement(
          `${legacyData.matches.length} provider-neutral match results ready.`
        );
      } else if (nextEnvelope.errors.some((error) =>
        error.category === "source_identity_mismatch")) {
        invalidateWholeSelection(nextEnvelope.errors.find((error) =>
          error.category === "source_identity_mismatch")?.field ?? null);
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
    clearSteamState();
    setState("canceled");
    setAnnouncement("Game search canceled. The prior result remains reviewable.");
    queueFocus(() => resolveButton.current);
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
    clearSteamState();
    setAnnouncement("Game research cleared.");
    queueFocus(() => resolveButton.current);
  }

  function selectMatch(match: GameIdentityMatch, trigger: HTMLButtonElement): void {
    if (!result || !workflowCurrent() || !activeWorkspace.current) return;
    lastSelectButton.current = trigger;
    selectionRevision.current += 1;
    const next = buildSelectedGameIdentity(result, match, selectionRevision.current);
    clearReport(true);
    clearSteamState();
    setSelected(next);
    setAnnouncement(`${next.displayTitle} selected as volatile game identity scope.`);
  }

  function changeGame(): void {
    clearReport(true);
    clearSteamState();
    setSelected(null);
    setAnnouncement("Selected game cleared. Search results were preserved.");
    queueFocus(() => lastSelectButton.current?.isConnected ? lastSelectButton.current : resultsHeading.current);
  }

  function invalidateWholeSelection(field: string | null): void {
    requestRevision.current += 1;
    controllerRef.current?.abort();
    setState("idle");
    setResult(null);
    setEnvelope(null);
    setSelected(null);
    clearReport(true);
    clearSteamState();
    setAnnouncement(
      `Fresh source identity no longer matches ${field ?? "the selected game"}. Search and select again.`
    );
    queueMicrotask(() => resolveButton.current?.focus());
  }

  function invalidateSteamBinding(field: string | null): void {
    clearSteamState();
    setAnnouncement(
      `The Steam binding no longer matches ${field ?? "the selected product"}. Review the binding again.`
    );
    queueMicrotask(() => document.getElementById("steam-store-app-id")?.focus());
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

  async function generateIgdbReport(explicitIgdbOnly = false, itad = false): Promise<void> {
    if (!workflowCurrent() || !activeWorkspace.current || reportState === "pending") return;
    if (itad && workflowKind !== "protected") return;
    const reportSelection = itad ? selectedSteamProfileObject : explicitIgdbOnly
      ? selectedHadesIgdbMember(selected, result) : igdbReportSelection();
    if (!reportSelection || !selected) {
      setAnnouncement("Select an unambiguous Hades match with one valid IGDB member before generating an IGDB-only report.");
      return;
    }
    const key = (itad ? "itad|" : "") + igdbReportSelectionKey(reportSelection, selected);
    const label = itad ? "ITAD price snapshot" : "IGDB-only report";
    const hasCompatibleReport = reportResult?.operation === (itad
      ? "research_report_igdb_itad_price_snapshot_run" : "research_report_igdb_game_profile_run") && reportTargetKey === key;
    const failureAnnouncement = hasCompatibleReport
      ? `The ${label} failed safely. A prior compatible report remains reviewable.`
      : `The ${label} failed safely. No automatic report was published.`;
    reportControllerRef.current?.abort();
    const controller = new AbortController();
    reportControllerRef.current = controller;
    const revision = ++reportRequestRevision.current;
    setReportState("pending");
    setReportEnvelope(null);
    setAnnouncement(`Generating an ${label} for ${reportSelection.title}.`);
    try {
      const generate = itad ? runItadPriceSnapshot : runIgdbGameProfileResearchReport;
      const nextEnvelope = await generate(reportSelection, controller.signal);
      if (controller.signal.aborted || revision !== reportRequestRevision.current) return;
      setReportEnvelope(nextEnvelope);
      if (nextEnvelope.data) {
        setReportResult(nextEnvelope.data);
        setReportCapture(nextEnvelope.capture);
        setReportTargetKey(key);
        setReportState("completed");
        setVisibleResultFamily("profile");
        setActiveReportTab("report");
        setInspectedClaimId(null);
        inspectorOpener.current = null;
        setAnnouncement(itad ? "ITAD price snapshot ready." : "IGDB-only automatic report ready.");
        // The result effect moves focus after React commits the report heading.
      } else if (nextEnvelope.errors.some((error) =>
        error.category === "source_identity_mismatch")) {
        invalidateWholeSelection(nextEnvelope.errors.find((error) =>
          error.category === "source_identity_mismatch")?.field ?? null);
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
        setReportCapture(nextEnvelope.capture);
        setReportTargetKey(key);
        setReportState("completed");
        setVisibleResultFamily("profile");
        setActiveReportTab("report");
        setInspectedClaimId(null);
        inspectorOpener.current = null;
        setAnnouncement("Wikidata-only automatic report ready.");
        // The shared result layout effect owns initial report focus.
      } else if (nextEnvelope.errors.some((error) =>
        error.category === "source_identity_mismatch")) {
        invalidateWholeSelection(nextEnvelope.errors.find((error) =>
          error.category === "source_identity_mismatch")?.field ?? null);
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
        setReportCapture(nextEnvelope.capture);
        setReportTargetKey(key);
        setReportState("completed");
        setVisibleResultFamily("profile");
        setActiveReportTab("report");
        setInspectedClaimId(null);
        inspectorOpener.current = null;
        setAnnouncement("Combined IGDB and Wikidata automatic report ready.");
        // The shared result layout effect owns initial report focus.
      } else if (nextEnvelope.errors.some((error) =>
        error.category === "source_identity_mismatch")) {
        invalidateWholeSelection(nextEnvelope.errors.find((error) =>
          error.category === "source_identity_mismatch")?.field ?? null);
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
    queueFocus(() => opener);
  }

  async function generateProfileReport(): Promise<void> {
    if (!workflowCurrent() || !activeWorkspace.current || reportState === "pending" ||
      steamRunStatus === "running" || !canGenerate()) return;
    if (workflowKind !== "protected") {
      if (igdbReportSelection()) void generateIgdbReport();
      else if (wikidataReportSelection()) void generateWikidataReport();
      else if (combinedReportSelection()) void generateCombinedReport();
      return;
    }
    const selection = combinedSelection ? { kind: "combined" as const, value: combinedSelection }
      : igdbSelection ? { kind: "igdb" as const, value: igdbSelection }
        : wikidataSelection ? { kind: "wikidata" as const, value: wikidataSelection } : null;
    const key = currentReportKey;
    if (!selection || !key) return;
    reportControllerRef.current?.abort();
    const controller = new AbortController();
    reportControllerRef.current = controller;
    const revision = ++reportRequestRevision.current;
    setReportState("pending");
    setReportEnvelope(null);
    setAnnouncement("Generating a report from available sources.");
    try {
      const reply = await runAvailableReport(selection, controller.signal);
      if (controller.signal.aborted || revision !== reportRequestRevision.current) return;
      setReportEnvelope(reply);
      if (reply.data) {
        setReportResult(reply.data);
        setReportCapture(reply.capture);
        setReportTargetKey(key);
        setReportState("completed");
        setVisibleResultFamily("profile");
        setActiveReportTab("report");
        setInspectedClaimId(null);
        inspectorOpener.current = null;
        setAnnouncement(reply.warnings.some((warning) => warning.category === "partial_price_source")
          ? "Partial report ready. Missing sources are explained in the report." : "Report ready.");
      } else if (reply.errors.some((error) =>
        error.category === "source_identity_mismatch" || error.category === "itad_identity_mismatch")) {
        invalidateWholeSelection(null);
      } else {
        setReportState("failed");
        setAnnouncement("The report could not be generated. Review the report messages.");
      }
    } catch (error) {
      if (!isAbortError(error) && revision === reportRequestRevision.current) {
        setReportState("failed");
        setAnnouncement("The report could not be confirmed. No automatic retry was made.");
      }
    } finally {
      if (revision === reportRequestRevision.current) reportControllerRef.current = null;
    }
  }

  function confirmSteamBinding(steamAppId: number, steamExpectedTitle: string): void {
    if (!selected || selected.igdbId === null) return;
    const igdbReference = selected.sourceReferences.find((reference) =>
      reference.provider === "igdb" && typeof reference.providerRecordId === "number");
    if (!igdbReference) return;
    bindingRevision.current += 1;
    setSteamResult(null);
    setSteamCapture(undefined);
    setSteamBinding({
      selectedMatchId: selected.selectedMatchId,
      aggregationRevision: selected.aggregationRevision,
      selectionRevision: selected.selectionRevision,
      igdbMemberRecordId: igdbReference.recordId,
      igdbId: selected.igdbId,
      selectedIgdbTitle: igdbReference.selectedRecordTitle,
      steamAppId,
      steamExpectedTitle,
      bindingRevision: bindingRevision.current
    });
    setAnnouncement("Steam binding confirmed locally. No provider request was sent.");
  }

  function clearSteamBinding(): void {
    clearSteamState();
    setAnnouncement("Steam binding and Steam-backed current result cleared.");
  }

  function useSelectedForManualResearch(): void {
    if (!selected || !onUseManualResearch) return;
    onUseManualResearch(
      selected.displayTitle,
      `selection:${selected.selectionRevision}`
    );
  }

  function useEnteredTitleForManualResearch(): void {
    const title = values.gameName.normalize("NFC").trim();
    if (!title || !onUseManualResearch) return;
    manualScopeActionRevision.current += 1;
    onUseManualResearch(title, `entered:${manualScopeActionRevision.current}`);
  }

  function changeVisibleResultFamily(family: VisibleResultFamily): void {
    setInspectedClaimId(null);
    inspectorOpener.current = null;
    setActiveReportTab("report");
    setVisibleResultFamily(family);
    queueMicrotask(() => document.getElementById("primary-game-research-report-result-heading")?.focus());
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
  const igdbOnlySelection = selectedHadesIgdbMember(selected, result);
  const wikidataSelection = wikidataReportSelection();
  const combinedSelection = combinedReportSelection();
  const profileDispatchFamily = igdbSelection
    ? "igdb" as const
    : wikidataSelection
      ? "wikidata" as const
      : combinedSelection
        ? "igdb_wikidata" as const
        : null;
  const steamEligible = selected?.igdbId !== null && selected?.igdbId !== undefined;
  const selectedIgdbReference = selected?.sourceReferences.find((reference) =>
    reference.provider === "igdb" && typeof reference.providerRecordId === "number") ?? null;
  const selectedSteamResearchObject: SelectedIgdbSteamAutomaticReportResearchObject | null =
    steamBinding ? {
      igdbId: steamBinding.igdbId,
      selectedTitle: steamBinding.selectedIgdbTitle,
      steamAppId: steamBinding.steamAppId,
      steamExpectedTitle: steamBinding.steamExpectedTitle,
      researchObjectRevision: steamBinding.bindingRevision
    } : null;
  const selectedSteamProfileObject: SelectedAutomaticReportResearchObject | null =
    selected && selectedIgdbReference && selected.igdbId !== null ? {
      provider: "igdb",
      sourceGameId: selected.igdbId,
      title: selectedIgdbReference.selectedRecordTitle,
      selectionRevision: selected.selectionRevision
    } : null;
  const displayedIgdbSelection = workflowKind === "protected" ? igdbSelection
    : reportResult?.operation === "research_report_igdb_game_profile_run"
      ? igdbOnlySelection ?? igdbSelection : igdbSelection;
  const currentReportKey = displayedIgdbSelection && selected ?
    igdbReportSelectionKey(displayedIgdbSelection, selected) :
    wikidataSelection ? wikidataReportSelectionKey(wikidataSelection) :
    combinedSelection ? combinedReportSelectionKey(combinedSelection) : null;
  const expectedReportOperation = displayedIgdbSelection ?
    "research_report_igdb_game_profile_run" :
    wikidataSelection ? "research_report_wikidata_game_profile_run" :
    combinedSelection ? "research_report_igdb_wikidata_game_profile_run" : null;
  const compatibleReport = reportResult && currentReportKey && reportTargetKey === currentReportKey &&
    (workflowKind === "protected" || reportResult.operation === expectedReportOperation) ? reportResult : null;
  const visibleReport: SelectedReportCore | null =
    visibleResultFamily === "steam" ? steamResult : compatibleReport;
  const visibleCapture = visibleResultFamily === "steam" ? steamCapture : reportCapture;

  useEffect(() => {
    onDiagnosticsChange({
      request: values,
      result,
      selected,
      profileDispatchFamily,
      steamEligible
    });
  }, [onDiagnosticsChange, profileDispatchFamily, result, selected, steamEligible, values]);

  return <section
    aria-labelledby="game-research-workspace-heading"
    className={styles.workspace}
    hidden={!active}
  >
    <header className="gml-research-stages">
      <h2 id="game-research-workspace-heading" tabIndex={-1} className="gml-sr-only">Find and select one game</h2>
      <ol aria-label="Research steps">
        <li aria-current={!selected && !jointIdentity ? "step" : undefined}><span>01</span> Find the game</li>
        <li aria-current={(selected || jointIdentity) && !visibleReport && !jointReportAvailable ? "step" : undefined}><span>02</span> Review the scope</li>
        <li aria-current={visibleReport || jointReportAvailable ? "step" : undefined}><span>03</span> Read the evidence</li>
      </ol>
      <p>Search and selection do not generate a report or call the model. Your selection stays in this tab until you explicitly generate.</p>
    </header>

    <Card className={[cardStyles.panel, styles.formCard].join(" ")} component="section">
      <Typography component="h3" variant="h3">Search games</Typography>
      <form aria-label="Search provider-neutral game matches" className={styles.form}
        onKeyDown={event => {
          if (event.key === "Enter" && (event.nativeEvent.isComposing || event.keyCode === 229)) event.preventDefault();
        }}
        onSubmit={event => void submit(event)}>
        <div className={styles.primarySearchFields}>
          <div className={styles.searchField}>
            <label htmlFor="game-match-name">Game name</label>
            <input
              aria-describedby={inputErrors.gameName ? "game-match-name-error" : undefined}
              aria-invalid={Boolean(inputErrors.gameName)}
              id="game-match-name"
              onChange={updateValue("gameName")}
              value={values.gameName}
            />
            {inputErrors.gameName ? <p className={styles.fieldError} id="game-match-name-error">{inputErrors.gameName}</p> : null}
          </div>

          <div className={styles.languageField}>
            <label htmlFor="game-match-language">Search &amp; metadata language</label>
            <select
              aria-describedby={["game-match-language-helper", inputErrors.language ? "game-match-language-error" : null].filter(Boolean).join(" ")}
              aria-invalid={Boolean(inputErrors.language)}
              id="game-match-language"
              onChange={updateLanguage}
              value={values.language}
            >
              <option value="en">English</option>
              <option value="zh-Hans">简体中文 (Simplified Chinese)</option>
            </select>
            <p className={styles.fieldHelper} id="game-match-language-helper">
              Controls preferred identity labels and profile metadata. The interface and generated reports remain in English; Steam review sampling stays fixed to English and Simplified Chinese. Language does not select nationality, residence, region, market, or representativeness.
            </p>
            {inputErrors.language ? <p className={styles.fieldError} id="game-match-language-error">{inputErrors.language}</p> : null}
          </div>
        </div>

        <details className={styles.hints}>
          <summary>Advanced search hints</summary>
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
            Search games
          </Button>
          {state === "pending" ? <Button className={[buttonStyles.button, buttonStyles.secondary].join(" ")} onClick={cancel} type="button">
            Cancel game search
          </Button> : null}
          <Button className={[buttonStyles.button, buttonStyles.secondary].join(" ")} disabled={state === "pending"} hidden={Boolean(selected)} onClick={clearPreview} type="button">
            Clear game research
          </Button>
        </div>
        <details className={styles.hints}>
          <summary>Can't find the right game?</summary>
          {onUseManualResearch ? <>
            <Typography component="p">Use only the entered title as analyst-supplied Manual research scope. This sends no request and does not create an automatic-report selection.</Typography>
            <Button disabled={!values.gameName.trim()} onClick={useEnteredTitleForManualResearch} type="button">Use entered title for Manual research</Button>
          </> : <Typography component="p">
            Try another game name or refine the language, platform, or edition hints.
            An automatic report requires a supported match and your explicit selection.
          </Typography>}
        </details>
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
    <EnvelopeMessages errors={envelope?.errors ?? []} label="Game search messages" warnings={envelope?.warnings ?? []} />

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

    {jointIdentity && <JointReportWorkspace key={jointIdentity.verified_at}
      identity={jointIdentity} active={active} onReportAvailableChange={setJointReportAvailable} />}
    {selected ? <SelectedSummary
      headingRef={selectedHeading}
      onChange={changeGame}
      onClear={clearPreview}
      onUseManualResearch={onUseManualResearch ? useSelectedForManualResearch : undefined}
      profileDispatchFamily={profileDispatchFamily}
      selected={selected}
      steamEligible={steamEligible}
    /> : null}
    {selected && profileDispatchFamily ? <Card className={[cardStyles.panel, styles.selected].join(" ")} component="section">
      <Typography component="h3" variant="h3">Report</Typography>
      <Typography component="p">
        Uses the sources available for this game in the current session. If an optional source is unavailable,
        the report includes the remaining evidence and explains what is missing.
      </Typography>
      <Button className={[buttonStyles.button, buttonStyles.primary].join(" ")}
        disabled={reportState === "pending" || steamRunStatus === "running" || !canGenerate()}
        onClick={() => void generateProfileReport()} type="button" variant="contained">
        {reportState === "pending" ? "Generating report…" : workflowKind === "protected" ? "Generate report" : "Generate profile report"}
      </Button>
      {reportState === "pending" && compatibleReport ? <Typography component="p">The previous compatible report remains reviewable while this attempt runs.</Typography> : null}
      {reportEnvelope && (reportEnvelope.errors.length > 0 || reportEnvelope.warnings.length > 0) ? <EnvelopeMessages errors={reportEnvelope.errors} label="Report messages" warnings={reportEnvelope.warnings} /> : null}
    </Card> : null}
    {selected && !steamEligible ? <Card className={[cardStyles.panel, styles.selected].join(" ")} component="section">
      <Typography component="h3" variant="h3">Steam-backed report unavailable</Typography>
      <Typography component="p">Steam-backed reporting currently requires an exact IGDB member because the shipped report reacquires IGDB before collecting Steam Store and bounded player-feedback sources. Wikidata-only Steam attachment remains separately gated.</Typography>
    </Card> : null}
    {selected && result && result.matches.find(match => match.match_id === selected.selectedMatchId) && <SteamCandidates
      key={selected.selectedMatchId + ":" + selected.selectionRevision}
      records={result.provider_records}
      confirmable={steamEligible}
      match={result.matches.find(match => match.match_id === selected.selectedMatchId)!}
      disabled={!active || reportState === "pending" || steamRunStatus === "running" || !canGenerate()}
      onConfirm={confirmSteamBinding}
    />}
    {selected && steamEligible && selectedSteamProfileObject ? <AutomaticResearchReportWorkspace
      completedResultIdPrefix="primary-game-research-report"
      onClearSteamBinding={clearSteamBinding}
      onConfirmSteamBinding={confirmSteamBinding}
      onSteamBindingIdentityMismatch={invalidateSteamBinding}
      onSteamReportResultChange={(next, capture) => {
        setSteamResult(next);
        setSteamCapture(capture);
        if (next) {
          setVisibleResultFamily("steam");
          setAnnouncement("Steam-backed automatic report ready.");
        }
      }}
      onSteamRunStateChange={setSteamRunStatus}
      onReportRunStart={() => setSteamRunStatus("running")}
      onWholeSelectionIdentityMismatch={invalidateWholeSelection}
      renderCompletedResult={false}
      selectedIgdbSteamResearchObject={selectedSteamResearchObject}
      selectedResearchObject={selectedSteamProfileObject}
      steamOnly
      surface={active ? "selected" : "hidden"}
    /> : null}
    {compatibleReport && steamResult ? <nav aria-label="Current report family" className={styles.actions}>
      <Button disabled={visibleResultFamily === "profile"} onClick={() => changeVisibleResultFamily("profile")} type="button">Review profile report</Button>
      <Button disabled={visibleResultFamily === "steam"} onClick={() => changeVisibleResultFamily("steam")} type="button">Review Steam-backed report</Button>
    </nav> : null}
    {visibleReport ? <AutomaticResearchReportResult
        activeTab={activeReportTab}
        data={visibleReport}
        capture={visibleCapture}
        downloadsEnabled={active && reportState !== "pending" && steamRunStatus !== "running"}
        label={visibleCapture?.kind === "protected" && (visibleResultFamily === "profile"
          ? reportState === "failed" : steamRunStatus === "failed")
          ? "Previous successful report — latest attempt did not complete" : undefined}
        idPrefix="primary-game-research-report"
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

/** @deprecated G11D mounts GameResearchWorkspace on the primary route. */
export function GameMatchTechnicalPreviewWorkspace({ active }: { active: boolean }) {
  return <GameResearchWorkspace active={active} onUseManualResearch={() => undefined} />;
}
