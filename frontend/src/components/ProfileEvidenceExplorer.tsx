import { useState } from "react";
import { ArrowUpRight, FileSearch, Search } from "lucide-react";
import type { AutomaticResearchReportExport } from "../automaticResearchReport";
import { ReportTime } from "../presentation/ReportTime";
import { SessionConfirmation } from "../SessionConfirmation";
import Button from "./ui/button";
import { Dialog, DialogContent, DialogTitle } from "./ui/dialog";
import "../styles/evidence-explorer.css";
import cards from "../ReportCard.module.css";
import { useUiCopy, UiElement, UiText } from "../i18n/InterfaceLanguage";

export function ProfileEvidenceExplorer({ report, idPrefix }: {
  report: AutomaticResearchReportExport; idPrefix: string;
}) {
  const t = useUiCopy();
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
  return <UiElement as={"section"} textProps={["aria-label"]} className="gml-evidence-explorer" aria-label="Retained profile evidence">
    <header><p className="gml-kicker"><UiText text={"The research record"} /></p><h3><UiText text={"Explore the retained evidence."} /></h3><p><UiText text={"Follow each fact to its sources and report claims. Search includes facts that were not selected into a claim and makes no source requests."} /></p></header>
    <div className={`gml-evidence-filters ${cards.card}`}>
      <label><span><Search size={15} aria-hidden="true" /><UiText text={" Find in retained evidence"} /></span><UiElement as={"input"} textProps={["placeholder"]} type="search" value={query} onChange={event => setQuery(event.target.value)} placeholder="Text, fact ID or locator" /></label>
      <label><span><UiText text={"Source record"} /></span><select value={sourceId} onChange={event => setSourceId(event.target.value)}><option value="all"><UiText text={"All retained sources"} /></option>{report.source_records.map(source => <option key={source.source_id} value={source.source_id}>{source.source_label}</option>)}</select></label>
      <label className="gml-evidence-checkbox"><input type="checkbox" checked={unclaimed} onChange={event => setUnclaimed(event.target.checked)} /><UiText text={"Unclaimed facts only"} /></label>
    </div>
    <p className="gml-evidence-count" role="status">{facts.length}<UiText text={" of "} />{report.structured_facts.length}<UiText text={" retained facts"} /></p>
    <div className="gml-evidence-rows">{facts.map(fact => <article key={fact.fact_id}>
      <div className="gml-evidence-row-meta"><span><UiText text={fact.classification.replaceAll("_", " ")} /></span><span><UiText text={fact.fact_type.replaceAll("_", " ")} /></span></div>
      <h4>{fact.subject}</h4><p>{fact.statement}</p>
      <div className="gml-evidence-row-footer"><span>{claimed.has(fact.fact_id) ? <UiText text={"Linked to a report claim"} /> : <UiText text={"Retained · Not selected as a claim"} />}</span><Button size="sm" aria-label={t("Inspect retained fact {value1}", { value1: fact.fact_id })} onClick={() => setSelectedId(fact.fact_id)}><UiText text={"Inspect evidence "} /><ArrowUpRight aria-hidden="true" /></Button></div>
    </article>)}</div>
    {!facts.length && <div className="gml-evidence-empty"><FileSearch aria-hidden="true" size={32} /><h4><UiText text={"No facts match these filters."} /></h4><Button onClick={() => { setQuery(""); setSourceId("all"); setUnclaimed(false); }}><UiText text={"Clear filters"} /></Button></div>}
    <SessionConfirmation open={open} onInvalidate={close}><Dialog open={open} onClose={close} drawer aria-labelledby={idPrefix + "-fact-title"}>
      <p className="gml-kicker"><UiText text={"Inspect the evidence"} /></p><DialogTitle id={idPrefix + "-fact-title"}>{selected?.subject}</DialogTitle>
      <DialogContent>{selected && <>
        <section className="gml-evidence-detail"><h3><UiText text={"Retained fact"} /></h3><p>{selected.statement}</p><p><UiText text={selected.classification.replaceAll("_", " ")} /></p>{selected.limitation && <p>{selected.limitation}</p>}<code>{selected.fact_id}</code></section>
        {selected.source_references.map(ref => {
          const source = report.source_records.find(item => item.source_id === ref.source_id)!;
          return <section className="gml-evidence-detail" key={ref.source_id + ref.locator}>
            <h3>{source.source_label}</h3><p>{source.attribution}</p><dl><dt><UiText text={"Retrieved"} /></dt><dd><ReportTime value={source.retrieved_at} /></dd><dt><UiText text={"Locator"} /></dt><dd>{ref.locator}</dd><dt><UiText text={"Language / platform / region"} /></dt><dd>{source.language ?? <UiText text={"Unknown"} />} / {source.platform ?? <UiText text={"Unknown"} />} / {source.region ?? <UiText text={"Unknown"} />}</dd></dl>
            <a href={source.canonical_url} target="_blank" rel="noopener noreferrer"><UiText text={"Open attributed source "} /><ArrowUpRight size={15} aria-hidden="true" /></a>
            <details><summary><UiText text={"Exact source record"} /></summary><dl><dt><UiText text={"Source ID"} /></dt><dd>{source.source_id}</dd><dt><UiText text={"Provider source ID"} /></dt><dd>{source.provider_source_id}</dd><dt><UiText text={"Exact retrieval"} /></dt><dd>{source.retrieved_at}</dd><dt><UiText text={"Published"} /></dt><dd>{source.published_at ?? <UiText text={"Unknown"} />}</dd><dt><UiText text={"Time scope"} /></dt><dd>{source.time_scope ?? <UiText text={"Unknown"} />}</dd><dt><UiText text={"Content SHA-256"} /></dt><dd>{source.content_sha256}</dd><dt><UiText text={"Reuse note"} /></dt><dd>{source.reuse_note}</dd><dt><UiText text={"Safe excerpt"} /></dt><dd>{source.safe_excerpt}</dd><dt><UiText text={"Validation"} /></dt><dd>{source.validation_outcome}</dd></dl></details>
          </section>;
        })}
        <section className="gml-evidence-detail"><h3><UiText text={"Linked report claims"} /></h3>{report.report_claims.filter(claim => claim.fact_ids.includes(selected.fact_id)).map(claim => <article key={claim.claim_id}><h4>{claim.title}</h4><p>{claim.statement}</p><code>{claim.claim_id}</code></article>)}{!claimed.has(selected.fact_id) && <p><UiText text={"Retained evidence; not selected as a report claim."} /></p>}</section>
        {selected.conflict_group && <p><UiText text={"Unresolved conflict group: "} />{selected.conflict_group}</p>}
      </>}</DialogContent>
    </Dialog></SessionConfirmation>
  </UiElement>;
}
