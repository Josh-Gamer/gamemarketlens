import { useEffect, useRef, useState, type ReactNode } from "react";
import { Link, useLocation } from "react-router";
import { libraryVisitState } from "./libraryNavigation";
import type { BffReportDetail } from "./bffWire";
import type { JointReportExport } from "./jointReport";
import { REPORT_LANGUAGE_NAMES, type ReportLanguage } from "./reportLanguage";
import { readingFields, readingFieldLabels, type ReviewedReading } from "./reviewedReading";
import { useReportDownload, useReportWorkflow } from "./reportWorkflow";
import { EvidenceDrawer, FactCitations } from "./components/EvidenceExplorer";
import { Card } from "./components/ui/surface";
import Button from "./components/ui/button";
import { UiLanguageScope, UiText, useInterfaceLanguage, useUiCopy } from "./i18n/InterfaceLanguage";
import { pdfDownloadName } from "./presentation/downloadName";
import styles from "./JointReportResult.module.css";

const copy = {
  en: { title: "Reviewed edition", original: "Original report", load: "Opening the reviewed edition…",
    failed: "This reviewed edition could not be opened.", rationale: "Rationale", limits: "Limitations",
    opposing: "Counterevidence", download: "Download this edition as PDF" },
  "zh-CN": { title: "审查阅读版", original: "原始报告", load: "正在打开审查阅读版…",
    failed: "暂时无法打开此审查阅读版。", rationale: "依据", limits: "局限",
    opposing: "相反证据", download: "下载此版本的 PDF" },
  "zh-TW": { title: "審查閱讀版", original: "原始報告", load: "正在開啟審查閱讀版…",
    failed: "暫時無法開啟此審查閱讀版。", rationale: "依據", limits: "限制",
    opposing: "相反證據", download: "下載此版本的 PDF" }
};
const languages = ["en", "zh-CN", "zh-TW"] as const;

function ReviewedEditionLinks({ reportId, selected, available = languages }: {
  reportId: string; selected?: ReportLanguage; available?: readonly ReportLanguage[];
}) {
  const { language } = useInterfaceLanguage();
  const path = "/reports/" + reportId;
  const state = libraryVisitState(useLocation().state);
  return <nav aria-label={copy[language].title} className={styles.actions}>
    <span>{copy[language].title}</span>
    {available.map(lang => <Link key={lang} to={path + "?reviewed=" + lang} state={state} lang={lang}
      aria-current={selected === lang ? "page" : undefined}>{REPORT_LANGUAGE_NAMES[lang]}</Link>)}
    {selected && <Link to={path} state={state}>{copy[language].original}</Link>}
  </nav>;
}

export function AvailableReviewedEditionLinks({ original, enabled }: { original: JointReportExport; enabled: boolean }) {
  const workflow = useReportWorkflow();
  const [verified, setVerified] = useState<{ workflow: typeof workflow; original: JointReportExport; available: readonly ReportLanguage[] }>();
  useEffect(() => {
    if (!enabled || !workflow.current()) return;
    const controller = new AbortController();
    const reportId = original.report.report_id;
    const singleEdition = reportId === "report-cb609f31f15f";
    const separateFinals = reportId === "report-463fab0a2339" || singleEdition;
    const requested: readonly ReportLanguage[] = singleEdition ? ["zh-TW"] : separateFinals ? languages : ["en"];
    void Promise.allSettled(requested.map(lang => workflow.readReviewed(original, lang, controller.signal))).then(replies => {
      if (controller.signal.aborted || !workflow.inFlight()) return;
      const found = requested.filter((_, i) => {
        const reply = replies[i];
        return reply.status === "fulfilled" && !!reply.value.data;
      });
      setVerified(found.length ? { workflow, original, available: separateFinals ? found : languages } : undefined);
    });
    return () => controller.abort();
  }, [enabled, workflow, original]);
  return enabled && verified?.original === original && verified.workflow === workflow
    ? <ReviewedEditionLinks reportId={original.report.report_id} available={verified.available} /> : null;
}

export function ReviewedEditionRoute({ original, saved, enabled, children }: {
  original: JointReportExport; saved: BffReportDetail; enabled: boolean; children: ReactNode;
}) {
  const location = useLocation();
  const language = languages.find(lang => location.pathname === "/reports/" + original.report.report_id &&
    location.search === "?reviewed=" + lang);
  if (!language) return children;
  return <UiLanguageScope language={language}><ReviewedBody key={saved.artifacts.json.sha256 + language}
    original={original} saved={saved} language={language} enabled={enabled} /></UiLanguageScope>;
}

function ReviewedBody({ original, saved, language, enabled }: {
  original: JointReportExport; saved: BffReportDetail; language: ReportLanguage; enabled: boolean;
}) {
  const workflow = useReportWorkflow(), t = useUiCopy();
  const [result, setResult] = useState<{ owner: typeof workflow; reading: ReviewedReading | null }>();
  const [factId, setFactId] = useState<string | null>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  const reading = enabled && result?.owner === workflow ? result.reading : undefined;
  const download = useReportDownload(reading ?? original, !!reading && enabled);
  useEffect(() => {
    if (!enabled || !workflow.current()) return;
    const controller = new AbortController();
    const publish = (entry: ReviewedReading | null) => {
      if (!controller.signal.aborted && workflow.inFlight()) setResult({ owner: workflow, reading: entry });
    };
    void workflow.readReviewed(original, language, controller.signal).then(reply => publish(reply.data)).catch(() => publish(null));
    return () => controller.abort();
  }, [enabled, workflow, original, language]);
  useEffect(() => { heading.current?.focus({ preventScroll: true }); }, []);
  const facts = new Map(original.report.structured_facts.map(f => [f.fact_id, f]));
  const words = copy[language];
  return <Card component="section" className={styles.result} lang={language} aria-labelledby="reviewed-heading">
    <h2 id="reviewed-heading" ref={heading} tabIndex={-1}>{original.report.research_object.title} · {words.title}</h2>
    <ReviewedEditionLinks reportId={original.report.report_id} selected={language}
      available={["report-463fab0a2339", "report-cb609f31f15f"].includes(original.report.report_id) ? [language] : languages} />
    {reading ? <>
      <Button disabled={!enabled || download.busy} onClick={() => {
        void download.start("pdf", pdfDownloadName(original.report.research_object.title, original.report.generated_at, language),
          "", saved, { reviewed: language, digest: reading.edition_sha256 });
      }}>{words.download}</Button>
      {download.note && <p role="status"><UiText text={download.note} /></p>}
      {original.report.sections.map(section => {
        const rows = reading.paragraphs.filter(p => p.section === section.section_id);
        if (!rows.length) return null;
        return <section className={styles.section} key={section.section_id} data-reviewed-section={section.section_id}>
          <h3>{t(section.title)}</h3>
          {rows.map(row => <article key={row.unit_id} data-reviewed-paragraph={row.unit_id}>
            {row.credit && <p><strong>{row.credit}</strong></p>}
            <p>{row.text} <FactCitations facts={row.supporting.map(id => facts.get(id)!)} onInspect={setFactId} /></p>
            {readingFields.map(field => row[field] && <p key={field}><strong>{readingFieldLabels[language][field]}</strong> {row[field]}</p>)}
            {!!row.opposing.length && <p>{words.opposing} <FactCitations facts={row.opposing.map(id => facts.get(id)!)} onInspect={setFactId} /></p>}
          </article>)}
        </section>;
      })}
      <EvidenceDrawer value={original} factId={factId} enabled={enabled} idPrefix="reviewed" onClose={() => setFactId(null)} />
    </> : <p role="status">{reading === null ? words.failed : words.load}</p>}
  </Card>;
}
