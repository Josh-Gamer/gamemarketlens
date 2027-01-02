import {
  type ChangeEvent,
  type FormEvent,
  useEffect,
  useId,
  useLayoutEffect,
  useRef,
  useState,
  useSyncExternalStore
} from "react";

import Button from "./components/ui/button";
import { ActivityStatus } from "./components/ActivityStatus";
import { Card, Typography } from "./components/ui/surface";

import { isAbortError } from "./api";
import { isJointIdentity, type JointIdentity } from "./jointReport";
import { isTrialSearch, type TrialSelection } from "./trialResearch";
import { nativeId, type CanonicalSource } from "./jointSelection";
import { JointReportWorkspace } from "./JointReportWorkspace";
import type { ReportLanguage } from "./reportLanguage";
import { NativeGameEntry } from "./NativeGameEntry";
import { useAccountSession } from "./AccountSessionBoundary";
import ProfileReview from "./ProfileReview";
import { orderedProfileFor, profilePending, subscribeProfile } from "./standingDelivery";
import { SteamCandidates } from "./SteamCandidatePanel";
import { useReportWorkflow, type WorkflowReply, type ReportCapture,
  type ProfileReport, type SteamReport } from "./reportWorkflow";
import {
  AutomaticResearchReportResult,
  type AutomaticReportResultTab
} from "./AutomaticResearchReportResult";
import { AutomaticResearchReportWorkspace, type RunStatus } from "./AutomaticResearchReportWorkspace";
import type {
  SelectedReportCore,
  SelectedAutomaticReportResearchObject,
  SelectedIgdbSteamAutomaticReportResearchObject,
  SelectedWikidataAutomaticReportResearchObject,
  SelectedIgdbWikidataAutomaticReportResearchObject
} from "./automaticResearchReport";
import { needsReportStatus, ProductEnvelopeMessages as EnvelopeMessages } from "./ProductEnvelopeMessages";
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
import { ReleaseEvidence } from "./ReleaseEvidence";
import { StatusChip } from "./components/StatusChip";
// Shared notices above are presentation values, never filesystem wire envelopes.
import styles from "./GameMatchTechnicalPreviewWorkspace.module.css";
import buttonStyles from "./styles/shared/button.module.css";
import cardStyles from "./styles/shared/card.module.css";
import { useInterfaceLanguage, useUiCopy, UiElement, UiText, type UiMessage } from "./i18n/InterfaceLanguage";

type SearchState = "idle" | "pending" | "verifying" | "completed" | "failed" | "canceled";
type ReportState = "idle" | "pending" | "tracked" | "completed" | "failed";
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

function useStandingSearch(account: ReturnType<typeof useAccountSession>, values: GameIdentityMatchInputValues,
  pending: boolean) {
  const snapshot = useSyncExternalStore(account?.subscribe ?? subscribeProfile, () => account?.snapshot());
  const session = snapshot?.status === "authenticated" && !snapshot.busy ? snapshot.session : null;
  const [match, setMatch] = useState<{
    session: typeof session; values: typeof values; left: () => number; notice?: import("./standingReady").ReadyNotice;
  }>();
  const stage = useSyncExternalStore(match?.notice?.subscribe ?? subscribeProfile, match?.notice?.snapshot ?? (() => undefined));
  useEffect(() => {
    if (!pending) setMatch(undefined);
    if (!session || !account?.transport.standingSearch) return;
    const { request } = validateGameIdentityMatchInput({ ...values, language: "en" });
    if (!request) return;
    let disposed = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    void account.transport.standingSearch(session, request, pending).then(end => {
      if (disposed || account.snapshot().session !== session) return;
      if (!end) return setMatch(undefined);
      const left = () => Math.min(end.utcMs - Date.now(), end.monotonicMs - performance.now());
      if (left() <= 0) return setMatch(undefined);
      setMatch({ session, values, left, notice: end.notice });
      timer = setTimeout(() => setMatch(undefined), left());
    }).catch(() => { if (!disposed) setMatch(undefined); });
    return () => { disposed = true; clearTimeout(timer); };
  }, [account, session, values, pending]);
  if (!account || !match || match.values !== values || !(match.left() > 0)) return;
  if (pending && match.notice) return stage === "submitting" ? "submitting" : "waiting";
  if (!pending && session === match.session) return match.notice ? "bind" : "readback";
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
  const t = useUiCopy();
  return <div aria-live="polite" className={styles.providerStatus} role="status">
    <Typography component="h3" variant="h3"><UiText text={heading} /></Typography>
    <dl className={styles.statusList}>
      {statuses.map((status) => <div className={styles.statusRow} key={status.provider}>
        <dt>{providerLabel(status.provider)}</dt>
        <dd>
          <StatusChip
            label={searching
              ? "Searching"
              : status.status === "unavailable" && status.error_category === "identity_configuration"
              ? "Not enabled for this search"
              : status.status === "completed"
              ? t("Completed · {count} records", { count: status.record_count })
              : readableCode(status.status)}
            tone={searching
              ? "neutral"
              : status.status === "unavailable" && status.error_category === "identity_configuration"
              ? "neutral"
              : status.status === "completed"
              ? "success"
              : status.status === "failed" || status.status === "unavailable"
                ? "error"
                : "neutral"}
          />
          {!searching && status.message ? <span><UiText text={
            status.status === "unavailable" && status.error_category === "identity_configuration"
              ? "This source was not queried. Other available sources can still be used."
              : status.status === "empty"
                ? "No matches for this search term. This does not mean the source has no record of the game. Try another known name or alias."
                : status.error_category === "identity_response_invalid"
                  ? "This source returned data that could not be validated. This is a source-processing problem, not a restriction on this game. Results from other sources remain visible."
                  : status.status === "completed"
                    ? t("Found {count} identity records.", { count: status.record_count })
                    : status.message
          } /></span> : null}
        </dd>
      </div>)}
    </dl>
  </div>;
}

export function OriginalProviderRecord({ record }: { record: ProviderIdentityRecord }) {
  const t = useUiCopy();
  const nativeId = String(record.provider_record_id);
  return <Card className={[cardStyles.panel, cardStyles.compact, styles.record].join(" ")} component="article">
    <div className={styles.recordHeading}>
      <Typography component="h5" variant="h5">
        {providerLabel(record.provider)}<UiText text={" original record"} /></Typography>
      <StatusChip label={t("Provider order {value1}", { value1: record.provider_order + 1 })} tone="neutral" />
    </div>
    <dl className={styles.detailList}>
      <div><dt><UiText text={"Native ID"} /></dt><dd>{nativeId}</dd></div>
      <div><dt><UiText text={"Title"} /></dt><dd>{record.display_title}</dd></div>
      <div><dt><UiText text={"Candidate ID"} /></dt><dd><code>{record.source_candidate_id}</code></dd></div>
      <div><dt><UiText text={"Game context"} /></dt><dd><UiText text={readableCode(record.game_likeness)} /></dd></div>
      {record.description ? <div><dt><UiText text={"Description"} /></dt><dd>{record.description}</dd></div> : null}
      {record.first_release_year ? <div><dt><UiText text={"First release year"} /></dt><dd>{record.first_release_year}</dd></div> : null}
      {record.entity_class ? <div><dt><UiText text={"Entity class"} /></dt><dd>{record.entity_class}</dd></div> : null}
      {record.entity_status ? <div><dt><UiText text={"Entity status"} /></dt><dd>{record.entity_status}</dd></div> : null}
      {record.platforms.length ? <div><dt><UiText text={"Platforms"} /></dt><dd>{record.platforms.join(", ")}</dd></div> : null}
      {record.developers.length ? <div><dt><UiText text={"Developers"} /></dt><dd>{record.developers.join(", ")}</dd></div> : null}
      {record.publishers.length ? <div><dt><UiText text={"Publishers"} /></dt><dd>{record.publishers.join(", ")}</dd></div> : null}
      {record.aliases.length ? <div><dt><UiText text={"Aliases"} /></dt><dd>{record.aliases.join(", ")}</dd></div> : null}
      {record.localized_titles.length ? <div><dt><UiText text={"Localized titles"} /></dt><dd>{record.localized_titles.join(", ")}</dd></div> : null}
      <div><dt><UiText text={"Candidate record"} /></dt><dd>{record.entity_url ? <a
        aria-label={t("Open {value1} candidate record for {value2}", { value1: providerLabel(record.provider), value2: record.display_title })}
        href={record.entity_url}
        rel="noreferrer"
        target="_blank"
      >{record.entity_url}</a> : <UiText text={"No strict candidate URL supplied"} />}</dd></div>
      <div><dt><UiText text={"Trust boundary"} /></dt><dd><UiText text={"Identity-provider discovery material only; not accepted evidence, source-truth verification, or provider-wide quality validation."} /></dd></div>
    </dl>
    {record.provider === "igdb" && record.release_assessment &&
      <ReleaseEvidence assessment={record.release_assessment} />}
  </Card>;
}

function identitySelectionExplanation(match: GameIdentityMatch): string {
  switch (match.capabilities.identity_selectability_reason_code) {
    case "unresolved_match_not_selectable":
      return "This result has unresolved identity or version conflicts and cannot be selected. Choose another verified game result.";
    case "likely_non_game_not_selectable":
      return "This source record describes a non-game item and cannot be used for research. Choose a game result instead.";
    case "uncertain_identity_not_selectable":
      return "This source record does not establish a game identity. Choose another verified game result.";
    default:
      return match.capabilities.identity_selectability_explanation;
  }
}

function jointRecordSupported(
  record: ProviderIdentityRecord, sources: readonly CanonicalSource[] = ["IGDB"]
): boolean {
  if (record.provider === "wikidata") return sources.includes("Wikidata") &&
    record.game_likeness === "likely_game" && nativeId("Wikidata", String(record.provider_record_id));
  if (record.provider !== "igdb" || !sources.includes("IGDB")) return false;
  const kind = record.entity_class ?? "unknown";
  if (kind === "bundle") {
    const ids = new Set(record.external_identifiers.filter(i => i.source.toLowerCase() === "steam").map(i => i.uid));
    // Selection starts server verification; it does not admit a bundle for research.
    return ids.size <= 1 && [...ids].every(id => /^[1-9][0-9]{0,9}$/.test(id) && Number(id) <= 4294967295);
  }
  if (!["main/base game", "unknown", "remake", "remaster", "port", "expanded game",
    "standalone expansion", "DLC", "expansion", "episode", "version/edition"].includes(kind)) return false;
  const context = record.provider_relation_context;
  return !["main/base game", "unknown"].includes(kind) || context.parent_game === null ||
    context.version_parent !== null || context.version_title !== null;
}

export function CapabilityRows({ match, joint = false, records, canonicalSources = ["IGDB"] }: {
  match: GameIdentityMatch; joint?: boolean; records?: ProviderIdentityRecord[]; canonicalSources?: readonly CanonicalSource[]
}) {
  const capability = match.capabilities;
  const eligible = records?.some(record => jointRecordSupported(record, canonicalSources));
  const unsupportedType = joint && !eligible && records?.some(record => record.provider === "igdb" && !jointRecordSupported(record, canonicalSources));
  const supported = joint ? capability.identity_selectable && !!eligible : capability.runtime_report_supported;
  const explanation = unsupportedType
    ? "This game type or edition is not supported by the current research scope. You can inspect the search result, but cannot generate a report for it."
    : joint ? supported
    ? records?.some(record => record.provider === "igdb" && record.entity_class === "bundle")
      ? "Select to verify that this product contains one game and its own add-ons. Multi-game collections cannot generate reports."
      : "Select to verify this game's source identity. A report requires at least one substantive evidence stream."
    : "This result does not yet have a supported, verifiable game identity. A similar title alone is not enough."
    : capability.runtime_report_explanation;
  return <dl className={styles.capabilities}>
    <div><dt><UiText text={joint ? "Identity match resolved" : "Identity selectable"} /></dt><dd>
      <strong><UiText text={capabilityLabel(capability.identity_selectable)} /></strong>
      <span><UiText text={joint ? "An identified search result still needs to meet the research requirements below." : identitySelectionExplanation(match)} /></span>
    </dd></div>
    <div><dt><UiText text={"Current runtime report supported"} /></dt><dd>
      <strong><UiText text={joint && supported ? "Pending verification" : capabilityLabel(supported)} /></strong>
      <span><UiText text={explanation} /></span>
    </dd></div>
    <div><dt><UiText text={"Source coverage available"} /></dt><dd>
      {capability.source_coverage_available.map(providerLabel).join(" + ")}
      <span><UiText text={"Identity membership only; not report evidence."} /></span>
    </dd></div>
    <div><dt><UiText text={"Report generation ready"} /></dt><dd>
      <strong><UiText text={"No"} /></strong><span><UiText text={capability.report_generation_explanation} /></span>
    </dd></div>
  </dl>;
}

function independentRecord(match: GameIdentityMatch, records: ProviderIdentityRecord[], sources: readonly CanonicalSource[]) {
  const [record] = records;
  const reasons = match.ambiguity_reason_codes;
  if (records.length !== 1 || !record || match.match_classification !== "unresolved" ||
      match.hard_conflict_reason_codes.length || match.game_likeness !== "likely_game" ||
      !reasons.includes("multiple_igdb_identifiers_on_wikidata") ||
      !reasons.every(code => code === "multiple_igdb_identifiers_on_wikidata" || code === "one_to_many_identifier_ambiguity") ||
      !jointRecordSupported(record, sources)) return null;
  return record;
}

function MatchCard({
  data,
  match,
  disabled,
  joint,
  canonicalSources,
  onVerify,
  onSelect
}: {
  data: GameIdentityMatchResolveData;
  match: GameIdentityMatch;
  disabled: boolean;
  joint: boolean;
  canonicalSources: readonly CanonicalSource[];
  onVerify?: (match: GameIdentityMatch, trigger: HTMLButtonElement) => void;
  onSelect: (match: GameIdentityMatch, trigger: HTMLButtonElement) => void;
}) {
  const t = useUiCopy();
  const reasonId = useId();
  const records = match.member_record_ids.map((recordId) =>
    data.provider_records.find((record) => record.record_id === recordId)!);
  const independent = joint && onVerify && independentRecord(match, records, canonicalSources);
  const eligible = records.some(record => jointRecordSupported(record, canonicalSources));
  const unsupported = joint && !eligible && records.find(record => record.provider === "igdb" && !jointRecordSupported(record, canonicalSources));
  const selectionReason = !match.capabilities.identity_selectable
    ? identitySelectionExplanation(match)
    : joint && !eligible && !unsupported
      ? canonicalSources.includes("Wikidata")
        ? "This result does not yet have a supported, verifiable game identity. A similar title alone is not enough."
        : "No IGDB identity is available for this result. Choose a result with IGDB to prepare a report."
      : unsupported
        ? unsupported.entity_class === "bundle"
          ? "This bundle has no single valid Steam app identity in the search result. Choose the base game or another edition with a verified identity."
          : "This result's type or parent relationship is outside the supported research scope. Choose the base game or another supported edition."
        : null;
  return <Card className={[cardStyles.panel, styles.matchCard].join(" ")} component="article">
    <div className={styles.matchHeading}>
      <div>
        <Typography component="h4" variant="h4">{match.display_title}</Typography>
        <div className={styles.badges}>
          <StatusChip label={readableCode(match.match_classification)} tone={match.presentation_group === "primary" ? "success" : "neutral"} />
          <StatusChip label={readableCode(match.game_likeness)} tone={match.game_likeness === "likely_non_game" ? "error" : "neutral"} />
          {records.map((record) => <StatusChip key={record.record_id} label={providerLabel(record.provider)} tone="neutral" />)}
          <StatusChip label={t("{value1} source{value2}", { value1: records.length, value2: records.length === 1 ? "" : "s" })} tone="neutral" />
        </div>
      </div>
      <div className={styles.selectionAction}>
        {match.capabilities.identity_selectable && <Button
          id={`game-match-select-${match.match_id}`}
          className={[buttonStyles.button, buttonStyles.primary].join(" ")}
          onClick={(event) => onSelect(match, event.currentTarget)}
          disabled={disabled || selectionReason !== null}
          aria-describedby={selectionReason ? reasonId : undefined}
          type="button"
          variant="contained"
        ><UiText text={"Select "} />{match.display_title}</Button>}
        {independent && onVerify ? <>
          <Button disabled={disabled} aria-describedby={reasonId} type="button" variant="outlined"
            onClick={event => onVerify(match, event.currentTarget)}>
            <UiText text={"Verify {provider} record {id}"} values={{ provider: providerLabel(independent.provider), id: independent.provider_record_id }} />
          </Button>
          <p id={reasonId} className={styles.disabledReason}>
            <UiText text={"The link between sources is unclear. Verify this record separately before research."} />
          </p>
        </> : selectionReason && <p id={reasonId} className={styles.disabledReason}>
          <strong><UiText text={"Not available for research. "} /></strong><UiText text={selectionReason} />
        </p>}
      </div>
    </div>
    <ul className={styles.reasonList}>
      {match.match_explanations.map((explanation) => <li key={explanation}><UiText text={explanation} /></li>)}
      {match.ambiguity_notes.map((note) => <li key={note}><UiText text={note} /></li>)}
      {match.relation_notes.map((note) => <li key={note}><UiText text={note} /></li>)}
    </ul>
    <CapabilityRows match={match} joint={joint} records={records} canonicalSources={canonicalSources} />
    <details className={styles.originalRecords}>
      <summary><UiText text={"Original provider records retained ("} />{records.length})</summary>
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
    <Typography component="h3" id="selected-game-identity-heading" ref={headingRef} tabIndex={-1} variant="h3"><UiText text={"Selected game identity"} /></Typography>
    <Typography component="p"><strong>{selected.displayTitle}</strong></Typography>
    <dl className={styles.detailList}>
      <div><dt><UiText text={"Source coverage available"} /></dt><dd>{selected.capabilities.source_coverage_available.map(providerLabel).join(" + ")}</dd></div>
      <div><dt><UiText text={"Match classification"} /></dt><dd><UiText text={readableCode(selected.matchClassification)} /></dd></div>
      <div><dt><UiText text={"Profile report"} /></dt><dd>{profileDispatchFamily ? readableCode(profileDispatchFamily) : <UiText text={"Unavailable"} />}</dd></div>
      <div><dt><UiText text={"Steam-backed report"} /></dt><dd>{steamEligible ? <UiText text={"Eligible after explicit binding"} /> : <UiText text={"Unavailable for this selection"} />}</dd></div>
    </dl>
    <details className={styles.originalRecords}>
      <summary><UiText text={"Technical identity details"} /></summary>
      <dl className={styles.detailList}>
        <div><dt><UiText text={"Match ID"} /></dt><dd><code>{selected.selectedMatchId}</code></dd></div>
        <div><dt><UiText text={"Aggregation revision"} /></dt><dd><code>{selected.aggregationRevision}</code></dd></div>
        <div><dt><UiText text={"Selection revision"} /></dt><dd>{selected.selectionRevision}</dd></div>
        <div><dt><UiText text={"Source references"} /></dt><dd>{selected.sourceReferences.map((reference) =>
          `${providerLabel(reference.provider)} ${String(reference.providerRecordId)}`).join(" · ")}</dd></div>
      </dl>
    </details>
    <Typography component="p"><UiText text={"This volatile identity scope is not report evidence."} /></Typography>
    <div className={styles.actions}>
      <Button className={[buttonStyles.button, buttonStyles.secondary].join(" ")} onClick={onChange} type="button"><UiText text={"Change game"} /></Button>
      <Button className={[buttonStyles.button, buttonStyles.secondary].join(" ")} onClick={onClear} type="button"><UiText text={"Clear game research"} /></Button>
      {onUseManualResearch ? <Button className={[buttonStyles.button, buttonStyles.secondary].join(" ")} onClick={onUseManualResearch} type="button"><UiText text={"Use selected game for Manual research"} /></Button> : null}
    </div>
  </Card>;
}

export function GameResearchWorkspace({
  active,
  onDiagnosticsChange = () => undefined,
  onUseManualResearch
}: GameResearchWorkspaceProps) {
  const { language: interfaceLanguage } = useInterfaceLanguage();
  const t = useUiCopy();
  const { kind: workflowKind, current: workflowCurrent, canGenerate, onInvalidation, resolveGameIdentityMatches, runIgdbGameProfileResearchReport,
    runItadPriceSnapshot, runAvailableReport, runWikidataGameProfileResearchReport, runIgdbWikidataGameProfileResearchReport, prepareTrial } = useReportWorkflow();
  const [values, setValues] = useState<GameIdentityMatchInputValues>(INITIAL_VALUES);
  const [inputErrors, setInputErrors] = useState<GameIdentityMatchInputErrors>({});
  const [state, setState] = useState<SearchState>("idle");
  const identityPending = state === "pending" || state === "verifying";
  const [jointIdentity, setJointIdentity] = useState<JointIdentity | null>(null);
  const [jointReportLanguage, setJointReportLanguage] = useState<ReportLanguage>();
  const [dynamicSelection, setDynamicSelection] = useState(false);
  const [privateSearch, setPrivateSearch] = useState(false);
  const [canonicalSources, setCanonicalSources] = useState<CanonicalSource[]>(["IGDB"]);
  const [jointReportAvailable, setJointReportAvailable] = useState(false);
  const [result, setResult] = useState<GameIdentityMatchResolveData | null>(null);
  const account = useAccountSession();
  const held = useSyncExternalStore(subscribeProfile, () => profilePending(account));
  const identityBusy = identityPending || held;
  const showHint = active && !held && interfaceLanguage === "en" && (state === "idle" || state === "pending");
  const standing = useStandingSearch(showHint ? account : null, values, state === "pending");
  const waiting = standing === "waiting";
  const ordered = account && privateSearch && result ? orderedProfileFor(account, result) : undefined;
  useLayoutEffect(() => () => ordered?.discard(), [ordered]);
  const [envelope, setEnvelope] = useState<WorkflowReply<GameIdentityMatchResolveData> | null>(null);
  const [selected, setSelected] = useState<SelectedGameIdentity | null>(null);
  const [chosenMatchId, setChosenMatchId] = useState<string | null>(null);
  const [announcement, setAnnouncement] = useState<string | UiMessage>("");
  const [reportState, setReportState] = useState<ReportState>("idle");
  const [reportResult, setReportResult] = useState<ProfileReport | null>(null);
  const [reportCapture, setReportCapture] = useState<ReportCapture | undefined>(undefined);
  const [reportEnvelope, setReportEnvelope] = useState<WorkflowReply<ProfileReport> | null>(null);
  const [reportTargetKey, setReportTargetKey] = useState<string | null>(null);
  const [steamBinding, setSteamBinding] = useState<ProviderNeutralSteamBinding | null>(null);
  const [steamResult, setSteamResult] = useState<SteamReport | null>(null);
  const [steamCapture, setSteamCapture] = useState<ReportCapture | undefined>(undefined);
  const [steamRunStatus, setSteamRunStatus] = useState<RunStatus>("idle");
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
  function queueFocus(target: () => HTMLElement | null): () => void {
    const revisions = [requestRevision.current, reportRequestRevision.current, selectionRevision.current, bindingRevision.current];
    const timer = globalThis.setTimeout(() => {
      if (!alive.current || !activeWorkspace.current || !workflowCurrent() ||
          revisions.some((value, index) => value !== [requestRevision.current, reportRequestRevision.current, selectionRevision.current, bindingRevision.current][index])) return;
      const element = target();
      if (element?.isConnected && !element.closest("[hidden]")) element.focus();
    }, 0);
    return () => globalThis.clearTimeout(timer);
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
    // A new preparation must cancel search focus that has not run yet.
    if (active && workflowCurrent() && result && !jointIdentity &&
        (state === "completed" || state === "failed" && chosenMatchId !== null)) return queueFocus(() => resultsHeading.current);
  }, [active, result, state, jointIdentity]);
  useEffect(() => {
    if (active && workflowCurrent() && selected) return queueFocus(() => selectedHeading.current);
  }, [active, selected]);
  useLayoutEffect(() => {
    if (!jointIdentity || !activeWorkspace.current || !workflowCurrent()) return;
    const heading = document.getElementById("trial-preparation-heading");
    if (!heading?.isConnected || heading.closest("[hidden]")) return;
    heading.focus({ preventScroll: true });
    heading.closest(".gml-preparation")?.scrollIntoView({ block: "start", behavior: "instant" });
  }, [jointIdentity]);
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
      setChosenMatchId(null);
      setJointIdentity(null);
      setJointReportLanguage(undefined);
      setJointReportAvailable(false);
      setReportResult(null);
      setReportCapture(undefined);
      setReportTargetKey(null);
      setActiveReportTab("report");
    }
  }

  function updateValue(field: keyof GameIdentityMatchInputValues) {
    return (event: ChangeEvent<HTMLInputElement>) => {
      if (profilePending(account)) return;
      invalidateForInputEdit();
      setValues((current) => ({ ...current, [field]: event.target.value }));
    };
  }

  async function submit(event: FormEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault();
    if (identityBusy || profilePending(account)) return;
    const requestValues = { ...values, language: interfaceLanguage === "zh-CN"
      ? "zh-Hans" : interfaceLanguage === "zh-TW" ? "zh-Hant" : "en" };
    // Keep the exact visible intent during the transition to its single readiness wait.
    if (values.language !== requestValues.language) setValues(requestValues);
    const validation = validateGameIdentityMatchInput(requestValues);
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
      const trial = isTrialSearch(nextEnvelope.data, validation.request) ? nextEnvelope.data : null;
      setDynamicSelection(trial !== null);
      setPrivateSearch(trial?.ends_at === null && trial.canonical_sources !== undefined);
      setCanonicalSources(trial?.canonical_sources ?? ["IGDB"]);
      const legacyData = trial ? trial.matches : nextEnvelope.data as GameIdentityMatchResolveData | null;
      setEnvelope({ ...nextEnvelope, data: legacyData });
      if (legacyData) {
        setResult(legacyData);
        setState("completed");
        setAnnouncement(
          { text: "{count} provider-neutral match results ready.", values: { count: legacyData.matches.length } }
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
      // The transport can abort while a foreground login check is still in progress.
      // Only a local cancellation or a newer request already owns its next state.
      if (!controller.signal.aborted && revision === requestRevision.current) {
        setState("failed");
        setAnnouncement(isAbortError(error)
          ? "The previous action is unconfirmed. Do not repeat it. Check the existing task status only."
          : "The match search failed safely. A prior result remains reviewable.");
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
    setAnnouncement(state === "verifying" ? "Game verification canceled. Search results remain available." :
      "Game search canceled. The prior result remains reviewable.");
    queueFocus(() => resolveButton.current);
  }

  function clearPreview(): void {
    if (profilePending(account)) return;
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
    if (!result || ordered || identityBusy || !workflowCurrent() || !activeWorkspace.current) return;
    lastSelectButton.current = trigger;
    selectionRevision.current += 1;
    const next = buildSelectedGameIdentity(result, match, selectionRevision.current);
    clearReport(true);
    clearSteamState();
    setChosenMatchId(match.match_id);
    setSelected(next);
    if (dynamicSelection) {
      const records = match.member_record_ids.map(id => result.provider_records.find(record => record.record_id === id)!);
      const member = records.find(record => record.provider === "igdb" && jointRecordSupported(record, canonicalSources)) ??
        records.find(record => jointRecordSupported(record, canonicalSources));
      if (!member || !match.capabilities.identity_selectable) return;
      const language = result.requested_language === "zh-Hans" ? "zh-CN" : result.requested_language === "zh-Hant" ? "zh-TW" : "en";
      void prepareTrialSelection(member.provider === "igdb" ?
        { igdb_id: Number(member.provider_record_id), selected_title: member.display_title, language,
          ...(next.wikidataQid ? { wikidata_qid: next.wikidataQid } : {}) } :
        { canonical_source: "Wikidata", canonical_source_id: String(member.provider_record_id), selected_title: member.display_title, language });
      return;
    }
    setAnnouncement({ text: "{title} selected as volatile game identity scope.", values: { title: next.displayTitle } });
  }

  function verifyRecord(match: GameIdentityMatch, trigger: HTMLButtonElement): void {
    if (!result || ordered || !privateSearch || !dynamicSelection || identityBusy || !workflowCurrent() ||
        !activeWorkspace.current || !result.matches.includes(match)) return;
    const records = result.provider_records.filter(record => match.member_record_ids.includes(record.record_id));
    const record = independentRecord(match, records, canonicalSources);
    if (!record) return;
    lastSelectButton.current = trigger;
    selectionRevision.current += 1;
    clearReport(true);
    clearSteamState();
    setChosenMatchId(match.match_id);
    const language = result.requested_language === "zh-Hans" ? "zh-CN" : result.requested_language === "zh-Hant" ? "zh-TW" : "en";
    void prepareTrialSelection(record.provider === "igdb" ?
      { igdb_id: record.provider_record_id, selected_title: record.display_title, language, exclude_ambiguous_wikidata: true } :
      { canonical_source: "Wikidata", canonical_source_id: record.provider_record_id, selected_title: record.display_title, language, exclude_ambiguous_igdb: true });
  }

  async function prepareTrialSelection(input: TrialSelection): Promise<void> {
    controllerRef.current?.abort();
    const controller = new AbortController();
    controllerRef.current = controller;
    const revision = ++requestRevision.current;
    setSelected(null);
    setState("verifying");
    setAnnouncement("Verifying the selected game and its source bindings.");
    try {
      const reply = await prepareTrial(input, controller.signal);
      if (controller.signal.aborted || revision !== requestRevision.current || !workflowCurrent()) return;
      setEnvelope({ ...reply, data: null });
      if (reply.data) {
        setJointIdentity(reply.data);
        setState("completed");
        // The preparation region owns the verified state and subsequent execution feedback.
        setAnnouncement("");
      } else {
        setState("failed");
        setAnnouncement("Game preparation failed. No report was generated.");
      }
    } catch (error) {
      if (!isAbortError(error) && revision === requestRevision.current) {
        setState("failed");
        setAnnouncement("Game preparation failed. No report was generated.");
      }
    } finally {
      if (revision === requestRevision.current) controllerRef.current = null;
    }
  }

  function changeGame(): void {
    clearReport(true);
    clearSteamState();
    setSelected(null);
    setAnnouncement("Selected game cleared. Search results were preserved.");
    queueFocus(() => lastSelectButton.current?.isConnected ? lastSelectButton.current
      : document.getElementById(`game-match-select-${chosenMatchId}`) ?? resultsHeading.current);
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
      { text: "Fresh source identity no longer matches {field}. Search and select again.", values: { field: field ?? "the selected game" } }
    );
    queueMicrotask(() => resolveButton.current?.focus());
  }

  function invalidateSteamBinding(field: string | null): void {
    clearSteamState();
    setAnnouncement(
      { text: "The Steam binding no longer matches {field}. Review the binding again.", values: { field: field ?? "the selected product" } }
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
    setAnnouncement({ text: "Generating an {label} for {title}.", values: { label, title: reportSelection.title } });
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
    setAnnouncement({ text: "Generating a Wikidata-only report for {title}.", values: { title: reportSelection.selectedTitle } });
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
    setAnnouncement({ text: "Generating the combined report for {title}.", values: { title: reportSelection.selectedTitle } });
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
      } else if (needsReportStatus(reply.errors)) {
        setReportState("tracked");
        setAnnouncement("");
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
  const chosenMatch = selected || jointIdentity
    ? result?.matches.find(match => match.match_id === chosenMatchId) : undefined;
  const primaryMatches = result?.matches.filter(match => match.presentation_group === "primary" && match !== chosenMatch) ?? [];
  const secondaryMatches = result?.matches.filter(match => match.presentation_group === "secondary" && match !== chosenMatch) ?? [];
  const igdbSelection = igdbReportSelection();
  const igdbOnlySelection = selectedHadesIgdbMember(selected, result);
  const wikidataSelection = wikidataReportSelection();
  const combinedSelection = combinedReportSelection();
  const profileDispatchFamily = dynamicSelection ? null : igdbSelection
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

  const visibleStatus = visibleResultFamily === "steam" ? steamRunStatus : reportState;
  const previousLabel = visibleStatus === "tracked" ? t("Previous successful result") :
    visibleStatus === "failed" ? t("Previous successful report — latest attempt did not complete") : undefined;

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
      <h2 id="game-research-workspace-heading" tabIndex={-1} className="gml-sr-only"><UiText text={"Find and select one game"} /></h2>
      <UiElement as={"ol"} textProps={["aria-label"]} aria-label="Research steps">
        <li aria-current={!selected && !jointIdentity ? "step" : undefined}><span>01</span><UiText text={" Find the game"} /></li>
        <li aria-current={(selected || jointIdentity) && !visibleReport && !jointReportAvailable ? "step" : undefined}><span>02</span><UiText text={" Review the scope"} /></li>
        <li aria-current={visibleReport || jointReportAvailable ? "step" : undefined}><span>03</span><UiText text={" Read the evidence"} /></li>
      </UiElement>
      <p><UiText text={"Search and selection do not generate a report or call the model. Your selection stays in this tab until you explicitly generate."} /></p>
    </header>

    <Card className={[cardStyles.panel, styles.formCard].join(" ")} component="section">
      <Typography component="h3" variant="h3"><UiText text={"Search games"} /></Typography>
      <UiElement as={"form"} textProps={["aria-label"]} aria-label="Search provider-neutral game matches" className={styles.form}
        onKeyDown={event => {
          if (event.key === "Enter" && (event.nativeEvent.isComposing || event.keyCode === 229)) event.preventDefault();
        }}
        onSubmit={event => void submit(event)}>
        <div className={styles.primarySearchFields}>
          <div className={styles.searchField}>
            <label htmlFor="game-match-name"><UiText text={"Game name"} /></label>
            <input
              aria-describedby={["game-match-name-helper", inputErrors.gameName ? "game-match-name-error" : null].filter(Boolean).join(" ")}
              aria-invalid={Boolean(inputErrors.gameName)}
              id="game-match-name"
              disabled={held}
              onChange={updateValue("gameName")}
              value={values.gameName}
            />
            <p className={styles.fieldHelper} id="game-match-name-helper"><UiText text={"Search with an English, Simplified Chinese or Traditional Chinese game name. The interface language does not restrict your search. Results depend on the names and aliases available from each source."} /></p>
            {inputErrors.gameName ? <p className={styles.fieldError} id="game-match-name-error"><UiText text={inputErrors.gameName} /></p> : null}
            {standing && <p className={styles.fieldHelper} role="status">{
              standing === "readback" ? <UiText text="This search supports a separate result check." />
                : standing === "bind" ? "Search once to wait for the service. The search will start automatically when it is ready."
                : waiting ? "Waiting for the service. No search sent yet."
                : "Service ready. Submitting your search."
            }</p>}
          </div>
        </div>

        <div className={styles.actions}>
          <Button className={[buttonStyles.button, buttonStyles.primary].join(" ")} disabled={identityBusy} ref={resolveButton} type="submit" variant="contained"><UiText text={"Search games"} /></Button>
          {identityPending && !held ? <Button className={[buttonStyles.button, buttonStyles.secondary].join(" ")} onClick={cancel} type="button"><UiText text={state === "verifying" ? "Cancel game verification" : "Cancel game search"} /></Button> : null}
          <Button className={[buttonStyles.button, buttonStyles.secondary].join(" ")} disabled={identityBusy} hidden={Boolean(selected)} onClick={clearPreview} type="button"><UiText text={"Clear game research"} /></Button>
        </div>
        <details className={styles.hints}>
          <summary><UiText text={"Can't find the right game?"} /></summary>
          {onUseManualResearch ? <>
            <Typography component="p"><UiText text={"Use only the entered title as analyst-supplied Manual research scope. This sends no request and does not create an automatic-report selection."} /></Typography>
            <Button disabled={held || !values.gameName.trim()} onClick={useEnteredTitleForManualResearch} type="button"><UiText text={"Use entered title for Manual research"} /></Button>
          </> : <Typography component="p"><UiText text={"Try the game's full name or a known alias. A report requires a supported match and your explicit selection."} /></Typography>}
        </details>
      </UiElement>
      {dynamicSelection && !ordered && <NativeGameEntry sources={canonicalSources} title={values.gameName} language={interfaceLanguage}
        disabled={identityBusy || !active || !workflowCurrent()} onPrepare={input => {
          clearReport(true); clearSteamState(); setChosenMatchId(null);
          void prepareTrialSelection(input);
        }} />}
    </Card>

    {state === "pending" && !waiting ? <ProviderStatusRows heading="Current provider status" searching statuses={pendingStatuses} /> : null}
    {result ? <>
      {state === "pending" ? <Typography component="p"><UiText text={"Previous completed result remains reviewable while this new request is pending."} /></Typography> : null}
      <ProviderStatusRows
        heading={state === "pending" ? "Previous result provider status" : "Provider status"}
        statuses={result.provider_statuses}
      />
    </> : null}
    <UiElement as={EnvelopeMessages} textProps={["label"]} errors={envelope?.errors ?? []} label="Game search messages" warnings={envelope?.warnings ?? []} />

    {result ? <section aria-labelledby="game-match-results-heading" className={styles.results}>
      <div className={styles.resultHeading}>
        <Typography component="h3" id="game-match-results-heading" ref={resultsHeading} tabIndex={-1} variant="h3"><UiText text={"Unified game identity matches"} /></Typography>
        <StatusChip label={t("{value1} original records retained", { value1: result.provider_records.length })} tone="neutral" />
      </div>
      {account && ordered && <ProfileReview account={account} ordered={ordered} />}
      {chosenMatch && <MatchCard data={result} key={chosenMatch.match_id} match={chosenMatch}
        disabled={identityBusy || !!ordered} joint={dynamicSelection} canonicalSources={canonicalSources}
        onVerify={privateSearch ? verifyRecord : undefined} onSelect={selectMatch} />}
      <details key={chosenMatch ? `alternatives-${chosenMatch.match_id}` : "all-results"} open={chosenMatch ? undefined : true}
        hidden={!!chosenMatch && primaryMatches.length + secondaryMatches.length === 0}>
        <summary hidden={!chosenMatch}><UiText text={"Other search results ({count})"} values={{ count: primaryMatches.length + secondaryMatches.length }} /></summary>
      {primaryMatches.length ? <div className={styles.matchList}>
        {primaryMatches.map((match) => <MatchCard data={result} key={match.match_id} match={match} disabled={identityBusy || !!ordered} joint={dynamicSelection} canonicalSources={canonicalSources} onSelect={selectMatch} />)}
      </div> : <Typography component="p"><UiText text={"No identity-selectable matches are available."} /></Typography>}
      <section aria-labelledby="game-match-secondary-heading" className={styles.secondary}>
        <div className={styles.resultHeading}>
          <Typography component="h3" id="game-match-secondary-heading" variant="h3"><UiText text={"Ambiguous and other results"} /></Typography>
          <StatusChip label={String(secondaryMatches.length)} tone="neutral" />
        </div>
        {secondaryMatches.length ? <div className={styles.matchList}>
          {secondaryMatches.map((match) => <MatchCard data={result} key={match.match_id} match={match} disabled={identityBusy || !!ordered}
            joint={dynamicSelection} canonicalSources={canonicalSources} onVerify={privateSearch ? verifyRecord : undefined} onSelect={selectMatch} />)}
        </div> : <Typography component="p"><UiText text={"No secondary results."} /></Typography>}
      </section>
      </details>
    </section> : null}

    {jointIdentity && <JointReportWorkspace key={jointIdentity.verified_at}
      identity={jointIdentity} active={active} onReportAvailableChange={setJointReportAvailable} onIdentityChange={setJointIdentity}
      languageChoice={{ value: jointReportLanguage, onChange: setJointReportLanguage }} />}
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
      <Typography component="h3" variant="h3"><UiText text={"Report"} /></Typography>
      <Typography component="p"><UiText text={"Uses the sources available for this game in the current session. If an optional source is unavailable, the report includes the remaining evidence and explains what is missing."} /></Typography>
      <Button className={[buttonStyles.button, buttonStyles.primary].join(" ")}
        disabled={reportState === "pending" || steamRunStatus === "running" || !canGenerate()}
        onClick={() => void generateProfileReport()} type="button" variant="contained">
        {reportState === "pending" ? <UiText text={"Generating report…"} /> : workflowKind === "protected" ? <UiText text={"Generate report"} /> : <UiText text={"Generate profile report"} />}
      </Button>
      {reportState === "pending" && compatibleReport ? <Typography component="p"><UiText text={"The previous compatible report remains reviewable while this attempt runs."} /></Typography> : null}
      {reportEnvelope && (reportEnvelope.errors.length > 0 || reportEnvelope.warnings.length > 0) ? <UiElement as={EnvelopeMessages} textProps={["label"]} errors={reportEnvelope.errors} label="Report messages" warnings={reportEnvelope.warnings} /> : null}
    </Card> : null}
    {selected && dynamicSelection && <p role="status"><UiText text={"This result does not yet have a supported, verifiable game identity. A similar title alone is not enough."} /></p>}
    {selected && !dynamicSelection && !steamEligible ? <Card className={[cardStyles.panel, styles.selected].join(" ")} component="section">
      <Typography component="h3" variant="h3"><UiText text={"Steam-backed report unavailable"} /></Typography>
      <Typography component="p"><UiText text={"Steam-backed reporting currently requires an exact IGDB member because the shipped report reacquires IGDB before collecting Steam Store and bounded player-feedback sources. Wikidata-only Steam attachment remains separately gated."} /></Typography>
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
    {compatibleReport && steamResult ? <UiElement as={"nav"} textProps={["aria-label"]} aria-label="Current report family" className={styles.actions}>
      <Button disabled={visibleResultFamily === "profile"} onClick={() => changeVisibleResultFamily("profile")} type="button"><UiText text={"Review profile report"} /></Button>
      <Button disabled={visibleResultFamily === "steam"} onClick={() => changeVisibleResultFamily("steam")} type="button"><UiText text={"Review Steam-backed report"} /></Button>
    </UiElement> : null}
    {visibleReport ? <AutomaticResearchReportResult
        activeTab={activeReportTab}
        data={visibleReport}
        capture={visibleCapture}
        downloadsEnabled={active && reportState !== "pending" && steamRunStatus !== "running"}
        label={visibleCapture?.kind === "protected" ? previousLabel : undefined}
        idPrefix="primary-game-research-report"
        inspectedClaimId={inspectedClaimId}
        onCloseInspector={closeReportInspector}
        onInspect={inspectReportEvidence}
        onTabChange={changeReportTab}
      /> : null}
    <div className={styles.announcement} data-state={announcement && !waiting ? "populated" : "empty"}>
      {announcement && !waiting && <ActivityStatus compact busy={identityBusy || reportState === "pending" || steamRunStatus === "running"}>
        <UiText text={announcement} />
      </ActivityStatus>}
    </div>
  </section>;
}

/** @deprecated G11D mounts GameResearchWorkspace on the primary route. */
export function GameMatchTechnicalPreviewWorkspace({ active }: { active: boolean }) {
  return <GameResearchWorkspace active={active} onUseManualResearch={() => undefined} />;
}
