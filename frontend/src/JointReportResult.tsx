import { useCallback, useEffect, useRef, useState, useSyncExternalStore, type ReactNode } from "react";
import { useInRouterContext } from "react-router";
import { AvailableReviewedEditionLinks, ReviewedEditionRoute } from "./ReviewedEditionRoute";
import { reviewedOriginalFor } from "./reviewedReading";
import { ReportLanguageRoute } from "./ReportLanguageRoute";
import { ComparedEventRoute } from "./ComparedEventRoute";
import { ComparedPriceRoute } from "./ComparedPriceRoute";
import { ReportEvidenceRoute } from "./ReportEvidenceRoute";
import { ReadingNotes, analysisReadingNotes, translationReadingNotes } from "./presentation/ReportReadingNotes";
import { ActivityStatus } from "./components/ActivityStatus";
import { ReportTime } from "./presentation/ReportTime";
import Button from "./components/ui/button";
import { Card } from "./components/ui/surface";
import { useReportDownload, useReportWorkflow, type ReportCapture } from "./reportWorkflow";
import { RequestReference } from "./components/RequestReference";
import type { BffReportDetail } from "./bffWire";
import type { JointReportExport } from "./jointReport";
import { hasBaseObservationGap, sectionStatus } from "./presentation/sectionNotes";
import { SectionNotes } from "./presentation/JointSectionNotes";
import { CoverageGroup, coverageGroups, type ReaderSection } from "./presentation/JointCoverageGroups";
import { same } from "./jointSchema";
import { JointCoverage, JointCritic, JointPrices, jointFactText } from "./JointEvidence";
import { JointReaderClaim } from "./presentation/JointReaderClaim";
import { SteamPurchaseOptions } from "./SteamPurchaseOptions";
import { pdfDownloadName } from "./presentation/downloadName";
import { EvidenceExplorer, EvidenceDrawer, FactCitations } from "./components/EvidenceExplorer";
import { ReportHeader } from "./components/ReportHeader";
import { PrivateGameVisual } from "./components/PrivateGameVisual";
import { Download } from "lucide-react";
import styles from "./JointReportResult.module.css";
import { useUiCopy, UiElement, UiText, UiLanguageScope } from "./i18n/InterfaceLanguage";
import { REPORT_LANGUAGE_NAMES } from "./reportLanguage";
import { ReportLanguagePanel } from "./ReportLanguagePanel";
import type { ReportLanguageSelection, ReportPdfSelection } from "./reportLanguageSelection";
import { useInterfaceLanguage } from "./i18n/InterfaceLanguage";
import { SavedStrategyReadError, SavedStrategyAvailability, useStrategy } from "./StrategyResearch";
import { StrategySection, StrategyEvidence, strategyText } from "./StrategyReader";
import { useSavedNews } from "./useSavedNews";
import { NewsSection, NewsEvidenceSection, NewsOriginalNotes } from "./NewsReader";
import { useSavedCommercial } from "./useSavedCommercial";
import { CommercialSection, CommercialEvidenceSection } from "./CommercialReader";
import { commercialTitle } from "./commercialReaderCopy";
import { useSavedResultRevision } from "./useSavedResultRevision";
import { commercialSelection } from "./commercialSelection";
import { AudienceSection, AudienceEvidenceSection } from "./AudienceReader";
import { PlaySection, playTitle } from "./PlayReader";
import { audienceTitle } from "./AudienceLanguageTable";

type JointReportResultProps = {
  value: JointReportExport; saved?: BffReportDetail; capture?: ReportCapture;
  enabled?: boolean; idPrefix?: string; before?: ReactNode;
};
export function JointReportResult(props: JointReportResultProps) {
  const workflow = useReportWorkflow(), store = workflow.translations;
  const routed = useInRouterContext();
  useSyncExternalStore(store.subscribe, store.snapshot);
  const original = props.value;
  const savedId = props.saved?.summary.report_id ??
    (props.capture?.kind === "protected" && props.capture.value.status === "saved" ? props.capture.value.report_id : null);
  const available = workflow.kind === "protected" && savedId === original.report.report_id &&
    !original.presentation && !original.reader_language;
  const interactive = available && props.enabled !== false && workflow.current();
  const entry = available ? store.get(original) : undefined;
  const completion = useSavedResultRevision(original.report.report_id);
  useEffect(() => { if (interactive) store.ensure(original); }, [interactive, original, store, entry]);
  useEffect(() => {
    if (interactive && completion) void store.afterCompletion(original, completion);
  }, [interactive, completion, original, store]);
  const value = entry?.data?.report ?? original;
  const language = store.language(original), uiLanguage = useInterfaceLanguage().language;
  const selection: ReportLanguageSelection | undefined = entry?.data?.report ? {
    language, ...(entry.data.selected_revision ? { revision: entry.data.selected_revision } : {})
  } : undefined;
  const originalPdf = available &&
    entry?.data?.availability === "not_generated" && entry.data.state === "not_requested" &&
    !entry.busy && !entry.failure && !store.unconfirmed(original);
  const hasReviewed = routed && available && props.saved?.artifacts.json.sha256 === reviewedOriginalFor(original.report.report_id);
  const notice = available ? <UiLanguageScope language={uiLanguage}>
    {hasReviewed && <AvailableReviewedEditionLinks original={original} enabled={interactive} />}
    <ReportLanguagePanel original={original} store={store} enabled={interactive} idPrefix={props.idPrefix ?? "joint"} />
  </UiLanguageScope> : undefined;
  const report = <UiLanguageScope language={entry?.data?.report ? language : original.descriptor.report_language}>
    {available && routed && <ReportLanguageRoute original={original} store={store} enabled={interactive} />}
    <JointReportBody {...props} value={value} originalValue={original}
      translationNotice={notice} pdfSelection={originalPdf ? "original" : selection} originalPdf={originalPdf}
      pdfReady={!available || !!selection || originalPdf} />
  </UiLanguageScope>;
  return hasReviewed && props.saved ? <ReviewedEditionRoute original={original} saved={props.saved} enabled={interactive}>
    {report}</ReviewedEditionRoute> : report;
}
function JointReportBody({ value, originalValue = value, translationNotice, pdfSelection, pdfReady = true, originalPdf = false,
  saved, capture, enabled = true, idPrefix = "joint", before }:
  JointReportResultProps & { originalValue?: JointReportExport; translationNotice?: ReactNode;
    pdfSelection?: ReportPdfSelection; pdfReady?: boolean; originalPdf?: boolean }) {
  const t = useUiCopy(), routed = useInRouterContext();
  const artworkReportId = saved?.summary.report_id ??
    (capture?.kind === "protected" && capture.value.status === "saved" ? capture.value.report_id : undefined);
  const artworkKey = `${artworkReportId}:${value.report.generated_at}`;
  const [artworkRead, setArtworkRead] = useState<{ key: string; ready: boolean; revision: number }>();
  const onSavedArtworkRead = useCallback((ready: boolean, revision: number) =>
    setArtworkRead({ key: artworkKey, ready, revision }), [artworkKey]);
  const [tab, setTab] = useState("report");
  const [factId, setFactId] = useState<string | null>(null);
  const [note, setNote] = useState("");
  const workflow = useReportWorkflow();
  const strategyEnabled = enabled && workflow.kind === "protected" &&
    (saved?.summary.report_id === originalValue.report.report_id ||
      capture?.kind === "protected" && capture.value.status === "saved" && capture.value.report_id === originalValue.report.report_id);
  const strategy = useStrategy(originalValue.report.report_id, strategyEnabled);
  const news = useSavedNews(originalValue.report.report_id, strategyEnabled, saved?.artifacts.json.sha256);
  const commercial = useSavedCommercial(originalValue.report.report_id, strategyEnabled, saved?.artifacts.json.sha256);
  const [commercialEvidenceId, setCommercialEvidenceId] = useState<string | null>(null);
  const [audienceEvidenceId, setAudienceEvidenceId] = useState<string | null>(null);
  const [audienceReturn, setAudienceReturn] = useState("audience_context");
  useEffect(() => {
    if (tab === "evidence" && audienceEvidenceId && commercial.data?.commercial?.audience) {
      const target = document.getElementById(idPrefix + "-audience-evidence-" + audienceEvidenceId);
      target?.focus(); target?.scrollIntoView({ block: "start" }); setAudienceEvidenceId(null);
    }
  }, [tab, audienceEvidenceId, commercial.data, idPrefix]);
  useEffect(() => {
    if (tab === "evidence" && commercialEvidenceId && commercial.data?.commercial) {
      const target = document.getElementById(idPrefix + "-commercial-evidence-" + commercialEvidenceId);
      target?.focus(); target?.scrollIntoView({ block: "start" }); setCommercialEvidenceId(null);
    }
  }, [tab, commercialEvidenceId, commercial.data, idPrefix]);
  const newsRevision = news.data?.news?.saved_sha256;
  const [newsVisit, setNewsVisit] = useState<{ excerptId: string; eventId: string; revision: string } | null>(null);
  useEffect(() => {
    if (!newsVisit) return;
    if (tab !== "evidence" || newsVisit.revision !== newsRevision) {
      setNewsVisit(null);
      return;
    }
    const target = document.getElementById(idPrefix + "-news-evidence-" + newsVisit.excerptId);
    const excerpt = target?.querySelector<HTMLDetailsElement>("details[data-repeated-excerpt]");
    if (excerpt) excerpt.open = true;
    target?.focus(); target?.scrollIntoView({ block: "start" });
  }, [tab, newsVisit, newsRevision, idPrefix]);
  const strategyLanguage = value.reader_language ?? value.presentation?.language ?? value.descriptor.report_language ?? "en";
  const [strategyEvidenceId, setStrategyEvidenceId] = useState<string | null>(null);
  const [reportReturn, setReportReturn] = useState<{ section: string; citation?: string } | null>(null);
  function returnToReport(section: string, citation?: string) {
    setReportReturn({ section, citation });
    setTab("report");
  }
  useEffect(() => {
    if (tab !== "report" || !reportReturn) return;
    const section = document.getElementById(idPrefix + "-" + reportReturn.section);
    const citation = reportReturn.citation && section
      ? Array.from(section.querySelectorAll<HTMLButtonElement>("button[data-report-citation]"))
        .find(button => button.dataset.reportCitation === reportReturn.citation)
      : undefined;
    const disclosure = citation?.closest("details");
    if (disclosure) disclosure.open = true;
    const target = citation ?? section ?? document.getElementById(idPrefix + "-tab-report");
    target?.focus({ preventScroll: true });
    target?.scrollIntoView({ block: citation ? "center" : "start" });
    setReportReturn(null);
  }, [tab, reportReturn, idPrefix]);
  useEffect(() => {
    if (tab === "evidence" && strategyEvidenceId && strategy.data?.analysis) {
      const target = document.getElementById(idPrefix + "-strategy-" + strategyEvidenceId);
      target?.focus(); target?.scrollIntoView({ block: "start" }); setStrategyEvidenceId(null);
    }
  }, [tab, strategyEvidenceId, strategy.data, idPrefix]);
  const download = useReportDownload(value, enabled);
  const pendingRead = useRef<AbortController | null>(null);
  const [readingOriginal, setReadingOriginal] = useState(false);
  const [downloadKind, setDownloadKind] = useState<"pdf" | "json" | "markdown">("pdf");
  useEffect(() => {
    const cancel = () => {
      pendingRead.current?.abort(); pendingRead.current = null;
      setReadingOriginal(false); setFactId(null); setNote("");
    };
    const unregister = workflow.onInvalidation(cancel);
    if (!enabled) cancel();
    return () => { cancel(); unregister(); };
  }, [value, enabled, workflow]);
  const r = value.report, facts = new Map(r.structured_facts.map((f) => [f.fact_id, f]));
  const citedSections = new Set(strategy.data?.analysis?.findings
    .filter(row => row.finding.supports.length).map(row => row.finding.section));
  const citedBaseGaps = new Set(r.sections.filter(s => citedSections.has(s.section_id) && hasBaseObservationGap(s))
    .map(s => s.section_id));
  const readerSections: ReaderSection[] = [...r.sections];
  if (commercial.data?.commercial || commercial.busy || commercial.unconfirmed)
    readerSections.splice(2, 0, { section_id: "commercial_context", title: commercialTitle(strategyLanguage) });
  if (commercial.data?.commercial?.audience)
    readerSections.splice(3, 0, { section_id: "audience_context", title: audienceTitle(strategyLanguage) });
  const gapGroups = coverageGroups(value, readerSections, strategy.data?.analysis,
    !strategyEnabled || !!strategy.data && !strategy.busy && !strategy.unconfirmed &&
      !["reserved", "running", "uncertain"].includes(strategy.data.state));
  const subjectNames = Object.fromEntries(strategy.data?.analysis?.scope.subjects.map(row => [row.subject_id, row.title]) ?? []);
  const jump = (id: string) => {
    const target = document.getElementById(id);
    target?.focus({ preventScroll: true });
    (target?.closest("[data-coverage-group]") ?? target)?.scrollIntoView({
      block: "start", behavior: "instant",
    });
  };
  async function original(kind: "json" | "markdown" | "pdf") {
    if (!enabled || pendingRead.current || download.busy || !workflow.current() ||
      kind === "pdf" && (!pdfReady || strategyEnabled && (!strategy.data || strategy.busy || strategy.unconfirmed ||
        !commercial.data || commercial.busy || commercial.unconfirmed))) return;
    const controller = new AbortController();
    pendingRead.current = controller; setDownloadKind(kind); setReadingOriginal(true); setNote("");
    const current = () => pendingRead.current === controller && !controller.signal.aborted && workflow.inFlight();
    try {
      let detail = saved;
      if (!detail && capture?.kind === "protected" && capture.value.status === "saved") {
        const reply = await workflow.readReport(capture.value.report_id, controller.signal);
        if (!current()) return;
        if (reply.data?.kind === "protected" && same(reply.data.value.json_export, originalValue)) detail = reply.data.value;
      }
      if (!current()) return;
      if (!detail) { setNote("Saved originals are unavailable. Open the saved report and try again."); return; }
      const filename = kind === "pdf" ? pdfDownloadName(r.research_object.title, r.generated_at,
        originalPdf ? "original" : value.reader_language ?? value.presentation?.language ?? "en") : r.report_id + (kind === "json" ? ".json" : ".md");
      await download.start(kind, filename, "", detail, kind === "pdf" ? pdfSelection : undefined,
        kind === "pdf" && strategy.data ? strategy.data.analysis?.analysis_sha256 ?? null : undefined,
        kind === "pdf" && news.data ? news.data.news?.saved_sha256 ?? null : undefined,
        kind === "pdf" && commercial.data ? commercialSelection(commercial.data.commercial) : undefined);
    } catch { if (current()) setNote("The original could not be confirmed. No download started."); }
    finally {
      if (pendingRead.current === controller) { pendingRead.current = null; setReadingOriginal(false); }
    }
  }
  const sectionTitle = (title: string) => value.presentation || value.reader_language ? t(title) : title;
  const criticProjection = value.critic_evidence?.projection;
  const criticMetrics = [criticProjection?.top_critic_average, criticProjection?.all_numeric_review_average,
    criticProjection?.critics_recommend_percent].filter((metric): metric is string => typeof metric === "string");
  const readingNotes = [...analysisReadingNotes(strategy.unconfirmed ? null : strategy.data?.analysis, strategyLanguage),
    ...translationReadingNotes(value, strategyLanguage)];
  const downloadStatus = (readingOriginal || download.busy || note || download.note) && <ActivityStatus compact busy={readingOriginal || download.busy}>
    <UiText text={note || download.note || "Verifying saved original…"} />{!note && <RequestReference id={download.requestId} />}
  </ActivityStatus>;
  const pdfDisabled = !enabled || !pdfReady || !download.protectedMode || readingOriginal || download.busy ||
    strategyEnabled && (!strategy.data || strategy.busy || strategy.unconfirmed ||
      !commercial.data || commercial.busy || commercial.unconfirmed);
  return <Card component="section" className={styles.result} aria-labelledby={idPrefix + "-heading"} lang={value.reader_language ?? value.presentation?.language}>
    <ReportHeader value={value} saved={!!saved} headingId={idPrefix + "-heading"} enabled={enabled} sectionCount={readerSections.length}
      reportId={artworkReportId} onSavedArtworkRead={onSavedArtworkRead}>
      <div className={styles.actions}><Button id={idPrefix + "-pdf"} variant="contained" disabled={pdfDisabled}
        onClick={() => void original("pdf")}><Download aria-hidden="true" /><UiText text={originalPdf ? "Download original PDF" : " Download PDF"} /></Button></div>
      {downloadKind === "pdf" && downloadStatus}
      <p className="gml-report-download-note gml-report-note"><UiText text={"A complete branded edition with sources and limitations. Exporting adds no model research and does not refresh facts. A downloaded file remains on your device after logout."} /></p>
      {capture?.kind === "protected" && capture.value.status === "saved" && <p><UiText text={"Saved to your history."} /></p>}
      {!download.protectedMode && <p><UiText text={"PDF export is available when you reopen a confirmed saved joint report in your account."} /></p>}
      {!pdfReady && <p><UiText text="PDF export for this language becomes available after its saved version is confirmed. The original report remains readable below." /></p>}
      <SavedStrategyReadError state={strategy} language={strategyLanguage} enabled={strategyEnabled}
        area="export" recoveryFocusId={idPrefix + "-pdf"} recoveryReady={!pdfDisabled} />
      {strategyEnabled && (commercial.busy || commercial.unconfirmed) && <p className="gml-report-note">
        {strategyText(strategyLanguage, "PDF export is waiting for the saved commercial material to be confirmed. The report remains readable; check the scale and play investment section below.",
          "PDF 导出需先确认已保存的商业资料。报告仍可阅读，请查看下方规模与游玩投入章节。",
          "PDF 匯出需先確認已儲存的商業資料。報告仍可閱讀，請查看下方規模與遊玩投入章節。")}</p>}
    </ReportHeader>
    {before}
    {routed && <ReportEvidenceRoute reportId={r.report_id} enabled={strategyEnabled}
      view={tab} select={setTab} tabId={idPrefix + "-tab-evidence"} />}
    {routed && <>
      <ComparedEventRoute reportId={r.report_id} enabled={strategyEnabled} data={news.data}
        view={tab} select={setTab} prefix={idPrefix} language={strategyLanguage} />
      <ComparedPriceRoute reportId={r.report_id} data={strategy.data} confirmed={strategyEnabled && !strategy.busy && !strategy.unconfirmed}
        view={tab} select={setTab} prefix={idPrefix} language={strategyLanguage} />
    </>}
    {translationNotice}
    {!translationNotice && value.descriptor.report_language && !value.presentation && <p className="gml-status-banner">
      <UiText text={"Translation is not available yet. Showing the saved original text. Reopening this report does not start another model request."} />
    </p>}
    {value.presentation && <p className="gml-status-banner gml-report-note">
      <UiText text={"Report language: {language}. Saved AI translations retain their original text and citations. Reopening or changing the interface language does not translate again."}
        values={{ language: REPORT_LANGUAGE_NAMES[value.presentation.language] }} />
    </p>}
    <ReadingNotes notes={readingNotes} language={strategyLanguage}
      saved={!!saved || capture?.kind === "protected" && capture.value.status === "saved"} />
    {value.descriptor.steam_supplement && <p className="gml-report-note"><UiText text={"Browser supplement received: "} /><ReportTime value={value.descriptor.steam_supplement.received_at} /><UiText text={". Input scope: a new report root with a user-supplied Steam store page."} />{value.descriptor.steam_supplement.previous_report_id &&
        " Previous report retained: " + value.descriptor.steam_supplement.previous_report_id + "."}
      {" "}<UiText text={"This is not a same-scope regeneration."} /></p>}
    <JointCoverage outcomes={value.outcomes} />
    <details className="gml-report-originals"><summary><UiText text={"Advanced downloads · Canonical originals"} /></summary><div className={styles.actions}>
      <Button disabled={!enabled || readingOriginal || download.busy} onClick={() => void original("markdown")}><UiText text={"Download original Markdown"} /></Button>
      <Button disabled={!enabled || readingOriginal || download.busy} onClick={() => void original("json")}><UiText text={"Download original JSON"} /></Button>
    </div></details>
    {downloadKind !== "pdf" && downloadStatus}
    <UiElement as={"div"} textProps={["aria-label"]} role="tablist" aria-label="Joint report views" className="gml-report-tabs">
      {["report", "evidence", "markdown", "json"].map((name, i, all) => <button key={name}
        type="button" role="tab" id={idPrefix + "-tab-" + name} aria-selected={tab === name}
        aria-controls={idPrefix + "-panel"} tabIndex={tab === name ? 0 : -1}
        onClick={() => setTab(name)} onKeyDown={(event) => {
          const next = event.key === "ArrowRight" ? (i + 1) % 4 : event.key === "ArrowLeft" ? (i + 3) % 4 :
            event.key === "Home" ? 0 : event.key === "End" ? 3 : null;
          if (next !== null) { event.preventDefault(); setTab(all[next]); document.getElementById(idPrefix + "-tab-" + all[next])?.focus(); }
        }}><UiText text={name[0].toUpperCase() + name.slice(1)} /></button>)}
    </UiElement>
    <div role="tabpanel" id={idPrefix + "-panel"} aria-labelledby={idPrefix + "-tab-" + tab}>
      {(tab === "report" || tab === "evidence") && <>
        <SavedStrategyReadError state={strategy} language={strategyLanguage} enabled={strategyEnabled}
          area={tab} recoveryFocusId={idPrefix + "-tab-" + tab} />
        {!strategy.unconfirmed && <SavedStrategyAvailability data={strategy.data} language={strategyLanguage} evidence={tab === "evidence"} />}
      </>}
      {tab === "report" && <div className="gml-report-reading">
        <UiElement as={"nav"} textProps={["aria-label"]} aria-label="Joint report contents" className="gml-report-toc"><h3>{strategyText(strategyLanguage, `Contents · ${readerSections.length} sections`, `目录 · ${readerSections.length} 个章节`, `目錄 · ${readerSections.length} 個章節`)}</h3>
          <ol>{readerSections.map((s) => <li key={s.section_id}>
            <a href={"#" + idPrefix + "-" + s.section_id} onClick={(event) => {
              event.preventDefault(); jump(idPrefix + "-" + s.section_id);
            }}>{sectionTitle(s.title)}</a> <span>{s.section_id === "commercial_context" ?
              strategyText(strategyLanguage, "Supplier estimates and coverage", "供应商估算与覆盖说明", "供應商估算與涵蓋說明") : s.section_id === "audience_context" ?
              strategyText(strategyLanguage, "Geography and listed support", "地域与已列出的语言支持", "地域與已列出的語言支援") : s.section_id === "recent_developments" && news.data?.news ?
              (news.data.news.events.length > 0 ? strategyText(strategyLanguage, "Timeline entries: ", "动态条目：", "動態條目：") + news.data.news.events.length :
                strategyText(strategyLanguage, "Saved coverage notes", "已保存覆盖说明", "已儲存涵蓋說明")) :
              s.section_id === "recent_developments" && hasBaseObservationGap(s) && !citedBaseGaps.has(s.section_id) &&
                !news.unconfirmed && !news.busy && news.data?.news === null ?
                strategyText(strategyLanguage, "No saved event review", "未保存动态审查结果", "未儲存動態審查結果") :
              citedBaseGaps.has(s.section_id) ? <UiText text="Analysis with cited sources" /> :
              <>{strategy.data?.analysis && strategyText(strategyLanguage, "Original evidence: ", "原始证据：", "原始證據：")}<UiText text={sectionStatus(s)} /></>}</span>
          </li>)}</ol>
        </UiElement>
        <div className="gml-report-body">{readerSections.map((s, index) => {
          const group = gapGroups.get(s.section_id);
          if (group) return group[0] === s ? <CoverageGroup key={s.section_id} sections={group}
            start={index} prefix={idPrefix} language={strategyLanguage} title={sectionTitle} /> : null;
          return <section key={s.section_id} className={styles.section}
          id={idPrefix + "-" + s.section_id} tabIndex={-1} aria-label={sectionTitle(s.title)}>
          <div className="gml-report-section-heading"><span aria-hidden="true">{String(index + 1).padStart(2, "0")}</span><h3>{sectionTitle(s.title)}</h3></div>
          {s.section_id === "commercial_context" ? <CommercialSection state={commercial} language={strategyLanguage}
            names={subjectNames} onInspect={id => { setTab("evidence"); setCommercialEvidenceId(id); }} /> :
            s.section_id === "audience_context" ? commercial.data?.commercial && <AudienceSection
              value={commercial.data.commercial} language={strategyLanguage} names={subjectNames}
              onInspect={id => { setAudienceReturn("audience_context"); setTab("evidence"); setAudienceEvidenceId(id); }}
              onCountry={id => { setTab("evidence"); setCommercialEvidenceId(id); }} /> : <>
          {strategy.data?.analysis && <StrategySection value={strategy.data.analysis} language={strategyLanguage}
            prefix={idPrefix} section={s.section_id} criticMetrics={criticMetrics} showReadingNotes={false}
            onNavigate={section => jump(idPrefix + "-" + section)}
            onInspect={id => { setTab("evidence"); setStrategyEvidenceId(id); }} />}
          {s.section_id === "core_experience_and_differentiation" && commercial.data?.commercial && <PlaySection
            value={commercial.data.commercial} language={strategyLanguage} names={subjectNames}
            onInspect={id => { setAudienceReturn("core_experience_and_differentiation"); setTab("evidence"); setAudienceEvidenceId(id); }} />}
          {s.section_id === "recent_developments" && <NewsSection language={strategyLanguage} state={news}
            prefix={idPrefix} subjects={Object.fromEntries(strategy.data?.analysis?.scope.subjects.map(row => [row.subject_id, row.title]) ?? [])}
            onInspect={(excerptId, eventId) => {
              if (newsRevision) setNewsVisit({ excerptId, eventId, revision: newsRevision });
              setTab("evidence");
            }} />}
          <NewsOriginalNotes hasNews={s.section_id === "recent_developments" && (!!news.data?.news ||
            (hasBaseObservationGap(s) && news.data?.news === null && !news.unconfirmed))} language={strategyLanguage}>
          <p className="gml-report-status">{citedBaseGaps.has(s.section_id) ? <UiText text="Analysis with cited sources" /> :
            <>{strategy.data?.analysis && strategyText(strategyLanguage, "Original evidence: ", "原始证据：", "原始證據：")}<UiText text={sectionStatus(s)} /></>}</p>
          <SectionNotes value={value} section={s} citedBaseGap={citedBaseGaps.has(s.section_id)} />
          {s.section_id === "professional_critic_evaluation" ? <JointCritic value={value} /> :
            s.section_id === "pricing_and_promotions" ? <><SteamPurchaseOptions value={value} onInspect={setFactId} /><JointPrices value={value} /></> :
            (() => {
              const observations = s.claim_ids.map((id) => { const claim = r.report_claims.find((c) => c.claim_id === id)!;
                return <div className="gml-report-claim" key={id}><p><UiText text={claim.classification.replaceAll("_", " ")} /></p><div><JointReaderClaim value={value} claim={claim} />{" "}<FactCitations facts={claim.fact_ids.map(fid => facts.get(fid)!)} onInspect={setFactId} /></div></div>;
              });
              const hasAnalysis = strategy.data?.analysis?.findings.some(row => row.finding.section === s.section_id ||
                s.section_id === "executive_summary" && strategy.data!.analysis!.executive_finding_ids.includes(row.finding.finding_id));
              return hasAnalysis && observations.length ? <details className={styles.observations}>
                <summary>{strategyText(strategyLanguage, "Source observations and excerpts", "来源观察与摘录", "來源觀察與摘錄")}</summary>
                {observations}</details> : observations;
            })()}
          {s.section_id === "evidence_and_limitations" && <p><UiText text={"Review the Evidence view for every retained fact, source and claim. Store text is marketing; player samples are bounded and not representative; critics and prices cannot establish sales or market success."} /></p>}
          {!!s.claim_ids.length && <details><summary><UiText text={"Section evidence"} /></summary>
            {s.claim_ids.map((id) => { const claim = r.report_claims.find((c) => c.claim_id === id)!;
              return <article key={id} className={styles.claim}><h4>{id} · <UiText text={claim.classification} /></h4>
                {claim.fact_ids.map((fid) => <p key={fid}>{jointFactText(facts.get(fid)!)} <FactCitations facts={[facts.get(fid)!]} onInspect={setFactId} /></p>)}
              </article>; })}
          </details>}
          </NewsOriginalNotes>
          {(s.section_id === "product_positioning" || s.section_id === "core_experience_and_differentiation") &&
            <PrivateGameVisual key={`${artworkKey}:${s.section_id}`} title={r.research_object.title}
              reportId={artworkReportId} version={r.generated_at}
              enabled={enabled && artworkRead?.key === artworkKey && artworkRead.ready}
              readRevision={artworkRead?.key === artworkKey ? artworkRead.revision : 0}
              section={s.section_id === "product_positioning" ? "positioning" : "experience"} />}
          </>}
        </section>; })}</div>
      </div>}
      {tab === "evidence" && <>
        {commercial.data?.commercial && <>
          <CommercialEvidenceSection value={commercial.data.commercial} language={strategyLanguage}
            names={subjectNames} prefix={idPrefix} onReturn={returnToReport} />
          <AudienceEvidenceSection value={commercial.data.commercial} language={strategyLanguage}
            names={subjectNames} prefix={idPrefix}
            returnLabel={audienceReturn === "core_experience_and_differentiation" ?
              strategyText(strategyLanguage, "Return to ", "返回", "返回") + playTitle(strategyLanguage) : undefined}
            onReturn={() => returnToReport(audienceReturn)} />
        </>}
        {news.data?.news && <NewsEvidenceSection value={news.data.news} language={strategyLanguage} prefix={idPrefix}
          onReturn={excerptId => {
              if (newsVisit?.excerptId === excerptId && newsVisit.revision === newsRevision) {
                returnToReport("news-event-" + newsVisit.eventId, excerptId);
              } else {
                returnToReport("recent_developments");
              }
            }} />}
        {strategy.data?.analysis && <StrategyEvidence value={strategy.data.analysis} language={strategyLanguage} prefix={idPrefix}
          onNavigate={returnToReport} />}
        <details className="gml-report-originals">
        <summary><UiText text={"Saved limitations and next checks"} /></summary>
        <p><UiText text={"These notes are part of the saved report. They do not add game facts or change coverage."} /></p>
        {r.sections.filter((s) => s.limitation).map((s) => <section key={s.section_id}
          className={styles.section} aria-label={t("Saved note: {value1}", { value1: sectionTitle(s.title) })}>
          <h4>{sectionTitle(s.title)}</h4><p><UiText text={sectionStatus(s)} /></p><p>{s.limitation}</p>
        </section>)}
        </details>
        <h3><UiText text={"Source → Fact → Claim"} /></h3>
        <EvidenceExplorer value={value} onInspect={setFactId} />
      </>}
      {tab === "markdown" && <pre>{value.markdown}</pre>}
      {tab === "json" && <pre>{JSON.stringify(value, null, 2)}</pre>}
    </div>
    <EvidenceDrawer value={value} factId={factId} onClose={() => setFactId(null)} enabled={enabled} idPrefix={idPrefix} />
  </Card>;
}
