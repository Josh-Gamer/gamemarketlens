import { useEffect, useRef, useState, type ReactNode } from "react";
import Button from "@mui/material/Button";
import Card from "@mui/material/Card";
import { useReportDownload, useReportWorkflow, type ReportCapture } from "./reportWorkflow";
import type { BffReportDetail } from "./bffWire";
import type { JointReportExport, JointSection } from "./jointReport";
import { same } from "./jointSchema";
import { JointCoverage, JointCritic, JointPrices, jointFactText } from "./JointEvidence";
import styles from "./JointReportResult.module.css";

function sectionStatus(section: JointSection): string {
  return section.status === "insufficient_evidence" &&
    ["agent_summary_and_next_checks", "evidence_and_limitations"].includes(section.section_id)
    ? "Insufficient evidence for game/market conclusions · See saved note"
    : section.status.replaceAll("_", " ");
}

export function JointReportResult({ value, saved, capture, enabled = true, idPrefix = "joint", before }: {
  value: JointReportExport; saved?: BffReportDetail; capture?: ReportCapture;
  enabled?: boolean; idPrefix?: string; before?: ReactNode;
}) {
  const [tab, setTab] = useState("report");
  const [note, setNote] = useState("");
  const workflow = useReportWorkflow();
  const download = useReportDownload(value, enabled);
  const pendingRead = useRef<AbortController | null>(null);
  const [readingOriginal, setReadingOriginal] = useState(false);
  useEffect(() => {
    const cancel = () => {
      pendingRead.current?.abort(); pendingRead.current = null;
      setReadingOriginal(false); setNote("");
    };
    const unregister = workflow.onInvalidation(cancel);
    if (!enabled) cancel();
    return () => { cancel(); unregister(); };
  }, [value, enabled, workflow]);
  const r = value.report, facts = new Map(r.structured_facts.map((f) => [f.fact_id, f]));
  const jump = (id: string) => {
    const target = document.getElementById(id);
    target?.focus(); target?.scrollIntoView({ block: "start" });
  };
  async function original(kind: "json" | "markdown" | "pdf") {
    if (!enabled || pendingRead.current || download.busy || !workflow.current()) return;
    const controller = new AbortController();
    pendingRead.current = controller; setReadingOriginal(true); setNote("");
    const current = () => pendingRead.current === controller && !controller.signal.aborted && workflow.inFlight();
    try {
      let detail = saved;
      if (!detail && capture?.kind === "protected" && capture.value.status === "saved") {
        const reply = await workflow.readReport(capture.value.report_id, controller.signal);
        if (!current()) return;
        if (reply.data?.kind === "protected" && same(reply.data.value.json_export, value)) detail = reply.data.value;
      }
      if (!current()) return;
      if (!detail) { setNote("Saved originals are unavailable. Open the saved report and try again."); return; }
      const filename = kind === "pdf" ? `GameMarketLens-${r.report_id}.pdf` : r.report_id + (kind === "json" ? ".json" : ".md");
      await download.start(kind, filename, "", detail);
    } catch { if (current()) setNote("The original could not be confirmed. No download started."); }
    finally {
      if (pendingRead.current === controller) { pendingRead.current = null; setReadingOriginal(false); }
    }
  }
  return <Card component="section" className={styles.result} aria-labelledby={idPrefix + "-heading"}>
    <p>{saved ? "Saved joint report · Read-only" : "Joint report"} · {value.coverage} coverage</p>
    <h2 id={idPrefix + "-heading"} tabIndex={-1}>{r.research_object.title}</h2>
    <p>{r.provider_metadata.provider === "mock" ? "Synthetic demonstration — invented sources and model response." : "Evidence-backed report from the admitted sources."}</p>
    <p>Generated: {r.generated_at}. {capture?.kind === "protected" && capture.value.status === "saved" ? "Saved to your history." : ""}</p>
    {before}
    {value.descriptor.steam_supplement && <p>
      Browser supplement received: {value.descriptor.steam_supplement.received_at}.
      Input scope: a new report root with a user-supplied Steam store page.
      {value.descriptor.steam_supplement.previous_report_id &&
        " Previous report retained: " + value.descriptor.steam_supplement.previous_report_id + "."}
      {" "}This is not a same-scope regeneration.
    </p>}
    <JointCoverage outcomes={value.outcomes} />
    <p>GameMarketLens PDF · A complete, branded edition of your saved research with sources and limitations.
      Exporting adds no model research and does not refresh facts. A downloaded file remains on your device after logout.</p>
    <div className={styles.actions}>
      <Button variant="contained" disabled={!enabled || !download.protectedMode || readingOriginal || download.busy}
        onClick={() => void original("pdf")}>Download PDF</Button>
    </div>
    {!download.protectedMode && <p>PDF export is available when you reopen a confirmed saved joint report in your account.</p>}
    <details><summary>Advanced downloads · Canonical originals</summary><div className={styles.actions}>
      <Button disabled={!enabled || readingOriginal || download.busy} onClick={() => void original("markdown")}>Download original Markdown</Button>
      <Button disabled={!enabled || readingOriginal || download.busy} onClick={() => void original("json")}>Download original JSON</Button>
    </div></details>
    <p role="status">{note || download.note}</p>
    <div role="tablist" aria-label="Joint report views" className={styles.actions}>
      {["report", "evidence", "markdown", "json"].map((name, i, all) => <button key={name}
        type="button" role="tab" id={idPrefix + "-tab-" + name} aria-selected={tab === name}
        aria-controls={idPrefix + "-panel"} tabIndex={tab === name ? 0 : -1}
        onClick={() => setTab(name)} onKeyDown={(event) => {
          const next = event.key === "ArrowRight" ? (i + 1) % 4 : event.key === "ArrowLeft" ? (i + 3) % 4 :
            event.key === "Home" ? 0 : event.key === "End" ? 3 : null;
          if (next !== null) { event.preventDefault(); setTab(all[next]); document.getElementById(idPrefix + "-tab-" + all[next])?.focus(); }
        }}>{name[0].toUpperCase() + name.slice(1)}</button>)}
    </div>
    <div role="tabpanel" id={idPrefix + "-panel"} aria-labelledby={idPrefix + "-tab-" + tab}>
      {tab === "report" && <>
        <nav aria-label="Joint report contents"><h3>Contents · 14 sections</h3>
          <ol className={styles.contents}>{r.sections.map((s) => <li key={s.section_id}>
            <a href={"#" + idPrefix + "-" + s.section_id} onClick={(event) => {
              event.preventDefault(); jump(idPrefix + "-" + s.section_id);
            }}>{s.title}</a> <span>{sectionStatus(s)}</span>
          </li>)}</ol>
        </nav>
        {r.sections.map((s) => <section key={s.section_id} className={styles.section}
          id={idPrefix + "-" + s.section_id} tabIndex={-1} aria-label={s.title}>
          <h3>{s.title}</h3><p>{sectionStatus(s)}</p>
          {s.limitation && <p>{s.limitation}</p>}
          {s.section_id === "professional_critic_evaluation" ? <JointCritic value={value} /> :
            s.section_id === "pricing_and_promotions" ? <JointPrices value={value} /> :
            s.claim_ids.map((id) => { const claim = r.report_claims.find((c) => c.claim_id === id)!;
              return <p key={id}>{claim.fact_ids.length === 1 ? jointFactText(facts.get(claim.fact_ids[0])!) : claim.statement}</p>; })}
          {s.section_id === "evidence_and_limitations" && <p>Review the Evidence view for every retained fact, source and claim.
            Store text is marketing; player samples are bounded and not representative; critics and prices cannot establish sales or market success.</p>}
          {!!s.claim_ids.length && <details><summary>Section evidence</summary>
            {s.claim_ids.map((id) => { const claim = r.report_claims.find((c) => c.claim_id === id)!;
              return <article key={id}><h4>{id} · {claim.classification}</h4>
                {claim.fact_ids.map((fid) => <p key={fid}>{facts.get(fid)!.source_id} → {fid} → {id}: {jointFactText(facts.get(fid)!)}</p>)}
              </article>; })}
          </details>}
        </section>)}
      </>}
      {tab === "evidence" && <>
        <h3>Saved limitations and next checks</h3>
        <p>These notes are part of the saved report. They do not add game facts or change coverage.</p>
        {r.sections.filter((s) => s.limitation).map((s) => <section key={s.section_id}
          className={styles.section} aria-label={"Saved note: " + s.title}>
          <h4>{s.title}</h4><p>{sectionStatus(s)}</p><p>{s.limitation}</p>
        </section>)}
        <h3>Source → Fact → Claim</h3>
        {r.source_records.map((s) => <section className={styles.section} key={s.source_id}><h4>{s.attribution}</h4>
          <p><a href={s.canonical_url} target="_blank" rel="noopener noreferrer">{s.canonical_url}</a></p>
          <p>{s.source_id} · Retrieved {s.retrieved_at} · {s.platform ?? "Platform unknown"} · {s.region ?? "Region unknown"}</p>
          {r.structured_facts.filter((f) => f.source_id === s.source_id).map((f) => <article key={f.fact_id}>
            <h5>{f.fact_id} · {f.kind}</h5><p>{jointFactText(f)}</p><p>Locator: {f.locator}</p>
            <p>Claims: {r.report_claims.filter((c) => c.fact_ids.includes(f.fact_id)).map((c) => c.claim_id).join(", ") || "Retained evidence; not selected as a claim"}</p>
          </article>)}
        </section>)}
      </>}
      {tab === "markdown" && <pre>{value.markdown}</pre>}
      {tab === "json" && <pre>{JSON.stringify(value, null, 2)}</pre>}
    </div>
  </Card>;
}
