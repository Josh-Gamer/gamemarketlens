import { useState } from "react";
import { ArrowUpRight, FileSearch, Search } from "lucide-react";
import type { AutomaticResearchReportExport } from "../automaticResearchReport";
import { dateLabel } from "../presentation/format";
import { SessionConfirmation } from "../SessionConfirmation";
import Button from "./ui/button";
import { Dialog, DialogContent, DialogTitle } from "./ui/dialog";
import "../styles/evidence-explorer.css";

export function ProfileEvidenceExplorer({ report, idPrefix }: {
  report: AutomaticResearchReportExport; idPrefix: string;
}) {
  const [query, setQuery] = useState("");
  const [sourceId, setSourceId] = useState("all");
  const [unclaimed, setUnclaimed] = useState(false);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const claimed = new Set(report.report_claims.flatMap(claim => claim.fact_ids));
  const facts = report.structured_facts.filter(fact =>
    (sourceId === "all" || fact.source_references.some(ref => ref.source_id === sourceId)) &&
    (!unclaimed || !claimed.has(fact.fact_id)) &&
    [fact.subject, fact.statement, fact.fact_id, ...fact.source_references.map(ref => ref.locator)]
      .join(" ").toLocaleLowerCase().includes(query.trim().toLocaleLowerCase()));
  const selected = report.structured_facts.find(fact => fact.fact_id === selectedId);
  const open = Boolean(selected);
  const close = () => setSelectedId(null);
  return <section className="gml-evidence-explorer" aria-label="Retained profile evidence">
    <header><p className="gml-kicker">The research record</p><h3>Explore the retained evidence.</h3><p>Follow each fact to its sources and report claims. Search includes facts that were not selected into a claim and makes no source requests.</p></header>
    <div className="gml-evidence-filters">
      <label><span><Search size={15} aria-hidden="true" /> Find in retained evidence</span><input type="search" value={query} onChange={event => setQuery(event.target.value)} placeholder="Text, fact ID or locator" /></label>
      <label><span>Source record</span><select value={sourceId} onChange={event => setSourceId(event.target.value)}><option value="all">All retained sources</option>{report.source_records.map(source => <option key={source.source_id} value={source.source_id}>{source.source_label}</option>)}</select></label>
      <label className="gml-evidence-checkbox"><input type="checkbox" checked={unclaimed} onChange={event => setUnclaimed(event.target.checked)} />Unclaimed facts only</label>
    </div>
    <p className="gml-evidence-count" role="status">{facts.length} of {report.structured_facts.length} retained facts</p>
    <div className="gml-evidence-rows">{facts.map(fact => <article key={fact.fact_id}>
      <div className="gml-evidence-row-meta"><span>{fact.classification.replaceAll("_", " ")}</span><span>{fact.fact_type.replaceAll("_", " ")}</span></div>
      <h4>{fact.subject}</h4><p>{fact.statement}</p>
      <div className="gml-evidence-row-footer"><span>{claimed.has(fact.fact_id) ? "Linked to a report claim" : "Retained · Not selected as a claim"}</span><Button size="sm" aria-label={"Inspect retained fact " + fact.fact_id} onClick={() => setSelectedId(fact.fact_id)}>Inspect evidence <ArrowUpRight aria-hidden="true" /></Button></div>
    </article>)}</div>
    {!facts.length && <div className="gml-evidence-empty"><FileSearch aria-hidden="true" size={32} /><h4>No facts match these filters.</h4><Button onClick={() => { setQuery(""); setSourceId("all"); setUnclaimed(false); }}>Clear filters</Button></div>}
    <SessionConfirmation open={open} onInvalidate={close}><Dialog open={open} onClose={close} drawer aria-labelledby={idPrefix + "-fact-title"}>
      <p className="gml-kicker">Inspect the evidence</p><DialogTitle id={idPrefix + "-fact-title"}>{selected?.subject}</DialogTitle>
      <DialogContent>{selected && <>
        <section className="gml-evidence-detail"><h3>Retained fact</h3><p>{selected.statement}</p><p>{selected.classification.replaceAll("_", " ")}</p>{selected.limitation && <p>{selected.limitation}</p>}<code>{selected.fact_id}</code></section>
        {selected.source_references.map(ref => {
          const source = report.source_records.find(item => item.source_id === ref.source_id)!;
          return <section className="gml-evidence-detail" key={ref.source_id + ref.locator}>
            <h3>{source.source_label}</h3><p>{source.attribution}</p><dl><dt>Retrieved</dt><dd><time dateTime={source.retrieved_at}>{dateLabel(source.retrieved_at)}</time></dd><dt>Locator</dt><dd>{ref.locator}</dd><dt>Language / platform / region</dt><dd>{source.language ?? "Unknown"} / {source.platform ?? "Unknown"} / {source.region ?? "Unknown"}</dd></dl>
            <a href={source.canonical_url} target="_blank" rel="noopener noreferrer">Open attributed source <ArrowUpRight size={15} aria-hidden="true" /></a>
            <details><summary>Exact source record</summary><dl><dt>Source ID</dt><dd>{source.source_id}</dd><dt>Provider source ID</dt><dd>{source.provider_source_id}</dd><dt>Exact retrieval</dt><dd>{source.retrieved_at}</dd><dt>Published</dt><dd>{source.published_at ?? "Unknown"}</dd><dt>Time scope</dt><dd>{source.time_scope ?? "Unknown"}</dd><dt>Content SHA-256</dt><dd>{source.content_sha256}</dd><dt>Reuse note</dt><dd>{source.reuse_note}</dd><dt>Safe excerpt</dt><dd>{source.safe_excerpt}</dd><dt>Validation</dt><dd>{source.validation_outcome}</dd></dl></details>
          </section>;
        })}
        <section className="gml-evidence-detail"><h3>Linked report claims</h3>{report.report_claims.filter(claim => claim.fact_ids.includes(selected.fact_id)).map(claim => <article key={claim.claim_id}><h4>{claim.title}</h4><p>{claim.statement}</p><code>{claim.claim_id}</code></article>)}{!claimed.has(selected.fact_id) && <p>Retained evidence; not selected as a report claim.</p>}</section>
        {selected.conflict_group && <p>Unresolved conflict group: {selected.conflict_group}</p>}
      </>}</DialogContent>
    </Dialog></SessionConfirmation>
  </section>;
}
