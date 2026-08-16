import Card from "@mui/material/Card";
import Typography from "@mui/material/Typography";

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
import cardStyles from "./styles/shared/card.module.css";

function OperationMetadata({
  metadata
}: {
  metadata: AutomaticReportSafeOperationMetadata;
}) {
  return <Card className={[cardStyles.panel, styles.disclosure].join(" ")} component="section">
    <Typography component="h3" variant="h3">Saved operation scope</Typography>
    <dl className={styles.metadataGrid}>
      <div><dt>Report family</dt><dd>{AUTOMATIC_REPORT_FAMILY_LABELS[metadata.report_family]}</dd></div>
      {"igdb_source_id" in metadata ? <div><dt>IGDB source ID</dt><dd>{metadata.igdb_source_id ?? "Not collected"}</dd></div> : null}
      {"wikidata_qid" in metadata ? <div><dt>Wikidata QID</dt><dd>{metadata.wikidata_qid ?? "Not collected"}</dd></div> : null}
      {"selected_match_id" in metadata ? <div><dt>Selected match ID</dt><dd>{metadata.selected_match_id}</dd></div> : null}
      {"aggregation_revision" in metadata ? <div><dt>Aggregation revision</dt><dd>{metadata.aggregation_revision}</dd></div> : null}
      {"selection_revision" in metadata ? <div><dt>Selection revision</dt><dd>{metadata.selection_revision}</dd></div> : null}
      {"steam_app_id" in metadata ? <div><dt>Steam app ID</dt><dd>{metadata.steam_app_id}</dd></div> : null}
      {"steam_expected_title" in metadata ? <div><dt>Steam expected title</dt><dd>{metadata.steam_expected_title}</dd></div> : null}
      {"requested_source_count" in metadata ? <div><dt>Sources collected</dt><dd>{metadata.collected_source_count} of {metadata.requested_source_count}</dd></div> : null}
      {"publication_mode" in metadata ? <div><dt>Publication mode</dt><dd>{metadata.publication_mode}</dd></div> : null}
      {"conflict_group_count" in metadata ? <div><dt>Conflict groups</dt><dd>{metadata.conflict_group_count}</dd></div> : null}
      {"requested_language_pair_count" in metadata ? <>
        <div><dt>Language pairs collected</dt><dd>{metadata.collected_language_pair_count} of {metadata.requested_language_pair_count}</dd></div>
        <div><dt>Sources collected</dt><dd>{metadata.collected_source_count}</dd></div>
        <div><dt>English</dt><dd>{metadata.english_status === "collected" ? "Collected" : "Source unavailable"}</dd></div>
        <div><dt>Simplified Chinese</dt><dd>{metadata.simplified_chinese_status === "collected" ? "Collected" : "Source unavailable"}</dd></div>
      </> : null}
      <div><dt>Browser-assisted source family</dt><dd>{metadata.browser_assisted ? "Yes" : "No"}</dd></div>
      {metadata.browser_assisted ? <div><dt>Raw browser material retained</dt><dd>No</dd></div> : null}
    </dl>
  </Card>;
}

function HistoryMetadata({ data }: { data: AutomaticReportHistoryReadData }) {
  const lineage = data.metadata.lineage;
  return <Card className={[cardStyles.panel, styles.disclosure].join(" ")} component="section">
    <Typography component="h3" variant="h3">Read-only history metadata</Typography>
    <dl className={styles.metadataGrid}>
      <div><dt>Saved</dt><dd>{data.history.saved_at}</dd></div>
      <div><dt>Generated</dt><dd>{data.history.generated_at}</dd></div>
      <div><dt>Report ID</dt><dd>{data.history.report_id}</dd></div>
      <div><dt>Generation operation</dt><dd>{data.history.generation_operation}</dd></div>
      <div><dt>Report family</dt><dd>{AUTOMATIC_REPORT_FAMILY_LABELS[data.history.report_family]}</dd></div>
      <div><dt>Research object</dt><dd>{data.history.research_object.title}</dd></div>
      <div><dt>Research object ID</dt><dd>{data.history.research_object.research_object_id}</dd></div>
      <div><dt>Root report ID</dt><dd>{lineage.root_report_id}</dd></div>
      {lineage.parent_report_id ? <div><dt>Parent report ID</dt><dd>{lineage.parent_report_id}</dd></div> : null}
      <div><dt>Generation number</dt><dd>{lineage.generation_number}</dd></div>
      <div><dt>Refinement kind</dt><dd>{lineage.refinement_kind}</dd></div>
      {lineage.refinement_note ? <div><dt>Refinement note</dt><dd>{lineage.refinement_note}</dd></div> : null}
    </dl>
  </Card>;
}

function CombinedHistoryMetadata({ data }: { data: AutomaticReportHistoryReadData }) {
  if (data.json_export.schema_version !==
      "selected_igdb_wikidata_research_report_v1") return null;
  const outer = data.json_export;
  return <Card className={[cardStyles.panel, styles.disclosure].join(" ")} component="section">
    <Typography component="h3" variant="h3">Stored combined publication</Typography>
    <dl className={styles.metadataGrid}>
      <div><dt>Selected match</dt><dd>{outer.selection_binding.selected_match_id}</dd></div>
      <div><dt>Selected title</dt><dd>{outer.selection_binding.selected_title}</dd></div>
      <div><dt>Match classification</dt><dd>{outer.selection_binding.match_classification}</dd></div>
      <div><dt>Publication mode</dt><dd>{outer.source_coverage.publication_mode}</dd></div>
      <div><dt>Sources collected</dt><dd>{outer.source_coverage.collected_source_count} of 2</dd></div>
      <div><dt>Conflict groups</dt><dd>{outer.conflict_groups.length}</dd></div>
    </dl>
    {outer.conflict_groups.length ? <ul className={styles.referenceList}>
      {outer.conflict_groups.map((group) => <li key={group.conflict_group_id}>
        <strong>{group.comparison_field}</strong>: {group.status}
      </li>)}
    </ul> : <Typography component="p">No deterministic unresolved-difference groups were stored.</Typography>}
  </Card>;
}

export function HistoricalAutomaticResearchReportResult({
  activeTab,
  data,
  inspectedClaimId,
  onCloseInspector,
  onInspect,
  onTabChange
}: {
  activeTab: AutomaticReportResultTab;
  data: AutomaticReportHistoryReadData;
  inspectedClaimId: string | null;
  onCloseInspector: () => void;
  onInspect: (claimId: string, opener: HTMLButtonElement) => void;
  onTabChange: (tab: AutomaticReportResultTab) => void;
}) {
  const report = publishedAutomaticReportInner(data.json_export);
  const baseName = `${safeAutomaticReportTitle(data.history.research_object.title)}-${data.history.report_id}-saved-report`;
  return <AutomaticResearchReportPresenter
    activeTab={activeTab}
    downloadJsonFileName={`${baseName}.json`}
    downloadMarkdownFileName={`${baseName}.md`}
    eyebrow="Saved automatic report · Read-only history"
    idPrefix="saved-automatic-report"
    inspectedClaimId={inspectedClaimId}
    label={`${data.history.research_object.title} — Saved automatic report`}
    onCloseInspector={onCloseInspector}
    onInspect={onInspect}
    onTabChange={onTabChange}
    preTabsContent={<>
      <HistoryMetadata data={data} />
      <OperationMetadata metadata={data.metadata.operation_metadata} />
      <CombinedHistoryMetadata data={data} />
    </>}
    publishedJson={data.json_export}
    renderedMarkdown={data.rendered_markdown}
    report={report}
    scopeContent={<>
      <Typography component="h3" variant="h2">Saved automatic report</Typography>
      <Typography component="p">
        This report was reopened from immutable local history. No provider, source, model, or report-generation request was made.
      </Typography>
      <Typography className={styles.criticalLimitation} component="p">
        The saved report is read-only. Reopening it does not change active retention order, create a report, rerun research, refine scope, or replace the primary current result.
      </Typography>
      <details className={styles.reportScopeDetails}>
        <summary>Storage, retention, and privacy details</summary>
        <Typography component="p">
          Eligible reports use plaintext local filesystem storage with no application-layer encryption and no automatic TTL. Raw provider, review, and browser material is not retained.
        </Typography>
        <Typography component="p">
          Filesystem deletion is best-effort, has no secure-erase guarantee, and backups or cloud sync remain outside application control.
        </Typography>
      </details>
    </>}
  />;
}
