import { useMemo, type KeyboardEvent } from "react";
import { EnvelopeMessages } from "./EnvelopeMessages";
import { StructuredResultReview } from "./StructuredResultReview";
import type { ApiError, ApiWarning, CompletedRunData } from "./types";

export type ResultTab = "review" | "markdown" | "json" | "trace" | "audit" | "sources";
const TABS: Array<{ id: ResultTab; label: string }> = [
  { id: "review", label: "Review" }, { id: "markdown", label: "Markdown" },
  { id: "json", label: "JSON" }, { id: "trace", label: "Trace" },
  { id: "audit", label: "Audit" }, { id: "sources", label: "Sources" }
];
export interface CompletedResultIdentity {
  eyebrow: string; title: string; markdownFilename: string; jsonFilename: string; idPrefix: string;
}
const formatJson = (value: unknown) => JSON.stringify(value, null, 2);
export function downloadText(filename: string, contents: string, mimeType: string): void {
  const url = URL.createObjectURL(new Blob([contents], { type: mimeType }));
  const link = document.createElement("a");
  link.href = url; link.download = filename; document.body.append(link); link.click(); link.remove();
  URL.revokeObjectURL(url);
}
function JsonBlock({ value }: { value: unknown }) { return <pre className="json-block">{formatJson(value)}</pre>; }
function ResultTabs({ data, activeTab, onTabChange, idPrefix }: {
  data: CompletedRunData; activeTab: ResultTab; onTabChange: (tab: ResultTab) => void; idPrefix: string;
}) {
  const content = useMemo(() => {
    if (activeTab === "review") return <StructuredResultReview idPrefix={`${idPrefix}-review`} input={data.json_export} />;
    if (activeTab === "json") return <JsonBlock value={data.json_export} />;
    if (activeTab === "trace") return <div className="split-content">
      <section><h3>Analysis Trace</h3><JsonBlock value={data.analysis_trace} /></section>
      <section><h3>Executive Snapshot</h3><JsonBlock value={data.executive_snapshot} /></section>
    </div>;
    if (activeTab === "audit") return <JsonBlock value={data.evidence_audit} />;
    if (activeTab === "sources") return <JsonBlock value={data.source_register} />;
    return <pre className="markdown-block">{data.rendered_markdown}</pre>;
  }, [activeTab, data, idPrefix]);
  function keyDown(event: KeyboardEvent<HTMLButtonElement>) {
    const current = TABS.findIndex((tab) => tab.id === activeTab);
    let next = current;
    if (event.key === "ArrowRight") next = (current + 1) % TABS.length;
    else if (event.key === "ArrowLeft") next = (current - 1 + TABS.length) % TABS.length;
    else if (event.key === "Home") next = 0;
    else if (event.key === "End") next = TABS.length - 1;
    else return;
    event.preventDefault(); onTabChange(TABS[next].id);
    document.getElementById(`${idPrefix}-tab-${TABS[next].id}`)?.focus();
  }
  return <section className="result-tabs">
    <div aria-label="Result views" className="tab-list" role="tablist">{TABS.map((tab) =>
      <button aria-controls={`${idPrefix}-panel`} aria-selected={activeTab === tab.id}
        className={activeTab === tab.id ? "tab active" : "tab"} id={`${idPrefix}-tab-${tab.id}`}
        key={tab.id} onClick={() => onTabChange(tab.id)} onKeyDown={keyDown} role="tab"
        tabIndex={activeTab === tab.id ? 0 : -1} type="button">{tab.label}</button>)}</div>
    <div aria-labelledby={`${idPrefix}-tab-${activeTab}`} className="tab-panel"
      id={`${idPrefix}-panel`} role="tabpanel" tabIndex={0}>{content}</div>
  </section>;
}
export function CompletedResultPanel({ data, identity, warnings, errors, activeTab, onTabChange, busy = false }: {
  data: CompletedRunData; identity: CompletedResultIdentity; warnings: ApiWarning[]; errors: ApiError[];
  activeTab: ResultTab; onTabChange: (tab: ResultTab) => void; busy?: boolean;
}) {
  const meta = data.run_metadata;
  return <section aria-label={`${identity.title} result`} className="panel result-panel">
    <div className="section-heading"><span className="pill ok">{busy ? "Running new analysis" : "Completed"}</span></div>
    <EnvelopeMessages errors={errors} label="Completed run messages" warnings={warnings} />
    <div className="result-header"><div><p className="eyebrow">{identity.eyebrow}</p><h2>{identity.title}</h2></div>
      <div className="result-actions">
        <button type="button" onClick={() => downloadText(identity.markdownFilename, data.rendered_markdown, "text/markdown;charset=utf-8")}>Download Markdown</button>
        <button type="button" onClick={() => downloadText(identity.jsonFilename, formatJson(data.json_export), "application/json;charset=utf-8")}>Download JSON</button>
      </div></div>
    <dl aria-label="Run metadata" className="metric-grid">
      <div><dt>Schema</dt><dd>{meta.schema_version}</dd></div><div><dt>Provider</dt><dd>{meta.provider ?? "Not returned"}</dd></div>
      <div><dt>Mode</dt><dd>{meta.provider_mode ?? "Not returned"}</dd></div><div><dt>Generated</dt><dd>{meta.generated_at}</dd></div>
    </dl>
    <ResultTabs activeTab={activeTab} data={data} idPrefix={identity.idPrefix} onTabChange={onTabChange} />
  </section>;
}
