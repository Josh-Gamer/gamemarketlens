import { useMemo, useState } from "react";
import { ArrowUpRight, FileSearch, Search } from "lucide-react";
import type { JointReportExport, JointFact } from "../jointReport";
import { JOINT_STREAMS } from "../jointReport";
import { jointFactText } from "../JointEvidence";
import { dateLabel } from "../presentation/format";
import { Button } from "./ui/button";
import { Dialog, DialogTitle, DialogContent } from "./ui/dialog";
import { SessionConfirmation } from "../SessionConfirmation";
import "../styles/evidence-explorer.css";

import { sourceNames as streamNames } from "../presentation/sourceNames";
export function EvidenceExplorer({ value, onInspect }: { value: JointReportExport; onInspect: (id: string) => void }) {
  const [query, setQuery] = useState("");
  const [stream, setStream] = useState("all");
  const [unclaimed, setUnclaimed] = useState(false);
  const r = value.report;
  const claims = useMemo(() => new Set(r.report_claims.flatMap(claim => claim.fact_ids)), [r]);
  const rows = r.structured_facts.filter(fact => (stream === "all" || fact.stream === stream) &&
    (!unclaimed || !claims.has(fact.fact_id)) && (!query.trim() || [fact.fact_id, fact.statement, fact.locator,
      r.source_records.find(source => source.source_id === fact.source_id)?.attribution ?? ""].join(" ").toLocaleLowerCase().includes(query.trim().toLocaleLowerCase())));
  return <section className="gml-evidence-explorer" aria-label="Retained evidence explorer">
    <header><p className="gml-kicker">The research record</p><h3>Every fact has a place.</h3><p>Explore all retained evidence, including facts that were not selected into a claim. Filters work on this saved report and make no source requests.</p></header>
    <div className="gml-evidence-filters">
      <label><span><Search size={15} aria-hidden="true" /> Find in retained evidence</span><input type="search" value={query} onChange={event => setQuery(event.target.value)} placeholder="Search text, source or fact ID" /></label>
      <label><span>Evidence stream</span><select value={stream} onChange={event => setStream(event.target.value)}><option value="all">All streams</option>{JOINT_STREAMS.map(item => <option key={item} value={item}>{streamNames[item]}</option>)}</select></label>
      <label className="gml-evidence-checkbox"><input type="checkbox" checked={unclaimed} onChange={event => setUnclaimed(event.target.checked)} /> Unclaimed facts only</label>
    </div>
    <p className="gml-evidence-count" role="status">{rows.length} of {r.structured_facts.length} retained facts</p>
    <div className="gml-evidence-rows">{rows.map(fact => {
      const source = r.source_records.find(item => item.source_id === fact.source_id)!;
      const selected = r.report_claims.filter(claim => claim.fact_ids.includes(fact.fact_id));
      return <article key={fact.fact_id}>
        <div className="gml-evidence-row-meta"><span>{streamNames[fact.stream]}</span><span>{fact.kind.replaceAll("_", " ")}</span></div>
        <h4>{source.attribution}</h4><p>{jointFactText(fact)}</p>
        <div className="gml-evidence-row-footer"><span>{selected.length ? selected.length + " linked claim" + (selected.length === 1 ? "" : "s") : "Retained · Not selected as a claim"}</span>
          <Button size="sm" onClick={() => onInspect(fact.fact_id)}>Inspect evidence <ArrowUpRight aria-hidden="true" /></Button></div>
      </article>;
    })}</div>
    {!rows.length && <div className="gml-evidence-empty"><FileSearch size={32} strokeWidth={1.25} aria-hidden="true" /><h4>No facts match these filters.</h4><p>Clear the search or choose another stream to explore the saved record.</p><Button onClick={() => { setQuery(""); setStream("all"); setUnclaimed(false); }}>Clear filters</Button></div>}
  </section>;
}
export function EvidenceDrawer({ value, factId, onClose, enabled, idPrefix }: {
  value: JointReportExport; factId: string | null; onClose: () => void; enabled: boolean; idPrefix: string;
}) {
  const fact = value.report.structured_facts.find(item => item.fact_id === factId);
  const source = fact && value.report.source_records.find(item => item.source_id === fact.source_id);
  const claims = fact ? value.report.report_claims.filter(item => item.fact_ids.includes(fact.fact_id)) : [];
  const open = !!fact && !!source && enabled;
  return <SessionConfirmation open={open} onInvalidate={onClose}><Dialog open={open} onClose={onClose} drawer aria-labelledby={idPrefix + "-evidence-title"}>
    <p className="gml-kicker">Inspect the evidence</p><DialogTitle id={idPrefix + "-evidence-title"}>{source?.attribution}</DialogTitle>
    <DialogContent>{fact && source && <>
      <div className="gml-evidence-provenance"><span>{streamNames[fact.stream]}</span><span>{source.synthetic ? "Synthetic source" : "Attributed source"}</span></div>
      <section className="gml-evidence-detail"><h3>Retained fact</h3><p>{jointFactText(fact)}</p><code>{fact.fact_id}</code></section>
      <section className="gml-evidence-detail"><h3>Source record</h3><dl><dt>Retrieved</dt><dd><time dateTime={source.retrieved_at}>{dateLabel(source.retrieved_at)}</time></dd><dt>Platform / region</dt><dd>{source.platform ?? "Unknown platform"} / {source.region ?? "Unknown region"}</dd><dt>Language</dt><dd>{source.language ?? "Unknown"}</dd></dl><a href={source.canonical_url} target="_blank" rel="noopener noreferrer">Open attributed source <ArrowUpRight size={15} aria-hidden="true" /></a></section>
      <section className="gml-evidence-detail"><h3>Linked report claims</h3>{claims.length ? claims.map(claim => <article key={claim.claim_id}><p className="gml-evidence-classification">{claim.classification.replaceAll("_", " ")}</p><p>{claim.statement}</p><code>{claim.claim_id}</code></article>) : <p>Retained evidence; not selected as a report claim.</p>}</section>
      <details className="gml-evidence-detail"><summary>Exact identifiers and original value</summary><dl><dt>Source ID</dt><dd>{source.source_id}</dd><dt>Canonical locator</dt><dd>{fact.locator}</dd><dt>Source content SHA-256</dt><dd>{source.content_sha256}</dd><dt>Exact retrieval time</dt><dd>{source.retrieved_at}</dd></dl><pre>{fact.statement}</pre></details>
    </>}</DialogContent>
  </Dialog></SessionConfirmation>;
}
export function FactCitations({ facts, onInspect }: { facts: JointFact[]; onInspect: (id: string) => void }) {
  return <span className="gml-citations">{facts.map((fact, index) => <button type="button" key={fact.fact_id} onClick={() => onInspect(fact.fact_id)}
    aria-label={"Inspect " + streamNames[fact.stream] + " evidence " + fact.fact_id}>[{index + 1}]</button>)}</span>;
}
