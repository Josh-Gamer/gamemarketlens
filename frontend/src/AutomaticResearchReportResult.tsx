import { useMemo, type KeyboardEvent } from "react";

import Button from "@mui/material/Button";
import Card from "@mui/material/Card";
import Typography from "@mui/material/Typography";

import {
  resolveAutomaticReportEvidence,
  type AutomaticReportClaim,
  type AutomaticReportSectionStatus,
  type AutomaticResearchReportRunData
} from "./automaticResearchReport";
import { downloadText } from "./CompletedResultPanel";
import { StatusChip } from "./components/StatusChip";
import styles from "./AutomaticResearchReportWorkspace.module.css";
import buttonStyles from "./styles/shared/button.module.css";
import cardStyles from "./styles/shared/card.module.css";

export type AutomaticReportResultTab = "report" | "evidence" | "markdown" | "json";
const RESULT_TABS: Array<{ id: AutomaticReportResultTab; label: string }> = [
  { id: "report", label: "Report" },
  { id: "evidence", label: "Evidence" },
  { id: "markdown", label: "Markdown" },
  { id: "json", label: "JSON" }
];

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

function OptionalField({ label, value }: { label: string; value: string | null }) {
  return value ? <div><dt>{label}</dt><dd>{value}</dd></div> : null;
}

function ClaimCard({
  claim,
  onInspect
}: {
  claim: AutomaticReportClaim;
  onInspect: (claimId: string, opener: HTMLButtonElement) => void;
}) {
  return <Card className={[cardStyles.panel, cardStyles.compact, styles.claimCard].join(" ")} component="article">
    <div className={styles.claimHeading}>
      <Typography component="h4" variant="h3">{claim.title}</Typography>
      <div className={styles.chipRow}>
        <StatusChip label={classificationLabels[claim.classification]} tone="neutral" />
        <StatusChip label={claim.importance === "primary" ? "Primary" : "Supporting"} tone="neutral" />
      </div>
    </div>
    <Typography component="p">{claim.statement}</Typography>
    <Button
      aria-label={`Inspect evidence for ${claim.title}`}
      className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
      onClick={(event) => onInspect(claim.claim_id, event.currentTarget)}
      type="button"
      variant="outlined"
    >Inspect evidence</Button>
  </Card>;
}

function EvidenceInspector({
  data,
  claimId,
  onClose
}: {
  data: AutomaticResearchReportRunData;
  claimId: string;
  onClose: () => void;
}) {
  const evidence = resolveAutomaticReportEvidence(data.json_export, claimId);
  if (!evidence) return null;
  return <Card aria-label={`Evidence for ${evidence.claim.title}`} className={[cardStyles.panel, styles.inspector].join(" ")} component="section">
    <div className={styles.sectionHeading}>
      <div>
        <Typography className={styles.eyebrow} component="p">Claim evidence inspector</Typography>
        <Typography component="h3" variant="h2">{evidence.claim.title}</Typography>
      </div>
      <Button className={[buttonStyles.button, buttonStyles.secondary].join(" ")} onClick={onClose} type="button" variant="outlined">
        Close evidence
      </Button>
    </div>
    <section aria-labelledby="automatic-report-inspector-claim">
      <Typography component="h4" id="automatic-report-inspector-claim" variant="h3">Claim</Typography>
      <dl className={styles.detailList}>
        <div><dt>Claim ID</dt><dd>{evidence.claim.claim_id}</dd></div>
        <div><dt>Section</dt><dd>{evidence.claim.section_id}</dd></div>
        <div><dt>Classification</dt><dd>{classificationLabels[evidence.claim.classification]}</dd></div>
        <div><dt>Importance</dt><dd>{evidence.claim.importance}</dd></div>
        <div><dt>Statement</dt><dd>{evidence.claim.statement}</dd></div>
      </dl>
    </section>
    <section aria-labelledby="automatic-report-inspector-facts">
      <Typography component="h4" id="automatic-report-inspector-facts" variant="h3">Structured facts</Typography>
      <div className={styles.registerList}>{evidence.facts.map((fact) => <article className={styles.registerItem} key={fact.fact_id}>
        <Typography component="h5" variant="h3">{fact.fact_id}</Typography>
        <dl className={styles.detailList}>
          <div><dt>Fact type</dt><dd>{fact.fact_type}</dd></div>
          <div><dt>Subject</dt><dd>{fact.subject}</dd></div>
          <div><dt>Statement</dt><dd>{fact.statement}</dd></div>
          <div><dt>Classification</dt><dd>{classificationLabels[fact.classification]}</dd></div>
          <OptionalField label="Conflict group" value={fact.conflict_group} />
          <OptionalField label="Limitation" value={fact.limitation} />
        </dl>
        <ul className={styles.referenceList}>{fact.source_references.map((reference) => <li key={`${reference.source_id}:${reference.locator}`}>
          <strong>{reference.source_id}</strong>: {reference.locator}
        </li>)}</ul>
      </article>)}</div>
    </section>
    <section aria-labelledby="automatic-report-inspector-sources">
      <Typography component="h4" id="automatic-report-inspector-sources" variant="h3">Source records</Typography>
      <div className={styles.registerList}>{evidence.sources.map((source) => <article className={styles.registerItem} key={source.source_id}>
        <Typography component="h5" variant="h3">{source.source_label}</Typography>
        <dl className={styles.detailList}>
          <div><dt>Source ID</dt><dd>{source.source_id}</dd></div>
          <div><dt>Family</dt><dd>{source.source_family}</dd></div>
          <div><dt>Type</dt><dd>{source.source_type}</dd></div>
          <div><dt>Canonical URL</dt><dd>{source.canonical_url}</dd></div>
          <div><dt>Provider source ID</dt><dd>{source.provider_source_id}</dd></div>
          <div><dt>Retrieved</dt><dd>{source.retrieved_at}</dd></div>
          <OptionalField label="Published" value={source.published_at} />
          <OptionalField label="Language" value={source.language} />
          <OptionalField label="Platform" value={source.platform} />
          <OptionalField label="Region" value={source.region} />
          <OptionalField label="Time scope" value={source.time_scope} />
          <div><dt>Attribution</dt><dd>{source.attribution}</dd></div>
          <div><dt>Reuse note</dt><dd>{source.reuse_note}</dd></div>
          <div><dt>Safe excerpt</dt><dd>{source.safe_excerpt}</dd></div>
          <div><dt>Validation outcome</dt><dd>{source.validation_outcome}</dd></div>
        </dl>
      </article>)}</div>
    </section>
  </Card>;
}

function ReportView({
  data,
  onInspect
}: {
  data: AutomaticResearchReportRunData;
  onInspect: (claimId: string, opener: HTMLButtonElement) => void;
}) {
  const report = data.json_export;
  const claims = new Map(report.report_claims.map((claim) => [claim.claim_id, claim]));
  return <div className={styles.resultStack}>
    <Card className={[cardStyles.panel, styles.disclosure].join(" ")} component="section">
      <Typography component="h3" variant="h2">Synthetic checked-in foundation</Typography>
      <Typography component="p">{data.example.disclosure}</Typography>
      <Typography component="p">No live source acquisition occurred. No game-name-to-report integration exists yet.</Typography>
    </Card>
    <dl aria-label="Automatic report metadata" className={styles.metadataGrid}>
      <div><dt>Research object</dt><dd>{report.research_object.title}</dd></div>
      <div><dt>Canonical source</dt><dd>{report.research_object.canonical_source}</dd></div>
      <div><dt>Report ID</dt><dd>{report.report_id}</dd></div>
      <div><dt>Generated</dt><dd>{report.generated_at}</dd></div>
      <div><dt>Provider mode</dt><dd>{report.provider_metadata.provider} / {report.provider_metadata.mode}</dd></div>
      <div><dt>Provider calls</dt><dd>{report.provider_metadata.provider_call_count}</dd></div>
    </dl>
    <section aria-labelledby="automatic-report-top-findings">
      <Typography component="h3" id="automatic-report-top-findings" variant="h2">Automatic top findings</Typography>
      <div className={styles.claimList}>{report.top_finding_claim_ids.map((claimId) => {
        const claim = claims.get(claimId);
        return claim ? <ClaimCard claim={claim} key={claim.claim_id} onInspect={onInspect} /> : null;
      })}</div>
    </section>
    <section aria-labelledby="automatic-report-sections">
      <Typography component="h3" id="automatic-report-sections" variant="h2">All twelve report sections</Typography>
      <div className={styles.sectionList}>{report.sections.map((section, index) => <Card
        className={[cardStyles.panel, styles.reportSection].join(" ")}
        component="article"
        key={section.section_id}
      >
        <div className={styles.sectionHeading}>
          <div>
            <Typography className={styles.eyebrow} component="p">Section {index + 1} of 12</Typography>
            <Typography component="h4" variant="h3">{section.title}</Typography>
          </div>
          <StatusChip label={statusLabels[section.status]} tone={section.status === "available" ? "success" : "neutral"} />
        </div>
        {section.status === "available" ? <>
          <Typography component="p">{section.summary}</Typography>
          <div className={styles.claimList}>{section.claim_ids.map((claimId) => {
            const claim = claims.get(claimId);
            return claim ? <ClaimCard claim={claim} key={claim.claim_id} onInspect={onInspect} /> : null;
          })}</div>
        </> : <Typography className={styles.limitation} component="p">{section.limitation}</Typography>}
      </Card>)}</div>
    </section>
  </div>;
}

function EvidenceView({ data }: { data: AutomaticResearchReportRunData }) {
  const report = data.json_export;
  return <div className={styles.resultStack}>
    <Card className={[cardStyles.panel, styles.evidencePrimer].join(" ")} component="section">
      <Typography component="h3" variant="h2">Evidence contract</Typography>
      <ul>
        <li>A Source Record is validated provenance material, not automatically a verified fact.</li>
        <li>A Structured Fact is a typed supported record, not a final business conclusion.</li>
        <li>A Report Claim is report narrative supported by facts and sources.</li>
      </ul>
    </Card>
    <section aria-labelledby="automatic-report-audit-register">
      <Typography component="h3" id="automatic-report-audit-register" variant="h2">Claim evidence audit</Typography>
      <div className={styles.registerList}>{report.claim_evidence_audit.map((row) => <Card className={[cardStyles.panel, cardStyles.compact].join(" ")} component="article" key={row.claim_id}>
        <Typography component="h4" variant="h3">{row.claim_id}</Typography>
        <p>Section: {row.section_id}</p>
        <p>Facts: {row.resolved_fact_ids.join(", ")}</p>
        <p>Sources: {row.resolved_source_ids.join(", ")}</p>
      </Card>)}</div>
    </section>
    <section aria-labelledby="automatic-report-fact-register">
      <Typography component="h3" id="automatic-report-fact-register" variant="h2">Structured fact register</Typography>
      <div className={styles.registerList}>{report.structured_facts.map((fact) => <Card className={[cardStyles.panel, cardStyles.compact].join(" ")} component="article" key={fact.fact_id}>
        <Typography component="h4" variant="h3">{fact.fact_id}</Typography>
        <p>{fact.statement}</p>
        <p>{classificationLabels[fact.classification]} · {fact.fact_type}</p>
      </Card>)}</div>
    </section>
    <section aria-labelledby="automatic-report-source-register">
      <Typography component="h3" id="automatic-report-source-register" variant="h2">Safe Source Record register</Typography>
      <div className={styles.registerList}>{report.source_records.map((source) => <Card className={[cardStyles.panel, cardStyles.compact].join(" ")} component="article" key={source.source_id}>
        <Typography component="h4" variant="h3">{source.source_label}</Typography>
        <p>{source.source_id} · {source.source_family}</p>
        <p>{source.canonical_url}</p>
        <p>{source.safe_excerpt}</p>
      </Card>)}</div>
    </section>
  </div>;
}

export function AutomaticResearchReportResult({
  data,
  activeTab,
  inspectedClaimId,
  onTabChange,
  onInspect,
  onCloseInspector
}: {
  data: AutomaticResearchReportRunData;
  activeTab: AutomaticReportResultTab;
  inspectedClaimId: string | null;
  onTabChange: (tab: AutomaticReportResultTab) => void;
  onInspect: (claimId: string, opener: HTMLButtonElement) => void;
  onCloseInspector: () => void;
}) {
  const jsonText = useMemo(() => JSON.stringify(data.json_export, null, 2), [data]);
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
    document.getElementById(`automatic-report-tab-${RESULT_TABS[next].id}`)?.focus();
  }
  return <section aria-label={`${data.example.label} result`} className={styles.resultSurface}>
    <div className={styles.resultHeader}>
      <div>
        <Typography className={styles.eyebrow} component="p">Current response only</Typography>
        <Typography component="h2" variant="h2">{data.example.label}</Typography>
      </div>
      <div className={styles.downloadActions}>
        <Button
          className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
          onClick={() => downloadText(
            `${data.example.id}-automatic-report.md`,
            data.rendered_markdown,
            "text/markdown;charset=utf-8"
          )}
          type="button"
          variant="outlined"
        >Download automatic report Markdown</Button>
        <Button
          className={[buttonStyles.button, buttonStyles.secondary].join(" ")}
          onClick={() => downloadText(
            `${data.example.id}-automatic-report.json`,
            `${jsonText}\n`,
            "application/json;charset=utf-8"
          )}
          type="button"
          variant="outlined"
        >Download automatic report JSON</Button>
      </div>
    </div>
    <div aria-label="Automatic report views" className={styles.tabList} role="tablist">
      {RESULT_TABS.map((tab) => <button
        aria-controls={`automatic-report-panel-${tab.id}`}
        aria-selected={activeTab === tab.id}
        className={activeTab === tab.id ? styles.activeTab : styles.tab}
        id={`automatic-report-tab-${tab.id}`}
        key={tab.id}
        onClick={() => onTabChange(tab.id)}
        onKeyDown={handleTabKeyDown}
        role="tab"
        tabIndex={activeTab === tab.id ? 0 : -1}
        type="button"
      >{tab.label}</button>)}
    </div>
    {RESULT_TABS.map((tab) => <div
      aria-labelledby={`automatic-report-tab-${tab.id}`}
      className={styles.tabPanel}
      hidden={activeTab !== tab.id}
      id={`automatic-report-panel-${tab.id}`}
      key={tab.id}
      role="tabpanel"
      tabIndex={0}
    >
      {tab.id === "report" ? <ReportView data={data} onInspect={onInspect} /> : null}
      {tab.id === "evidence" ? <EvidenceView data={data} /> : null}
      {tab.id === "markdown" ? <pre className={styles.textBlock}>{data.rendered_markdown}</pre> : null}
      {tab.id === "json" ? <pre className={styles.textBlock}>{jsonText}</pre> : null}
    </div>)}
    {inspectedClaimId ? <EvidenceInspector claimId={inspectedClaimId} data={data} onClose={onCloseInspector} /> : null}
  </section>;
}
