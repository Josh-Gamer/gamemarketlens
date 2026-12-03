import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";
import type { StudyReadingExpiry } from "./bffTransport";
import type { AccountSession } from "./accountSession";
import { envelopeGuard, HISTORY_ERRORS } from "./bffWire";
import Button from "./components/ui/button";
import { Card } from "./components/ui/surface";
import { UiLanguageScope, UiText, useWebsiteLanguage } from "./i18n/InterfaceLanguage";
import { REPORT_LANGUAGE_NAMES, type ReportLanguage } from "./reportLanguage";
import { isReportLanguage, type StudyArm } from "./reportLanguageSelection";
import { ReportTime } from "./presentation/ReportTime";
import { useReportDownload } from "./reportWorkflow";
import { type StudyReading, studyReadingGuard } from "./studyReading";
import styles from "./JointReportResult.module.css";

const copy = {
  en: { title: "Compare report editions", version: "Edition", baseline: "Five-stage report", candidate: "Six-stage report",
    language: "Report language", open: "Open edition", loading: "Opening this edition…", unavailable: "This edition could not be opened.",
    retry: "Try again", pdf: "Download this edition as PDF", opposing: "Counterevidence", source: "Source", retrieved: "Retrieved",
    back: "Return to passage", visit: "Open original source" },
  "zh-CN": { title: "对照报告版本", version: "版本", baseline: "五阶段报告", candidate: "六阶段报告",
    language: "报告语言", open: "打开版本", loading: "正在打开此版本…", unavailable: "暂时无法打开此版本。",
    retry: "重试", pdf: "下载此版本的 PDF", opposing: "相反证据", source: "来源", retrieved: "采集时间",
    back: "返回正文", visit: "打开原始来源" },
  "zh-TW": { title: "對照報告版本", version: "版本", baseline: "五階段報告", candidate: "六階段報告",
    language: "報告語言", open: "開啟版本", loading: "正在開啟此版本…", unavailable: "暫時無法開啟此版本。",
    retry: "重試", pdf: "下載此版本的 PDF", opposing: "相反證據", source: "來源", retrieved: "擷取時間",
    back: "返回正文", visit: "開啟原始來源" },
} as const;
export default function StudyReader({ account }: { account: AccountSession }) {
  const siteLanguage = useWebsiteLanguage(), t = copy[siteLanguage];
  const [language, setLanguage] = useState<ReportLanguage>(siteLanguage);
  const [arm, setArm] = useState<StudyArm>("candidate");
  const [opened, setOpened] = useState(false);
  return <section aria-label={t.title}>
    <h3>{t.title}</h3>
    <div className={styles.actions}>
      <label>{t.version} <select value={arm} onChange={e => {
        if (e.target.value === "baseline" || e.target.value === "candidate") setArm(e.target.value);
      }}><option value="baseline">{t.baseline}</option><option value="candidate">{t.candidate}</option></select></label>
      <label>{t.language} <select value={language} onChange={e => {
        if (isReportLanguage(e.target.value)) setLanguage(e.target.value);
      }}>{Object.entries(REPORT_LANGUAGE_NAMES).map(([k, name]) => <option key={k} value={k} lang={k}>{name}</option>)}</select></label>
      {!opened && <Button onClick={() => setOpened(true)}>{t.open}</Button>}
    </div>
    {opened && <UiLanguageScope language={language}><ReadEdition key={language + arm}
      account={account} language={language} arm={arm} /></UiLanguageScope>}
  </section>;
}

function ReadEdition({ account, language, arm }: { account: AccountSession; language: ReportLanguage; arm: StudyArm }) {
  const t = copy[language];
  const [reading, setReading] = useState<{ body: StudyReading; expiry: StudyReadingExpiry } | "expired" | null>();
  const expiredNotice = useRef<HTMLParagraphElement>(null);
  useLayoutEffect(() => {
    if (reading === "expired") { expiredNotice.current?.focus({ preventScroll: true }); return; }
    if (!reading) return;
    let timer: ReturnType<typeof setTimeout>;
    const schedule = () => {
      clearTimeout(timer);
      const left = remaining(reading.expiry);
      if (left <= 0) flushSync(() => setReading("expired"));
      else timer = setTimeout(schedule, Math.ceil(Math.min(left, 2_147_483_647)));
    };
    timer = setTimeout(schedule, Math.max(0, Math.ceil(remaining(reading.expiry))));
    window.addEventListener("pageshow", schedule);
    window.addEventListener("focus", schedule);
    document.addEventListener("visibilitychange", schedule);
    return () => {
      clearTimeout(timer);
      window.removeEventListener("pageshow", schedule);
      window.removeEventListener("focus", schedule);
      document.removeEventListener("visibilitychange", schedule);
    };
  }, [reading]);
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    const unregister = account.cleanupOnInvalidation(() => { controller.abort(); setReading(undefined); });
    async function load() {
      setReading(undefined);
      try {
        const permit = account.lease();
        const reply = await account.transport.request("studyReading",
          envelopeGuard(studyReadingGuard(arm, language), HISTORY_ERRORS), permit,
          { body: { view: "reading", arm, language }, signal: controller.signal });
        if (controller.signal.aborted || !permit.current()) return;
        account.observeFailure(reply, permit);
        if (permit.current()) setReading(reply.ok && reply.readingExpiry
          ? remaining(reply.readingExpiry) > 0 ? { body: reply.data, expiry: reply.readingExpiry } : "expired"
          : null);
      } catch { if (!controller.signal.aborted) setReading(null); }
    }
    void load();
    return () => { controller.abort(); unregister(); };
  }, [account, language, arm, attempt]);
  if (reading === "expired" || (reading && remaining(reading.expiry) <= 0)) {
    const text = { en: "The reading window has ended.", "zh-CN": "本次阅读时间已结束。", "zh-TW": "本次閱讀時間已結束。" };
    return <p lang={language} role="status" ref={expiredNotice} tabIndex={-1}>{text[language]}</p>;
  }
  if (!reading) return <div lang={language}>
    <p role="status">{reading === null ? t.unavailable : t.loading}</p>
    {reading === null && <Button onClick={() => setAttempt(i => i + 1)}>{t.retry}</Button>}</div>;
  return <Passages reading={reading.body} expiry={reading.expiry} />;
}

function remaining(expiry: StudyReadingExpiry) {
  return Math.min(expiry.utcMs - Date.now(), expiry.monotonicMs - performance.now());
}

function Passages({ reading, expiry }: { reading: StudyReading; expiry: StudyReadingExpiry }) {
  const { language, arm } = reading, t = copy[language];
  const title = useRef<HTMLHeadingElement>(null), evidenceTitle = useRef<HTMLHeadingElement>(null);
  const [selection, setSelection] = useState<{ key: string; origin: HTMLButtonElement }>();
  const evidence = reading.evidence.find(s => s.key === selection?.key);
  const download = useReportDownload(reading, true, () => remaining(expiry) > 0);
  useEffect(() => { title.current?.focus({ preventScroll: true }); }, []);
  useEffect(() => { if (selection) evidenceTitle.current?.focus(); }, [selection]);
  function citations(keys: string[]) {
    return <span className="gml-citations">{keys.map(key => {
      const n = reading.evidence.findIndex(s => s.key === key) + 1;
      return <button key={key} type="button" aria-label={t.source + " " + n + " · " + reading.evidence[n - 1].source_name}
        onClick={event => setSelection({ key, origin: event.currentTarget })}>[{n}]</button>;
    })}</span>;
  }
  return <Card component="article" className={styles.result} lang={language} aria-labelledby="study-reading-title">
    <h2 ref={title} tabIndex={-1} id="study-reading-title">{reading.game_title} · {t[arm]}</h2>
    <Button disabled={download.busy} onClick={() => {
      void download.start("pdf", "GameMarketLens-" + reading.report_id + ".pdf", "", undefined,
        { study: arm, language, reportId: reading.report_id, digest: reading.edition_sha256 });
    }}>{t.pdf}</Button>
    {download.note && <p role="status"><UiText text={download.note} /></p>}
    {reading.sections.filter(s => s.paragraphs.length).map(section =>
      <section key={section.key} className={styles.section} data-study-section={section.key}>
        <h3>{section.title}</h3>{section.paragraphs.map(p => <article key={p.unit_id} data-study-paragraph={p.unit_id}>
          {p.credit && <p><strong>{p.credit}</strong></p>}
          <p>{p.text} {citations(p.supporting)}</p>
          {p.details.map(d => <p key={d.label}><strong>{d.label}</strong> {d.text}</p>)}
          {!!p.opposing.length && <p>{t.opposing} {citations(p.opposing)}</p>}
        </article>)}
      </section>)}
    {evidence && selection && <section className={styles.section} aria-labelledby="study-reading-evidence">
      <h3 id="study-reading-evidence" ref={evidenceTitle} tabIndex={-1}>{evidence.source_name}</h3>
      <p>{evidence.text}</p>
      {evidence.qualifications.map(q => <p key={q}>{q}</p>)}
      <p>{t.retrieved} <ReportTime value={evidence.retrieved_at} /></p>
      <p><code>{evidence.source_id}</code> · {evidence.locator && <><code>{evidence.locator}</code> · </>}<code>{evidence.key}</code></p>
      <div className={styles.actions}>{evidence.source_url && <a href={evidence.source_url} target="_blank" rel="noopener noreferrer">{t.visit}</a>}
        <Button onClick={() => { selection.origin.focus(); setSelection(undefined); }}>{t.back}</Button></div>
    </section>}
  </Card>;
}
