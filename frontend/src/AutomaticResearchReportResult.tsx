import {
  useEffect,
  useMemo,
  useRef,
  useState,
  type KeyboardEvent,
  type ReactNode,
  type RefObject
} from "react";

import Button from "./components/ui/button";
import { ActivityStatus } from "./components/ActivityStatus";
import { ReportTime } from "./presentation/ReportTime";
import { Card, Typography } from "./components/ui/surface";
import { Dialog, DialogContent, DialogTitle } from "./components/ui/dialog";
import { SessionConfirmation } from "./SessionConfirmation";
import { ProfileReportHeader } from "./components/ProfileReportHeader";
import { ProfileEvidenceExplorer } from "./components/ProfileEvidenceExplorer";
import "./styles/profile-reader.css";

import {
  resolveAutomaticReportEvidence,
  automaticResearchReportExport,
  type AutomaticReportClaim,
  type AutomaticResearchReportExport,
  type AutomaticReportSectionStatus,
  type AutomaticReportPresentationData as AutomaticReportResultData,
  type SelectedIgdbWikidataResearchReportJsonExport,
  type SelectedIgdbWikidataAutomaticResearchReportRunData as CombinedWireData,
  type SelectedIgdbSteamPlayerFeedbackBrowserResearchReportRunData as FeedbackBrowserWireData,
  type SelectedIgdbSteamPlayerFeedbackResearchReportRunData as FeedbackWireData
} from "./automaticResearchReport";
import { useReportDownload, type ReportCapture } from "./reportWorkflow";
import { RequestReference } from "./components/RequestReference";
import { ItadPriceEvidence } from "./ItadPriceEvidence";
import type { ItadPriceSnapshotExport } from "./itadPriceSnapshot";
import { OpenCriticEvidence } from "./ProfessionalCriticEvidence";
import type { OpenCriticExport } from "./opencriticEvidence";
type SelectedIgdbWikidataAutomaticResearchReportRunData = Omit<CombinedWireData, "history_capture">;
type SelectedIgdbSteamPlayerFeedbackBrowserResearchReportRunData = Omit<FeedbackBrowserWireData, "history_capture">;
type SelectedIgdbSteamPlayerFeedbackResearchReportRunData = Omit<FeedbackWireData, "history_capture">;
import { StatusChip } from "./components/StatusChip";
import type { BffReportDetail } from "./bffWire";
import styles from "./AutomaticResearchReportWorkspace.module.css";
import buttonStyles from "./styles/shared/button.module.css";
import cardStyles from "./styles/shared/card.module.css";
import { useUiCopy, UiElement, UiText } from "./i18n/InterfaceLanguage";

export type AutomaticReportResultTab = "report" | "evidence" | "markdown" | "json";
const RESULT_TABS: Array<{ id: AutomaticReportResultTab; label: string }> = [
  { id: "report", label: "Report" },
  { id: "evidence", label: "Evidence" },
  { id: "markdown", label: "Markdown" },
  { id: "json", label: "JSON" }
];

function resultLabel(data: AutomaticReportResultData): string {
  if (data.operation === "research_report_example_run") return data.example.label;
  if (data.operation === "research_report_igdb_steam_store_player_feedback_run" ||
      data.operation === "research_report_igdb_steam_store_player_feedback_browser_page_run") {
    return `${data.research_sources.igdb_game_profile.title} — Limited bilingual player-feedback research report`;
  }
  if (data.operation === "research_report_igdb_steam_store_profile_run" ||
      data.operation === "research_report_igdb_steam_store_browser_page_run") {
    return `${data.research_sources.igdb_game_profile.title} — Limited multi-source research report`;
  }
  if (data.operation === "research_report_wikidata_game_profile_run") {
    return `${data.research_source.title} — Wikidata-only automatic research report`;
  }
  if (data.operation === "research_report_igdb_wikidata_game_profile_run") {
    return `${data.json_export.selection_binding.selected_title} — IGDB + Wikidata conflict-aware report`;
  }
  if (data.operation === "research_report_igdb_itad_price_snapshot_run") {
    return `${data.json_export.report.research_object.title} — IGDB + ITAD price snapshot`;
  }
  if (data.operation === "research_report_igdb_opencritic_critic_evidence_run") {
    return `${data.json_export.report.research_object.title} — IGDB + professional critic evidence`;
  }
  return `${data.research_source.title} automatic research report`; // Selected IGDB profile.
}

function captureStatusLabel(data: AutomaticReportResultData, capture?: ReportCapture): string {
  if (capture?.kind === "protected") {
    const labels: Record<HistoryCaptureStatus, string> = {
      saved: "Report generated and saved to your history",
      save_unavailable: "Report generated; saving was not confirmed",
      commit_uncertain: "Report generated; save commit outcome is uncertain",
      committed_response_unavailable: "Report generated; save committed but clean completion was unavailable",
      conflict: "Report generated; saving encountered a conflict"
    };
    return labels[capture.value.status];
  }
  const status = capture?.kind === "local" ? capture.status :
    "history_capture" in data ? data.history_capture : undefined;
  if (data.operation === "research_report_example_run" || status === undefined ||
      status === "not_configured") return "Current response only";
  return status === "saved" ? "Saved to automatic-report history" :
    "Current response available; history save failed";
}
type HistoryCaptureStatus = Extract<ReportCapture, { kind: "protected" }>["value"]["status"];

export function safeAutomaticReportTitle(value: string): string {
  return value.normalize("NFKD").toLowerCase()
    .replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 80) || "igdb-game";
}

function downloadFileName(
  data: AutomaticReportResultData,
  extension: "json" | "md"
): string {
  if (data.operation === "research_report_example_run") {
    return `${data.example.id}-automatic-report.${extension}`;
  }
  if (data.operation === "research_report_igdb_steam_store_player_feedback_run" ||
      data.operation === "research_report_igdb_steam_store_player_feedback_browser_page_run") {
    const igdb = data.research_sources.igdb_game_profile;
    const steam = data.research_sources.steam_store_product_page;
    return `${safeAutomaticReportTitle(igdb.title)}-igdb-${igdb.source_game_id}-steam-${steam.steam_app_id}-bilingual-player-feedback-report.${extension}`;
  }
  if (data.operation === "research_report_igdb_steam_store_profile_run" ||
      data.operation === "research_report_igdb_steam_store_browser_page_run") {
    const igdb = data.research_sources.igdb_game_profile;
    const steam = data.research_sources.steam_store_product_page;
    return `${safeAutomaticReportTitle(igdb.title)}-igdb-${igdb.source_game_id}-steam-${steam.steam_app_id}-limited-report.${extension}`;
  }
  if (data.operation === "research_report_wikidata_game_profile_run") {
    return `${safeAutomaticReportTitle(data.research_source.title)}-wikidata-${data.research_source.wikidata_qid}-automatic-report.${extension}`;
  }
  if (data.operation === "research_report_igdb_wikidata_game_profile_run") {
    const binding = data.json_export.selection_binding;
    return `${safeAutomaticReportTitle(binding.selected_title)}-${binding.selected_match_id}-igdb-wikidata-report.${extension}`;
  }
  if (data.operation === "research_report_igdb_itad_price_snapshot_run") {
    return `${safeAutomaticReportTitle(data.json_export.report.research_object.title)}-itad-price-snapshot.${extension}`;
  }
  if (data.operation === "research_report_igdb_opencritic_critic_evidence_run") {
    return `${safeAutomaticReportTitle(data.json_export.report.research_object.title)}-opencritic-critic-evidence.${extension}`;
  }
  return `${safeAutomaticReportTitle(data.research_source.title)}-igdb-${data.research_source.source_game_id}-automatic-report.${extension}`; // IGDB profile filename.
}

const classificationLabels = {
  observation: "Observation",
  quotation_summary: "Source summary",
  analysis_inference: "Analysis / inference"
} as const;
const statusLabels: Record<AutomaticReportSectionStatus, string> = {
  available: "Available",
  insufficient_evidence: "Insufficient evidence",
  not_collected: "Not collected",
  source_unavailable: "Source unavailable",
  conflicting_sources: "Conflicting sources"
};
const sectionStatusSummary = [
  { status: "available", label: "Available" },
  { status: "insufficient_evidence", label: "Insufficient evidence" },
  { status: "not_collected", label: "Not collected" },
  { status: "source_unavailable", label: "Source unavailable" },
  { status: "conflicting_sources", label: "Conflicting sources" }
] as const satisfies ReadonlyArray<{ status: AutomaticReportSectionStatus; label: string }>;

function sectionTargetId(idPrefix: string, sectionId: string): string {
  return `${idPrefix}-section-${sectionId}`;
}

function sectionIndexTargetId(idPrefix: string, sectionId: string): string {
  return `${idPrefix}-section-index-${sectionId}`;
}

function sectionClaimTargetId(idPrefix: string, claimId: string): string {
  return `${idPrefix}-section-claim-${claimId}`;
}

function topFindingTargetId(idPrefix: string, claimId: string): string {
  return `${idPrefix}-top-finding-${claimId}`;
}

function focusAndScrollToTarget(target: HTMLElement | null): void {
  if (!target?.isConnected || target.closest("[hidden]")) return;
  target.scrollIntoView({ behavior: "auto", block: "start" });
  target.focus({ preventScroll: true });
}

function OptionalField({ label, value }: { label: string; value: string | null }) {
  return value ? <div><dt><UiText text={label} /></dt><dd>{value}</dd></div> : null;
}

type PlayerFeedbackResult =
  | SelectedIgdbSteamPlayerFeedbackResearchReportRunData
  | SelectedIgdbSteamPlayerFeedbackBrowserResearchReportRunData;

function isPlayerFeedbackResult(
  data: AutomaticReportResultData
): data is PlayerFeedbackResult {
  return data.operation === "research_report_igdb_steam_store_player_feedback_run" ||
    data.operation === "research_report_igdb_steam_store_player_feedback_browser_page_run";
}

function PlayerFeedbackCoverage({ data }: { data: PlayerFeedbackResult }) {
  return <Card className={[cardStyles.panel, styles.disclosure].join(" ")} component="section">
    <Typography component="h3" variant="h2"><UiText text={"Bounded review-pair coverage"} /></Typography>
    <Typography component="p"><UiText text={"These are bounded sample counts, not a sentiment score, prevalence estimate, or representative market measure."} /></Typography>
    <div className={styles.reviewPairGrid}>{data.coverage.player_feedback.language_pairs.map((pair) => {
      const positive = pair.strata.find((stratum) => stratum.polarity === "positive");
      const negative = pair.strata.find((stratum) => stratum.polarity === "negative");
      return <article className={styles.reviewPairCard} key={pair.language_code}>
        <Typography component="h4" variant="h3">{pair.display_language}<UiText text={" pair"} /></Typography>
        <dl className={styles.reviewPairMetrics}>
          <div><dt><UiText text={"Status"} /></dt><dd>{pair.status === "collected" ? <UiText text={"Collected"} /> : <UiText text={"Source unavailable"} />}</dd></div>
          <div><dt><UiText text={"Positive projected"} /></dt><dd>{positive?.projected_count ?? 0}</dd></div>
          <div><dt><UiText text={"Negative projected"} /></dt><dd>{negative?.projected_count ?? 0}</dd></div>
        </dl>
      </article>;
    })}</div>
    <Typography component="p"><UiText text={"Language is not nationality, residence, region, or market. Findings are aggregate paraphrases; no raw review or reviewer identity is retained."} /></Typography>
  </Card>;
}

type ClaimPresentation = "top_finding" | "section";

function ClaimCard({
  claim,
  idPrefix,
  presentation,
  isTopFinding,
  onInspect,
  onReviewInSection,
  onBackToTopFinding
}: {
  claim: AutomaticReportClaim;
  idPrefix: string;
  presentation: ClaimPresentation;
  isTopFinding: boolean;
  onInspect: (claimId: string, opener: HTMLButtonElement) => void;
  onReviewInSection?: (claim: AutomaticReportClaim) => void;
  onBackToTopFinding?: (claimId: string) => void;
}) {
  const t = useUiCopy();
  const sectionPresentation = presentation === "section";
  return <Card className={[styles.claimCard, "gml-profile-claim"].join(" ")} component="article">
    <div className={styles.claimHeading}>
      <Typography
        className={sectionPresentation ? styles.navigationTarget : undefined}
        component="h4"
        id={sectionPresentation ? sectionClaimTargetId(idPrefix, claim.claim_id) : undefined}
        tabIndex={sectionPresentation ? -1 : undefined}
        variant="h3"
      >{claim.title}</Typography>
      <div className={styles.chipRow}>
        <StatusChip label={classificationLabels[claim.classification]} tone="neutral" />
        <StatusChip label={claim.importance === "primary" ? "Primary" : "Supporting"} tone="neutral" />
      </div>
    </div>
    <Typography className={styles.claimStatement} component="p">{claim.statement}</Typography>
    <div className={styles.claimActions}>
      <Button
        aria-label={t("Inspect evidence for {value1}", { value1: claim.title })}
        className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
        onClick={(event) => onInspect(claim.claim_id, event.currentTarget)}
        type="button"
        variant="outlined"
      ><UiText text={"Inspect evidence"} /></Button>
      {!sectionPresentation && onReviewInSection ? <Button
        className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
        id={topFindingTargetId(idPrefix, claim.claim_id)}
        onClick={() => onReviewInSection(claim)}
        type="button"
        variant="outlined"
      ><UiText text={"Review in report section"} /></Button> : null}
      {sectionPresentation && isTopFinding && onBackToTopFinding ? <Button
        className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
        onClick={() => onBackToTopFinding(claim.claim_id)}
        type="button"
        variant="outlined"
      ><UiText text={"Back to top finding"} /></Button> : null}
    </div>
  </Card>;
}

function EvidenceInspector({
  report,
  claimId,
  idPrefix,
  headingRef,
  onClose
}: {
  report: AutomaticResearchReportExport;
  claimId: string;
  idPrefix: string;
  headingRef: RefObject<HTMLHeadingElement | null>;
  onClose: () => void;
}) {
  const t = useUiCopy();
  const evidence = resolveAutomaticReportEvidence(report, claimId);
  if (!evidence) return null;
  return <SessionConfirmation open onInvalidate={onClose}><Dialog open onClose={onClose} drawer disableRestoreFocus initialFocusId={`${idPrefix}-inspector-heading`} aria-labelledby={`${idPrefix}-inspector-heading`}>
    <DialogTitle className="sr-only"><UiText text={"Claim evidence"} /></DialogTitle>
    <DialogContent><Card aria-label={t("Evidence for {value1}", { value1: evidence.claim.title })} className={styles.inspector} component="section">
    <div className={styles.sectionHeading}>
      <div>
        <Typography className={styles.eyebrow} component="p"><UiText text={"Claim evidence inspector"} /></Typography>
        <Typography
          className={styles.navigationTarget}
          component="h3"
          id={`${idPrefix}-inspector-heading`}
          ref={headingRef}
          tabIndex={-1}
          variant="h2"
        >{evidence.claim.title}</Typography>
      </div>
      <Button className={[buttonStyles.button, buttonStyles.secondary].join(" ")} onClick={onClose} type="button" variant="outlined"><UiText text={"Close evidence"} /></Button>
    </div>
    <p aria-live="polite" className={styles.inspectorAnnouncement} role="status"><UiText text={"Evidence opened for "} />{evidence.claim.title}.
    </p>
    <section aria-labelledby={`${idPrefix}-inspector-claim`}>
      <Typography component="h4" id={`${idPrefix}-inspector-claim`} variant="h3"><UiText text={"Claim"} /></Typography>
      <dl className={styles.detailList}>
        <div><dt><UiText text={"Claim ID"} /></dt><dd>{evidence.claim.claim_id}</dd></div>
        <div><dt><UiText text={"Section"} /></dt><dd>{evidence.claim.section_id}</dd></div>
        <div><dt><UiText text={"Classification"} /></dt><dd><UiText text={classificationLabels[evidence.claim.classification]} /></dd></div>
        <div><dt><UiText text={"Importance"} /></dt><dd><UiText text={evidence.claim.importance} /></dd></div>
        <div><dt><UiText text={"Statement"} /></dt><dd>{evidence.claim.statement}</dd></div>
      </dl>
    </section>
    <section aria-labelledby={`${idPrefix}-inspector-facts`}>
      <Typography component="h4" id={`${idPrefix}-inspector-facts`} variant="h3"><UiText text={"Structured facts"} /></Typography>
      <div className={styles.registerList}>{evidence.facts.map((fact) => <article className={styles.registerItem} key={fact.fact_id}>
        <Typography component="h5" variant="h3">{fact.fact_id}</Typography>
        <dl className={styles.detailList}>
          <div><dt><UiText text={"Fact type"} /></dt><dd><UiText text={fact.fact_type} /></dd></div>
          <div><dt><UiText text={"Subject"} /></dt><dd>{fact.subject}</dd></div>
          <div><dt><UiText text={"Statement"} /></dt><dd>{fact.statement}</dd></div>
          <div><dt><UiText text={"Classification"} /></dt><dd><UiText text={classificationLabels[fact.classification]} /></dd></div>
          <UiElement as={OptionalField} textProps={["label"]} label="Conflict group" value={fact.conflict_group} />
          <UiElement as={OptionalField} textProps={["label"]} label="Limitation" value={fact.limitation} />
        </dl>
        <ul className={styles.referenceList}>{fact.source_references.map((reference) => <li key={`${reference.source_id}:${reference.locator}`}>
          <strong>{reference.source_id}</strong>: {reference.locator}
        </li>)}</ul>
      </article>)}</div>
    </section>
    <section aria-labelledby={`${idPrefix}-inspector-sources`}>
      <Typography component="h4" id={`${idPrefix}-inspector-sources`} variant="h3"><UiText text={"Source records"} /></Typography>
      <div className={styles.registerList}>{evidence.sources.map((source) => <article className={styles.registerItem} key={source.source_id}>
        <Typography component="h5" variant="h3">{source.source_label}</Typography>
        <dl className={styles.detailList}>
          <div><dt><UiText text={"Source ID"} /></dt><dd>{source.source_id}</dd></div>
          <div><dt><UiText text={"Family"} /></dt><dd>{source.source_family}</dd></div>
          <div><dt><UiText text={"Type"} /></dt><dd>{source.source_type}</dd></div>
          <div><dt><UiText text={"Canonical URL"} /></dt><dd>{source.canonical_url}</dd></div>
          <div><dt><UiText text={"Provider source ID"} /></dt><dd>{source.provider_source_id}</dd></div>
          <div><dt><UiText text={"Retrieved"} /></dt><dd><ReportTime value={source.retrieved_at} /></dd></div>
          <UiElement as={OptionalField} textProps={["label"]} label="Published" value={source.published_at} />
          <UiElement as={OptionalField} textProps={["label"]} label="Language" value={source.language} />
          <UiElement as={OptionalField} textProps={["label"]} label="Platform" value={source.platform} />
          <UiElement as={OptionalField} textProps={["label"]} label="Region" value={source.region} />
          <UiElement as={OptionalField} textProps={["label"]} label="Time scope" value={source.time_scope} />
          <div><dt><UiText text={"Attribution"} /></dt><dd>{source.attribution}</dd></div>
          <div><dt><UiText text={"Reuse note"} /></dt><dd>{source.reuse_note}</dd></div>
          <div><dt><UiText text={"Safe excerpt"} /></dt><dd>{source.safe_excerpt}</dd></div>
          <div><dt><UiText text={"Validation outcome"} /></dt><dd><UiText text={source.validation_outcome} /></dd></div>
        </dl>
      </article>)}</div>
    </section>
    </Card></DialogContent>
  </Dialog></SessionConfirmation>;
}

function G11cCoveragePanel({
  idPrefix,
  outer
}: {
  idPrefix: string;
  outer: SelectedIgdbWikidataResearchReportJsonExport;
}) {
  const [activeGroupId, setActiveGroupId] = useState<string | null>(null);
  const openerRef = useRef<HTMLButtonElement | null>(null);
  const headingRef = useRef<HTMLHeadingElement>(null);
  const activeGroup = outer.conflict_groups.find((group) =>
    group.conflict_group_id === activeGroupId) ?? null;

  useEffect(() => {
    if (!activeGroup) return;
    headingRef.current?.focus();
  }, [activeGroup]);

  function close(): void {
    setActiveGroupId(null);
    const opener = openerRef.current;
    openerRef.current = null;
    globalThis.setTimeout(() => opener?.isConnected && opener.focus(), 0);
  }

  return <Card
    aria-labelledby={`${idPrefix}-source-coverage-heading`}
    className={[cardStyles.panel, styles.disclosure].join(" ")}
    component="section"
  >
    <Typography component="h3" id={`${idPrefix}-source-coverage-heading`} variant="h3"><UiText text={"Source coverage and unresolved differences"} /></Typography>
    <dl className={styles.metadataGrid}>
      <div><dt><UiText text={"Publication mode"} /></dt><dd>{outer.source_coverage.publication_mode}</dd></div>
      <div><dt><UiText text={"Sources collected"} /></dt><dd>{outer.source_coverage.collected_source_count}<UiText text={" of 2"} /></dd></div>
      <div><dt><UiText text={"Fresh relation"} /></dt><dd>{outer.selection_binding.fresh_cross_source_relation}</dd></div>
      <div><dt><UiText text={"Independent triangulation"} /></dt><dd><UiText text={"No"} /></dd></div>
    </dl>
    <div className={styles.registerList}>{outer.source_coverage.sources.map((source) =>
      <article className={styles.registerItem} key={source.provider}>
        <Typography component="h4" variant="h3">{source.provider.toUpperCase()}</Typography>
        <p><UiText text={source.status} /> · {source.explanation}</p>
        {source.source_error_code ? <p><UiText text={"Error code: "} /><code>{source.source_error_code}</code></p> : null}
      </article>)}</div>
    {outer.source_coverage.limitation_codes.length ? <p><UiText text={"Comparison limitation: "} /><code>{outer.source_coverage.limitation_codes.join(", ")}</code>
    </p> : null}
    <Typography component="h4" variant="h3"><UiText text={"Deterministic unresolved differences"} /></Typography>
    {outer.conflict_groups.length ? <ul className={styles.referenceList}>
      {outer.conflict_groups.map((group) => <li key={group.conflict_group_id}>
        <Button
          className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
          onClick={(event) => {
            openerRef.current = event.currentTarget;
            setActiveGroupId(group.conflict_group_id);
          }}
          type="button"
          variant="outlined"
        ><UiText text={"Inspect "} />{group.comparison_field}<UiText text={" difference"} /></Button>
      </li>)}
    </ul> : <Typography component="p"><UiText text={"No deterministic unresolved-difference groups were emitted."} /></Typography>}
    {activeGroup ? <section
      aria-labelledby={`${idPrefix}-conflict-inspector-heading`}
      className={styles.evidenceInspector}
    >
      <Typography
        component="h4"
        id={`${idPrefix}-conflict-inspector-heading`}
        ref={headingRef}
        tabIndex={-1}
        variant="h3"
      >{activeGroup.comparison_field}<UiText text={" unresolved difference"} /></Typography>
      <p><code>{activeGroup.conflict_group_id}</code> · <UiText text={activeGroup.status} /></p>
      <div className={styles.registerList}>{activeGroup.observations.map((observation) =>
        <article className={styles.registerItem} key={observation.provider}>
          <Typography component="h5" variant="h3">{observation.provider.toUpperCase()}</Typography>
          <p>{observation.canonical_values.join(", ")}</p>
          <p><code>{observation.locator}</code></p>
        </article>)}</div>
      <Button
        className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
        onClick={close}
        type="button"
        variant="outlined"
      ><UiText text={"Close difference inspector"} /></Button>
    </section> : null}
  </Card>;
}

function ReportView({
  data,
  idPrefix,
  report,
  scopeContent,
  supplementaryReportContent,
  onInspect
}: {
  data?: AutomaticReportResultData;
  idPrefix: string;
  report: AutomaticResearchReportExport;
  scopeContent?: ReactNode;
  supplementaryReportContent?: ReactNode;
  onInspect: (claimId: string, opener: HTMLButtonElement) => void;
}) {
  const t = useUiCopy();
  const claims = new Map(report.report_claims.map((claim) => [claim.claim_id, claim]));
  const topFindingIds = new Set(report.top_finding_claim_ids);
  const statusCounts: Record<AutomaticReportSectionStatus, number> = {
    available: 0,
    insufficient_evidence: 0,
    not_collected: 0,
    source_unavailable: 0,
    conflicting_sources: 0
  };
  for (const section of report.sections) statusCounts[section.status] += 1;

  function reviewInReportSection(claim: AutomaticReportClaim): void {
    const section = report.sections.find((item) => item.section_id === claim.section_id);
    if (!section?.claim_ids.includes(claim.claim_id)) return;
    focusAndScrollToTarget(
      document.getElementById(sectionClaimTargetId(idPrefix, claim.claim_id))
    );
  }

  function returnToTopFinding(claimId: string): void {
    focusAndScrollToTarget(document.getElementById(topFindingTargetId(idPrefix, claimId)));
  }

  return <div className={styles.resultStack}>
    <Card className={[cardStyles.panel, styles.reportScopeSummary].join(" ")} component="section">
      {data ? data.operation === "research_report_example_run" ? <>
        <Typography component="h3" variant="h2"><UiText text={"Synthetic checked-in foundation"} /></Typography>
        <Typography component="p">{data.example.disclosure}</Typography>
        <Typography className={styles.criticalLimitation} component="p"><UiText text={"No live source acquisition occurred. This result remains current-response-only."} /></Typography>
        <details className={styles.reportScopeDetails}>
          <summary><UiText text={"Source, sampling, and retention details"} /></summary>
          <Typography component="p"><UiText text={"This checked-in synthetic result demonstrates the fixed report and evidence contract; it does not establish source truth, credibility, freshness, or provider-wide factual accuracy, and it creates no report history or persistence."} /></Typography>
        </details>
      </> : isPlayerFeedbackResult(data) ? <>
        <Typography component="h3" variant="h2"><UiText text={"Limited bilingual player-feedback research report"} /></Typography>
        <Typography component="p"><UiText text={"This bounded bilingual report combines exact IGDB identity/profile metadata, one exact Steam Store product description, and whichever fixed recent English and Simplified Chinese positive/negative review pairs were available."} /></Typography>
        <Typography className={styles.criticalLimitation} component="p"><UiText text={"Samples are non-representative, findings are English aggregate paraphrases, and the current interface presents this response only."} /></Typography>
        <details className={styles.reportScopeDetails}>
          <summary><UiText text={"Source, sampling, and retention details"} /></summary>
          <Typography component="p"><UiText text={"Collected: exact IGDB identity/profile metadata, one exact Steam Store product description, and whichever fixed recent English and Simplified Chinese positive/negative review pairs were available."} /></Typography>
          <Typography component="p"><UiText text={"Each stratum projects at most four reviews. The samples support no sentiment percentage, score, prevalence, nationality, residence, region, or market inference."} /></Typography>
          <Typography component="p"><UiText text={"Raw reviews and reviewer identity are not retained."} /></Typography>
        </details>
      </> : data.operation === "research_report_igdb_steam_store_browser_page_run" ? <>
        <Typography component="h3" variant="h2"><UiText text={"Limited multi-source browser-assisted research report"} /></Typography>
        <Typography component="p"><UiText text={"Collected: IGDB identity/profile metadata and one user-supplied, request-scoped Steam official product description."} /></Typography>
        <Typography className={styles.criticalLimitation} component="p"><UiText text={"Store copy is developer/publisher-controlled marketing material—not independent verification. The current interface presents this response only."} /></Typography>
        <details className={styles.reportScopeDetails}>
          <summary><UiText text={"Source, sampling, and retention details"} /></summary>
          <Typography component="p"><UiText text={"Not collected: player feedback, competitor context, recent official developments, or commercial market context."} /></Typography>
          <Typography component="p"><UiText text={"You manually completed provider access outside GameMarketLens and explicitly sent the current product page. GameMarketLens did not fetch the accepted page, automate the challenge, or import Cookie, session, account, or payment state."} /></Typography>
          <Typography component="p"><UiText text={"The raw capsule was not retained."} /></Typography>
        </details>
      </> : data.operation === "research_report_igdb_steam_store_profile_run" ? <>
        <Typography component="h3" variant="h2"><UiText text={"Limited multi-source research report"} /></Typography>
        <Typography component="p"><UiText text={"Collected: IGDB identity/profile metadata and one Steam official product description."} /></Typography>
        <Typography className={styles.criticalLimitation} component="p"><UiText text={"Store copy is developer/publisher-controlled marketing material—not independent verification, player sentiment, or market-performance evidence. The current interface presents this response only."} /></Typography>
        <details className={styles.reportScopeDetails}>
          <summary><UiText text={"Source, sampling, and retention details"} /></summary>
          <Typography component="p"><UiText text={"Not collected: player feedback, competitor context, recent official developments, or commercial market context."} /></Typography>
          <Typography component="p"><UiText text={"The Steam Store page is Valve-hosted. Automation/reuse terms remain unresolved; technical availability is not Valve permission."} /></Typography>
          <Typography component="p"><UiText text={"Raw provider material is not retained."} /></Typography>
        </details>
      </> : data.operation === "research_report_igdb_wikidata_game_profile_run" ? <>
        <Typography component="h3" variant="h2"><UiText text={"Combined IGDB + Wikidata conflict-aware report"} /></Typography>
        <Typography component="p"><UiText text={"Fresh exact-ID IGDB and exact-QID Wikidata profiles remain separate Source Records."} /></Typography>
        <Typography className={styles.criticalLimitation} component="p"><UiText text={"Neither source is a fallback, truth winner, or independent triangulation; the current interface presents this response only."} /></Typography>
        <details className={styles.reportScopeDetails}>
          <summary><UiText text={"Source, sampling, and retention details"} /></summary>
          <Typography component="p"><UiText text={"Source coverage, relation status, and conservative unresolved differences are shown in the operation-specific panel. Source-local conflict handling does not establish source truth, credibility, freshness, or provider-wide accuracy."} /></Typography>
          <Typography component="p"><UiText text={"The nested twelve-section report and evidence contract remain unchanged."} /></Typography>
        </details>
      </> : data.operation === "research_report_igdb_opencritic_critic_evidence_run" ? <>
        <Typography component="h3" variant="h2"><UiText text={"IGDB narrative with professional critic evidence"} /></Typography>
        <Typography component="p"><UiText text={"Source counts in the narrative refer to IGDB. The OpenCritic section follows below and is also available under Evidence. It separates attributed original excerpts from the Agent subjective opinion, which uses only those excerpts."} /></Typography>
      </> : data.operation === "research_report_igdb_itad_price_snapshot_run" ? <>
        <Typography component="h3" variant="h2"><UiText text={"IGDB narrative with ITAD price evidence"} /></Typography>
        <Typography component="p"><UiText text={"Source counts and source-scope statements in the narrative below refer to IGDB only. The independent ITAD price appendix follows the narrative and is also available under Evidence. Its quoted values are preserved directly from the supplier projection."} /></Typography>
      </> : data.operation === "research_report_wikidata_game_profile_run" ? <>
        <Typography component="h3" variant="h2"><UiText text={"Selected Wikidata game-profile report"} /></Typography>
        <Typography component="p"><UiText text={"One live exact-QID Wikidata source was used. Wikidata is community-maintained data, not an official developer or publisher statement."} /></Typography>
        <Typography className={styles.criticalLimitation} component="p"><UiText text={"No second source or fallback was used; the current interface presents this response only."} /></Typography>
        <details className={styles.reportScopeDetails}>
          <summary><UiText text={"Source, sampling, and retention details"} /></summary>
          <Typography component="p"><UiText text={"This report used configured OpenAI only after bounded source validation and token cleanup. It does not independently establish source truth, credibility, freshness, or provider-wide factual accuracy."} /></Typography>
          <Typography component="p"><UiText text={"This one-source profile does not collect player reviews, competitor research, market data, or recent announcements. Raw provider material is not retained."} /></Typography>
        </details>
      </> : <>
        <Typography component="h3" variant="h2"><UiText text={"Selected IGDB game-profile report"} /></Typography>
        <Typography component="p"><UiText text={"One live exact-ID IGDB source was used. IGDB is a third-party database, not an official developer or publisher statement."} /></Typography>
        <Typography className={styles.criticalLimitation} component="p"><UiText text={"No second source or fallback was used; the current interface presents this response only."} /></Typography>
        <details className={styles.reportScopeDetails}>
          <summary><UiText text={"Source, sampling, and retention details"} /></summary>
          <Typography component="p"><UiText text={"This report used configured OpenAI only after bounded source validation and token cleanup. It does not independently establish source truth, credibility, freshness, or provider-wide factual accuracy."} /></Typography>
          <Typography component="p"><UiText text={"This one-source profile does not collect player reviews, competitor research, market data, or recent announcements. Raw provider material is not retained."} /></Typography>
        </details>
      </> : scopeContent}
      {data && data.operation !== "research_report_example_run" ? <Typography component="p"><UiText text={"The capture status above is authoritative. When the configured backend saved this report, it can be reopened from Recent reports. Browser storage is not used. Raw provider, review, and browser material is not retained."} /></Typography> : null}
    </Card>
    {data && isPlayerFeedbackResult(data) ? <PlayerFeedbackCoverage data={data} /> : null}
    {supplementaryReportContent}
    <UiElement as={"dl"} textProps={["aria-label"]} aria-label="Primary automatic report metadata" className={styles.primaryMetadata}>
      <div><dt><UiText text={"Research object"} /></dt><dd>{report.research_object.title}</dd></div>
      <div><dt><UiText text={"Sources collected"} /></dt><dd>{report.source_records.length}</dd></div>
      <div><dt><UiText text={"Generated"} /></dt><dd><ReportTime value={report.generated_at} /></dd></div>
    </UiElement>
    <details className={styles.technicalReportDetails}>
      <summary><UiText text={"Technical report details"} /></summary>
      <UiElement as={"dl"} textProps={["aria-label"]} aria-label="Technical automatic report metadata" className={styles.technicalMetadata}>
        <div><dt><UiText text={"Canonical source"} /></dt><dd>{report.research_object.canonical_source}</dd></div>
        <div><dt><UiText text={"Report ID"} /></dt><dd>{report.report_id}</dd></div>
        <div><dt><UiText text={"Provider mode"} /></dt><dd>{report.provider_metadata.provider} / {report.provider_metadata.mode}</dd></div>
        <div><dt><UiText text={"Provider calls"} /></dt><dd>{report.provider_metadata.provider_call_count}</dd></div>
      </UiElement>
    </details>
    <section aria-labelledby={`${idPrefix}-status-summary`} className={styles.statusSummary}>
      <Typography component="h3" id={`${idPrefix}-status-summary`} variant="h2"><UiText text={"Section status summary"} /></Typography>
      <ul className={styles.statusSummaryList}>{sectionStatusSummary.map(({ status, label }) => <li key={status}>
        <strong>{statusCounts[status]}</strong> <UiText text={label} />
      </li>)}</ul>
      <Typography component="p"><UiText text={"These counts describe section availability in this report. They are not a confidence, credibility, quality, or source-coverage score."} /></Typography>
    </section>
    <section aria-labelledby={`${idPrefix}-top-findings`} className="gml-profile-summary">
      <Typography component="h3" id={`${idPrefix}-top-findings`} variant="h2"><UiText text={"Automatic top findings"} /></Typography>
      <div className={styles.claimList}>{report.top_finding_claim_ids.map((claimId) => {
        const claim = claims.get(claimId);
        return claim ? <ClaimCard
          claim={claim}
          idPrefix={idPrefix}
          isTopFinding
          key={claim.claim_id}
          onInspect={onInspect}
          onReviewInSection={reviewInReportSection}
          presentation="top_finding"
        /> : null;
      })}</div>
    </section>
    <div className="gml-report-reading">
    <nav aria-labelledby={`${idPrefix}-section-index-heading`} className={[styles.sectionIndex, "gml-profile-contents"].join(" ")}>
      <Typography
        className={styles.navigationTarget}
        component="h3"
        id={`${idPrefix}-section-index-heading`}
        tabIndex={-1}
        variant="h2"
      ><UiText text={"Report sections"} /></Typography>
      <ol className={styles.sectionIndexList}>{report.sections.map((section, index) => <li key={section.section_id}>
        <button
          aria-controls={sectionTargetId(idPrefix, section.section_id)}
          aria-label={t("Go to section {value1}: {value2} — {value3}", { value1: index + 1, value2: section.title, value3: t(statusLabels[section.status]) })}
          className={styles.sectionIndexButton}
          id={sectionIndexTargetId(idPrefix, section.section_id)}
          onClick={() => focusAndScrollToTarget(
            document.getElementById(sectionTargetId(idPrefix, section.section_id))
          )}
          type="button"
        >
          <span className={styles.sectionIndexNumber}>{String(index + 1).padStart(2, "0")}</span>
          <strong>{section.title}</strong>
          <span><UiText text={statusLabels[section.status]} /></span>
        </button>
      </li>)}</ol>
    </nav>
    <section aria-labelledby={`${idPrefix}-sections`} className="gml-profile-chapters">
      <Typography component="h3" id={`${idPrefix}-sections`} variant="h2"><UiText text={"All twelve report sections"} /></Typography>
      <div className={styles.sectionList}>{report.sections.map((section, index) => <Card
        aria-labelledby={sectionTargetId(idPrefix, section.section_id)}
        className={[styles.reportSection, "gml-profile-chapter"].join(" ")}
        component="article"
        key={section.section_id}
      >
        <div className={styles.sectionHeading}>
          <div>
            <Typography className={styles.eyebrow} component="p"><UiText text={"Section "} />{index + 1}<UiText text={" of 12"} /></Typography>
            <Typography
              className={styles.navigationTarget}
              component="h4"
              id={sectionTargetId(idPrefix, section.section_id)}
              tabIndex={-1}
              variant="h3"
            >{section.title}</Typography>
          </div>
          <StatusChip label={statusLabels[section.status]} tone={section.status === "available" ? "success" : "neutral"} />
        </div>
        {section.status === "available" ? <>
          <Typography component="p">{section.summary}</Typography>
          <div className={styles.claimList}>{section.claim_ids.map((claimId) => {
            const claim = claims.get(claimId);
            return claim ? <ClaimCard
              claim={claim}
              idPrefix={idPrefix}
              isTopFinding={topFindingIds.has(claim.claim_id)}
              key={claim.claim_id}
              onBackToTopFinding={returnToTopFinding}
              onInspect={onInspect}
              presentation="section"
            /> : null;
          })}</div>
        </> : <Typography className={styles.limitation} component="p">{section.limitation}</Typography>}
        <Button
          className={[buttonStyles.button, buttonStyles.secondary, styles.sectionBack].join(" ")}
          onClick={() => focusAndScrollToTarget(
            document.getElementById(sectionIndexTargetId(idPrefix, section.section_id))
          )}
          type="button"
          variant="outlined"
        ><UiText text={"Back to report sections"} /></Button>
      </Card>)}</div>
    </section>
    </div>
  </div>;
}

function EvidenceView({
  idPrefix,
  report
}: {
  idPrefix: string;
  report: AutomaticResearchReportExport;
}) {
  return <div className={styles.resultStack}>
    <ProfileEvidenceExplorer report={report} idPrefix={idPrefix} />
    <details className="gml-profile-registers"><summary><UiText text={"Complete evidence registers and validation limits"} /></summary>
    <Card className={[cardStyles.panel, styles.evidencePrimer].join(" ")} component="section">
      <Typography component="h3" variant="h2"><UiText text={"Evidence contract"} /></Typography>
      <ul>
        <li><UiText text={"Observation and source-summary claim text is projected from the displayed validated fact."} /></li>
        <li><UiText text={"The trace proves claim → fact → source relationship resolution."} /></li>
        <li><UiText text={"It does not independently verify source truth, credibility, freshness, or provider-wide factual accuracy."} /></li>
        <li><UiText text={"Inference, when present, remains explicitly labeled and supporting-only under the report contract."} /></li>
      </ul>
    </Card>
    <section aria-labelledby={`${idPrefix}-audit-register`}>
      <Typography component="h3" id={`${idPrefix}-audit-register`} variant="h2"><UiText text={"Claim evidence audit"} /></Typography>
      <div className={styles.registerList}>{report.claim_evidence_audit.map((row) => <Card className={[cardStyles.panel, cardStyles.compact].join(" ")} component="article" key={row.claim_id}>
        <Typography component="h4" variant="h3">{row.claim_id}</Typography>
        <p><UiText text={"Section: "} />{row.section_id}</p>
        <p><UiText text={"Facts: "} />{row.resolved_fact_ids.join(", ")}</p>
        <p><UiText text={"Sources: "} />{row.resolved_source_ids.join(", ")}</p>
      </Card>)}</div>
    </section>
    <section aria-labelledby={`${idPrefix}-fact-register`}>
      <Typography component="h3" id={`${idPrefix}-fact-register`} variant="h2"><UiText text={"Structured fact register"} /></Typography>
      <div className={styles.registerList}>{report.structured_facts.map((fact) => <Card className={[cardStyles.panel, cardStyles.compact].join(" ")} component="article" key={fact.fact_id}>
        <Typography component="h4" variant="h3">{fact.fact_id}</Typography>
        <p>{fact.statement}</p>
        <p><UiText text={classificationLabels[fact.classification]} /> · <UiText text={fact.fact_type} /></p>
      </Card>)}</div>
    </section>
    <section aria-labelledby={`${idPrefix}-source-register`}>
      <Typography component="h3" id={`${idPrefix}-source-register`} variant="h2"><UiText text={"Safe Source Record register"} /></Typography>
      <div className={styles.registerList}>{report.source_records.map((source) => <Card className={[cardStyles.panel, cardStyles.compact].join(" ")} component="article" key={source.source_id}>
        <Typography component="h4" variant="h3">{source.source_label}</Typography>
        <p>{source.source_id} · {source.source_family}</p>
        <p>{source.canonical_url}</p>
        <p>{source.safe_excerpt}</p>
      </Card>)}</div>
    </section>
    </details>
  </div>;
}

export interface AutomaticResearchReportPresenterProps {
  activeTab: AutomaticReportResultTab;
  currentData?: AutomaticReportResultData;
  downloadJsonFileName: string;
  savedArtifactDetail?: BffReportDetail;
  downloadsEnabled?: boolean;
  downloadMarkdownFileName: string;
  eyebrow: string;
  idPrefix: string;
  inspectedClaimId: string | null;
  label: string;
  onCloseInspector: () => void;
  onInspect: (claimId: string, opener: HTMLButtonElement) => void;
  onTabChange: (tab: AutomaticReportResultTab) => void;
  preTabsContent?: ReactNode;
  publishedJson:
    | AutomaticResearchReportExport
    | SelectedIgdbWikidataResearchReportJsonExport
    | ItadPriceSnapshotExport
    | OpenCriticExport;
  renderedMarkdown: string;
  report: AutomaticResearchReportExport;
  scopeContent?: ReactNode;
  supplementaryReportContent?: ReactNode;
}

export function AutomaticResearchReportPresenter({
  activeTab,
  currentData,
  downloadJsonFileName,
  savedArtifactDetail,
  downloadsEnabled = true,
  downloadMarkdownFileName,
  eyebrow,
  idPrefix,
  inspectedClaimId,
  label,
  onCloseInspector,
  onInspect,
  onTabChange,
  preTabsContent,
  publishedJson,
  renderedMarkdown,
  report,
  scopeContent,
  supplementaryReportContent
}: AutomaticResearchReportPresenterProps) {
  const t = useUiCopy();
  const jsonText = useMemo(() => JSON.stringify(publishedJson, null, 2), [publishedJson]);
  const downloads = useReportDownload(savedArtifactDetail ?? publishedJson, downloadsEnabled);
  const inspectorHeadingRef = useRef<HTMLHeadingElement>(null);

  // The modal owns initial focus. Opening evidence preserves the report's scroll position.

  function handleTabKeyDown(event: KeyboardEvent<HTMLButtonElement>) {
    const current = RESULT_TABS.findIndex((tab) => tab.id === activeTab);
    let next = current;
    if (event.key === "ArrowRight") next = (current + 1) % RESULT_TABS.length;
    else if (event.key === "ArrowLeft") next = (current - 1 + RESULT_TABS.length) % RESULT_TABS.length;
    else if (event.key === "Home") next = 0;
    else if (event.key === "End") next = RESULT_TABS.length - 1;
    else return;
    event.preventDefault();
    onTabChange(RESULT_TABS[next].id);
    document.getElementById(`${idPrefix}-tab-${RESULT_TABS[next].id}`)?.focus();
  }
  return <section
    aria-label={t("{value1} result", { value1: t(label) })}
    className={[styles.resultStack, styles.resultSurface, "gml-profile-reader"].join(" ")}
    id={`${idPrefix}-result-surface`}
  >
    <ProfileReportHeader report={report} eyebrow={eyebrow} label={label} headingId={`${idPrefix}-result-heading`}>
      <details className="gml-profile-originals" open>
        <summary><UiText text={"Original report downloads"} /></summary>
        <div className={styles.downloadActions}>
        <Button
          className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
          disabled={!downloadsEnabled || downloads.busy}
          onClick={() => void downloads.start("markdown", downloadMarkdownFileName, renderedMarkdown, savedArtifactDetail)}
          type="button"
          variant="outlined"
        >{downloads.protectedMode ? savedArtifactDetail ? <UiText text={"Download saved Markdown artifact"} /> : <UiText text={"Download current response Markdown"} /> : <UiText text={"Download automatic report Markdown"} />}</Button>
        <Button
          className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
          disabled={!downloadsEnabled || downloads.busy}
          onClick={() => void downloads.start("json", downloadJsonFileName, savedArtifactDetail ? "" : `${jsonText}\n`, savedArtifactDetail)}
          type="button"
          variant="outlined"
        >{downloads.protectedMode ? savedArtifactDetail ? <UiText text={"Download saved JSON artifact"} /> : <UiText text={"Download current response JSON"} /> : <UiText text={"Download automatic report JSON"} />}</Button>
        </div>
      </details>
    </ProfileReportHeader>
    {downloads.note ? <ActivityStatus compact busy={downloads.busy}><UiText text={downloads.note} /><RequestReference id={downloads.requestId} /></ActivityStatus> : null}
    {preTabsContent}
    <UiElement as={"div"} textProps={["aria-label"]} aria-label="Automatic report views" className="gml-report-tabs" role="tablist">
      {RESULT_TABS.map((tab) => <button
        aria-controls={`${idPrefix}-panel-${tab.id}`}
        aria-selected={activeTab === tab.id}
        id={`${idPrefix}-tab-${tab.id}`}
        key={tab.id}
        onClick={() => onTabChange(tab.id)}
        onKeyDown={handleTabKeyDown}
        role="tab"
        tabIndex={activeTab === tab.id ? 0 : -1}
        type="button"
      ><UiText text={tab.label} /></button>)}
    </UiElement>
    {inspectedClaimId && downloadsEnabled ? <EvidenceInspector
      claimId={inspectedClaimId}
      headingRef={inspectorHeadingRef}
      idPrefix={idPrefix}
      onClose={onCloseInspector}
      report={report}
    /> : null}
    {RESULT_TABS.map((tab) => <div
      aria-labelledby={`${idPrefix}-tab-${tab.id}`}
      className={styles.tabPanel}
      hidden={activeTab !== tab.id}
      id={`${idPrefix}-panel-${tab.id}`}
      key={tab.id}
      role="tabpanel"
      tabIndex={0}
    >
      {tab.id === "report" ? <ReportView
        data={currentData}
        idPrefix={idPrefix}
        onInspect={onInspect}
        report={report}
        scopeContent={scopeContent}
        supplementaryReportContent={supplementaryReportContent}
      /> : null}
      {tab.id === "evidence" && activeTab === "evidence" && downloadsEnabled ? <EvidenceView idPrefix={idPrefix} report={report} /> : null}
      {(tab.id === "report" || tab.id === "evidence") && publishedJson.schema_version === "selected_igdb_itad_price_snapshot_v1"
        ? <ItadPriceEvidence evidence={publishedJson.price_evidence} /> : null}
      {(tab.id === "report" || tab.id === "evidence") && publishedJson.schema_version === "selected_igdb_opencritic_critic_evidence_v1"
        ? <OpenCriticEvidence evidence={publishedJson.critic_evidence} /> : null}
      {tab.id === "markdown" ? <pre className={styles.textBlock}>{renderedMarkdown}</pre> : null}
      {tab.id === "json" ? <pre className={styles.textBlock}>{jsonText}</pre> : null}
    </div>)}
  </section>;
}

export function AutomaticResearchReportResult({
  data,
  capture,
  downloadsEnabled = true,
  idPrefix,
  label,
  activeTab,
  inspectedClaimId,
  onTabChange,
  onInspect,
  onCloseInspector
}: {
  data: AutomaticReportResultData;
  capture?: ReportCapture;
  downloadsEnabled?: boolean;
  idPrefix: string;
  label?: string;
  activeTab: AutomaticReportResultTab;
  inspectedClaimId: string | null;
  onTabChange: (tab: AutomaticReportResultTab) => void;
  onInspect: (claimId: string, opener: HTMLButtonElement) => void;
  onCloseInspector: () => void;
}) {
  const report = automaticResearchReportExport(data);
  const browserAssisted = data.operation ===
      "research_report_igdb_steam_store_browser_page_run" ||
    data.operation ===
      "research_report_igdb_steam_store_player_feedback_browser_page_run";
  return <AutomaticResearchReportPresenter
    activeTab={activeTab}
    currentData={data}
    downloadsEnabled={downloadsEnabled}
    downloadJsonFileName={downloadFileName(data, "json")}
    downloadMarkdownFileName={downloadFileName(data, "md")}
    eyebrow={captureStatusLabel(data, capture)}
    idPrefix={idPrefix}
    inspectedClaimId={inspectedClaimId}
    label={label ?? resultLabel(data)}
    onCloseInspector={onCloseInspector}
    onInspect={onInspect}
    onTabChange={onTabChange}
    preTabsContent={<>
      {browserAssisted ? <section
        aria-labelledby={`${idPrefix}-steam-browser-handoff-provenance-heading`}
        className={styles.disclosure}
      >
        <Typography
          component="h3"
          id={`${idPrefix}-steam-browser-handoff-provenance-heading`}
          variant="h3"
        ><UiText text={"Browser-assisted source handoff"} /></Typography>
        <Typography component="p"><UiText text={"You manually completed provider access outside GameMarketLens and explicitly sent the current Steam page through the WebExtension. The backend did not fetch the accepted page, observe or automate the challenge, or import Cookie, session, account, or payment state."} /></Typography>
        <dl className={styles.metadataGrid}>
          <div><dt><UiText text={"Method"} /></dt><dd>{data.source_handoff.method}</dd></div>
          <div><dt><UiText text={"Capture protocol"} /></dt><dd>{data.source_handoff.capture_protocol}</dd></div>
          <div><dt><UiText text={"Explicit action"} /></dt><dd>{data.source_handoff.explicit_user_action}</dd></div>
          <div><dt><UiText text={"Raw capture retained"} /></dt><dd>{data.source_handoff.raw_capture_retained ? <UiText text={"Yes"} /> : <UiText text={"No"} />}</dd></div>
        </dl>
        <Typography component="p"><UiText text={"Store copy remains developer/publisher-controlled marketing material. Technical success does not establish permission, truth, credibility, freshness, representativeness, usefulness, or provider-wide support."} /></Typography>
      </section> : null}
      {data.operation === "research_report_igdb_wikidata_game_profile_run"
        ? <G11cCoveragePanel idPrefix={idPrefix} outer={data.json_export} /> : null}
    </>}
    publishedJson={data.json_export}
    renderedMarkdown={data.rendered_markdown}
    report={report}
  />;
}
