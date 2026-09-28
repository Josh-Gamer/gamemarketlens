import { Card, Typography } from "./components/ui/surface";

import {
  AutomaticResearchReportPresenter,
  safeAutomaticReportTitle,
  type AutomaticReportResultTab
} from "./AutomaticResearchReportResult";
import {
  AUTOMATIC_REPORT_FAMILY_LABELS,
  publishedAutomaticReportInner,
  type AutomaticReportHistoryReadData,
  type AutomaticReportSafeOperationMetadata
} from "./automaticReportHistory";
import styles from "./AutomaticResearchReportWorkspace.module.css";
import { JointReportResult } from "./JointReportResult";
import { localReportSummary, type ReportHistoryDetail } from "./reportWorkflow";
import cardStyles from "./styles/shared/card.module.css";
import { useUiCopy, UiText } from "./i18n/InterfaceLanguage";

function OperationMetadata({
  metadata
}: {
  metadata: AutomaticReportSafeOperationMetadata;
}) {
  return <Card className={[cardStyles.panel, styles.disclosure].join(" ")} component="section">
    <Typography component="h3" variant="h3"><UiText text={"Saved operation scope"} /></Typography>
    <dl className={styles.metadataGrid}>
      <div><dt><UiText text={"Report family"} /></dt><dd><UiText text={AUTOMATIC_REPORT_FAMILY_LABELS[metadata.report_family]} /></dd></div>
      {"igdb_source_id" in metadata ? <div><dt><UiText text={"IGDB source ID"} /></dt><dd>{metadata.igdb_source_id ?? <UiText text={"Not collected"} />}</dd></div> : null}
      {"wikidata_qid" in metadata ? <div><dt><UiText text={"Wikidata QID"} /></dt><dd>{metadata.wikidata_qid ?? <UiText text={"Not collected"} />}</dd></div> : null}
      {"selected_match_id" in metadata ? <div><dt><UiText text={"Selected match ID"} /></dt><dd>{metadata.selected_match_id}</dd></div> : null}
      {"aggregation_revision" in metadata ? <div><dt><UiText text={"Aggregation revision"} /></dt><dd>{metadata.aggregation_revision}</dd></div> : null}
      {"selection_revision" in metadata ? <div><dt><UiText text={"Selection revision"} /></dt><dd>{metadata.selection_revision}</dd></div> : null}
      {"steam_app_id" in metadata ? <div><dt><UiText text={"Steam app ID"} /></dt><dd>{metadata.steam_app_id}</dd></div> : null}
      {"steam_expected_title" in metadata ? <div><dt><UiText text={"Steam expected title"} /></dt><dd>{metadata.steam_expected_title}</dd></div> : null}
      {"requested_source_count" in metadata ? <div><dt><UiText text={"Sources collected"} /></dt><dd>{metadata.collected_source_count}<UiText text={" of "} />{metadata.requested_source_count}</dd></div> : null}
      {"publication_mode" in metadata ? <div><dt><UiText text={"Publication mode"} /></dt><dd>{metadata.publication_mode}</dd></div> : null}
      {"conflict_group_count" in metadata ? <div><dt><UiText text={"Conflict groups"} /></dt><dd>{metadata.conflict_group_count}</dd></div> : null}
      {"requested_language_pair_count" in metadata ? <>
        <div><dt><UiText text={"Language pairs collected"} /></dt><dd>{metadata.collected_language_pair_count}<UiText text={" of "} />{metadata.requested_language_pair_count}</dd></div>
        <div><dt><UiText text={"Sources collected"} /></dt><dd>{metadata.collected_source_count}</dd></div>
        <div><dt><UiText text={"English"} /></dt><dd>{metadata.english_status === "collected" ? <UiText text={"Collected"} /> : <UiText text={"Source unavailable"} />}</dd></div>
        <div><dt><UiText text={"Simplified Chinese"} /></dt><dd>{metadata.simplified_chinese_status === "collected" ? <UiText text={"Collected"} /> : <UiText text={"Source unavailable"} />}</dd></div>
      </> : null}
      <div><dt><UiText text={"Browser-assisted source family"} /></dt><dd>{metadata.browser_assisted ? <UiText text={"Yes"} /> : <UiText text={"No"} />}</dd></div>
      {metadata.browser_assisted ? <div><dt><UiText text={"Raw browser material retained"} /></dt><dd><UiText text={"No"} /></dd></div> : null}
    </dl>
  </Card>;
}

function HistoryMetadata({ data }: { data: ReportHistoryDetail }) {
  const summary = data.summary;
  const lineage = data.kind === "local" ? data.value.metadata.lineage : data.value;
  return <details className={[cardStyles.panel, styles.disclosure].join(" ")}>
    <summary><UiText text={"Read-only history metadata"} /></summary>
    <dl className={styles.metadataGrid}>
      <div><dt><UiText text={"Saved"} /></dt><dd>{summary.savedAt}</dd></div>
      <div><dt><UiText text={"Generated"} /></dt><dd>{summary.generatedAt}</dd></div>
      <div><dt><UiText text={"Report ID"} /></dt><dd>{summary.id}</dd></div>
      <div><dt><UiText text={"Generation operation"} /></dt><dd>{summary.operation}</dd></div>
      <div><dt><UiText text={"Report family"} /></dt><dd>{summary.family === "joint_game_evidence" ? <UiText text={"Joint game evidence"} /> : AUTOMATIC_REPORT_FAMILY_LABELS[summary.family]}</dd></div>
      <div><dt><UiText text={"Research object"} /></dt><dd>{summary.title}</dd></div>
      <div><dt><UiText text={"Research object ID"} /></dt><dd>{summary.objectId}</dd></div>
      <div><dt><UiText text={"Root report ID"} /></dt><dd>{summary.rootId}</dd></div>
      {summary.parentId ? <div><dt><UiText text={"Parent report ID"} /></dt><dd>{summary.parentId}</dd></div> : null}
      <div><dt><UiText text={"Generation number"} /></dt><dd>{summary.generation}</dd></div>
      <div><dt><UiText text={"Refinement kind"} /></dt><dd>{lineage.refinement_kind}</dd></div>
      {lineage.refinement_note ? <div><dt><UiText text={"Refinement note"} /></dt><dd>{lineage.refinement_note}</dd></div> : null}
      {data.kind === "protected" ? <>
        <div><dt><UiText text={"Metadata version"} /></dt><dd>{data.value.metadata_version}</dd></div>
        <div><dt><UiText text={"Lineage version"} /></dt><dd>{data.value.lineage_version}</dd></div>
      </> : null}
    </dl>
    {data.kind === "protected" && data.value.parent_snapshot ? <p><UiText text={"Saved parent snapshot: "} />{data.value.parent_snapshot.research_object_title}<UiText text={", report "} />{data.value.parent_snapshot.report_id}.
    </p> : null}
  </details>;
}

function CombinedHistoryMetadata({ data }: { data: Pick<AutomaticReportHistoryReadData, "json_export"> }) {
  if (data.json_export.schema_version !==
      "selected_igdb_wikidata_research_report_v1") return null;
  const outer = data.json_export;
  return <Card className={[cardStyles.panel, styles.disclosure].join(" ")} component="section">
    <Typography component="h3" variant="h3"><UiText text={"Stored combined publication"} /></Typography>
    <dl className={styles.metadataGrid}>
      <div><dt><UiText text={"Selected match"} /></dt><dd>{outer.selection_binding.selected_match_id}</dd></div>
      <div><dt><UiText text={"Selected title"} /></dt><dd>{outer.selection_binding.selected_title}</dd></div>
      <div><dt><UiText text={"Match classification"} /></dt><dd>{outer.selection_binding.match_classification}</dd></div>
      <div><dt><UiText text={"Publication mode"} /></dt><dd>{outer.source_coverage.publication_mode}</dd></div>
      <div><dt><UiText text={"Sources collected"} /></dt><dd>{outer.source_coverage.collected_source_count}<UiText text={" of 2"} /></dd></div>
      <div><dt><UiText text={"Conflict groups"} /></dt><dd>{outer.conflict_groups.length}</dd></div>
    </dl>
    {outer.conflict_groups.length ? <ul className={styles.referenceList}>
      {outer.conflict_groups.map((group) => <li key={group.conflict_group_id}>
        <strong>{group.comparison_field}</strong>: {group.status}
      </li>)}
    </ul> : <Typography component="p"><UiText text={"No deterministic unresolved-difference groups were stored."} /></Typography>}
  </Card>;
}

export function HistoricalAutomaticResearchReportResult({
  activeTab, data, inspectedClaimId, onCloseInspector, onInspect, onTabChange, downloadsEnabled = true
}: {
  activeTab: AutomaticReportResultTab;
  data: ReportHistoryDetail | AutomaticReportHistoryReadData;
  inspectedClaimId: string | null;
  onCloseInspector: () => void;
  onInspect: (claimId: string, opener: HTMLButtonElement) => void;
  onTabChange: (tab: AutomaticReportResultTab) => void;
  downloadsEnabled?: boolean;
}) {
  const t = useUiCopy();
  const detail: ReportHistoryDetail = "kind" in data ? data
    : { kind: "local", value: data, summary: localReportSummary(data.history) };
  const published = detail.value.json_export;
  if (published.schema_version === "selected_joint_game_evidence_v1") {
    return <JointReportResult value={published}
      saved={detail.kind === "protected" ? detail.value : undefined}
      enabled={downloadsEnabled} idPrefix="saved-joint"
      before={<HistoryMetadata data={detail} />} />;
  }
  const report = publishedAutomaticReportInner(published);
  const baseName = `${safeAutomaticReportTitle(detail.summary.title)}-${detail.summary.id}-saved-report`;
  return <AutomaticResearchReportPresenter
    activeTab={activeTab}
    downloadJsonFileName={`${baseName}.json`}
    downloadMarkdownFileName={`${baseName}.md`}
    savedArtifactDetail={detail.kind === "protected" ? detail.value : undefined}
    downloadsEnabled={downloadsEnabled}
    eyebrow="Saved automatic report · Read-only history"
    idPrefix="saved-automatic-report"
    inspectedClaimId={inspectedClaimId}
    label={t("{value1} — Saved automatic report", { value1: detail.summary.title })}
    onCloseInspector={onCloseInspector}
    onInspect={onInspect}
    onTabChange={onTabChange}
    preTabsContent={<>
      <HistoryMetadata data={detail} />
      {detail.kind === "local" ? <OperationMetadata metadata={detail.value.metadata.operation_metadata} /> : null}
      <CombinedHistoryMetadata data={{ json_export: published }} />
    </>}
    publishedJson={published}
    renderedMarkdown={detail.kind === "local" ? detail.value.rendered_markdown : detail.value.markdown}
    report={report}
    scopeContent={<>
      <Typography component="h3" variant="h2"><UiText text={"Saved automatic report"} /></Typography>
      <Typography component="p">
        {detail.kind === "protected" ? <UiText text={"This report was reopened from your immutable saved history."} /> : <UiText text={"This report was reopened from immutable local history."} />}<UiText text={" No provider, source, model, or report-generation request was made."} /></Typography>
      <Typography className={styles.criticalLimitation} component="p"><UiText text={"The saved report is read-only. Reopening it does not change active retention order, create a report, rerun research, refine scope, or replace the primary current result."} /></Typography>
      <details className={styles.reportScopeDetails}>
        <summary><UiText text={"Storage, retention, and privacy details"} /></summary>
        <Typography component="p">{detail.kind === "protected" ? <UiText text={"Your latest five saved reports are retained for your account. Raw provider, review, and browser material is not retained in these reports."} /> : <UiText text={"Eligible reports use plaintext local filesystem storage with no application-layer encryption and no automatic TTL. Raw provider, review, and browser material is not retained."} />}
        </Typography>
        <Typography component="p">{detail.kind === "protected" ? <UiText text={"Removing an active report is not secure erase and does not remove previously downloaded files or backup copies."} /> : <UiText text={"Filesystem deletion is best-effort, has no secure-erase guarantee, and backups or cloud sync remain outside application control."} />}
        </Typography>
      </details>
    </>}
  />;
}
