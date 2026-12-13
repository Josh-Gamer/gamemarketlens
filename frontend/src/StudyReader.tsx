import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";
import type { StudyReadingExpiry } from "./bffTransport";
import type { AccountSession } from "./accountSession";
import { envelopeGuard, HISTORY_ERRORS } from "./bffWire";
import Button from "./components/ui/button";
import { Card } from "./components/ui/surface";
import { UiLanguageScope, UiText, useWebsiteLanguage } from "./i18n/InterfaceLanguage";
import { REPORT_LANGUAGE_NAMES, type ReportLanguage } from "./reportLanguage";
import { isReportLanguage, STUDY_PDF_ONLY, STUDY_REDELIVERY_DIGEST, type ControlledDelivery, type PairDelivery, type StudyArm } from "./reportLanguageSelection";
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

export function ControlledReader({ account, registration, expected, subjects }: {
  account: AccountSession; registration: string; expected: string; subjects: number;
}) {
  const language = useWebsiteLanguage();
  const t = copy[language];
  const subject = { en: "Study sample", "zh-CN": "实验样本", "zh-TW": "實驗樣本" }[language];
  const [lane, setLane] = useState("1");
  const [arm, setArm] = useState<StudyArm>("baseline");
  const [locale, setLocale] = useState<ReportLanguage>(language);
  const [selected, setSelected] = useState<ControlledDelivery>();
  return <section className={styles.result} aria-label={t.title}>
    <h3>{t.title}</h3>
    <div className={styles.actions}>
      <label>{subject} <select value={lane} onChange={e => {
        setSelected(undefined);
        setLane(e.target.value);
      }}>{Array.from({ length: subjects }, (_, i) => <option key={i} value={i + 1}>{i + 1}</option>)}</select></label>
      <label>{t.version} <select value={arm} onChange={e => {
        setSelected(undefined);
        setArm(e.target.value === "candidate" ? "candidate" : "baseline");
      }}><option value="baseline">{t.baseline}</option><option value="candidate">{t.candidate}</option></select></label>
      <label>{t.language} <select value={locale} onChange={e => {
        setSelected(undefined);
        if (isReportLanguage(e.target.value)) setLocale(e.target.value);
      }}>{Object.entries(REPORT_LANGUAGE_NAMES).map(([k, name]) => <option key={k} value={k} lang={k}>{name}</option>)}</select></label>
      {!selected && <Button onClick={() => setSelected({
        experiment: "controlled-pair-v1", registration, expected, lane
      })}>{t.open}</Button>}
    </div>
    {selected && <UiLanguageScope language={locale}><ReadEdition key={lane + arm + locale}
      account={account} language={locale} arm={arm} controlled={selected} /></UiLanguageScope>}
  </section>;
}

const redeliveryCopy = {
  en: { title: "Simplified Chinese five-stage PDF", open: "Open for download", preparing: "Downloading the PDF. Keep this page open.",
    failed: "The file could not be delivered.", requested: "Download requested. Check your browser’s downloads to confirm it was saved." },
  "zh-CN": { title: "简体中文五阶段 PDF", open: "打开并准备下载", preparing: "正在下载 PDF，请保持本页打开。",
    failed: "本次未能交付文件。", requested: "已请求下载，请在浏览器下载列表中确认文件已保存。" },
  "zh-TW": { title: "簡體中文五階段 PDF", open: "開啟並準備下載", preparing: "正在下載 PDF，請保持本頁開啟。",
    failed: "這次未能交付檔案。", requested: "已請求下載，請在瀏覽器下載清單中確認檔案已儲存。" },
} as const;

export function StudyPdfOnly() {
  const language = useWebsiteLanguage(), t = redeliveryCopy[language];
  const download = useReportDownload(STUDY_PDF_ONLY);
  const [status, setStatus] = useState<"ready" | "preparing" | "requested" | "failed">("ready");
  const sent = useRef(false);
  return <section aria-labelledby="study-pdf-only-title">
    <h3 id="study-pdf-only-title">{t.title}</h3>
    <Button disabled={status !== "ready"} onClick={async () => {
      if (sent.current) return;
      sent.current = true;
      setStatus("preparing");
      const requested = await download.start("pdf", "GameMarketLens-zh-CN.pdf", "", undefined, STUDY_PDF_ONLY);
      setStatus(requested ? "requested" : "failed");
    }}>{copy[language].pdf}</Button>
    {status !== "ready" && <p role="status">{t[status]}</p>}
  </section>;
}

export function StudyRedelivery({ account }: { account: AccountSession }) {
  const t = redeliveryCopy[useWebsiteLanguage()];
  const [opened, setOpened] = useState(false);
  return <section aria-label={t.title}>
    <h3>{t.title}</h3>
    {!opened && <Button onClick={() => setOpened(true)}>{t.open}</Button>}
    <UiLanguageScope language="zh-CN">
      <ReadEdition account={account} language="zh-CN" arm="baseline" redelivery active={opened} />
    </UiLanguageScope>
  </section>;
}

const previousPairs = [
  { ordinal: "111", revised: "119", title: "Factorio", language: "en", report: "report-463fab0a2339" },
  { ordinal: "112", revised: "120", title: "Factorio", language: "zh-CN", report: "report-463fab0a2339" },
  { ordinal: "113", revised: "121", title: "Factorio", language: "zh-TW", report: "report-463fab0a2339" },
  { ordinal: "114", revised: "122", title: "OpenTTD", language: "zh-TW", report: "report-cb609f31f15f" },
] as const;
const firstEditionPairs = [
  { ordinal: "130", title: "OpenTTD", language: "en", report: "report-cb609f31f15f" },
  { ordinal: "131", title: "OpenTTD", language: "zh-CN", report: "report-cb609f31f15f" },
  { ordinal: "132", title: "OpenTTD", language: "zh-TW", report: "report-cb609f31f15f" },
  { ordinal: "136", title: "Factorio", language: "en", report: "report-463fab0a2339" },
  { ordinal: "137", title: "Factorio", language: "zh-CN", report: "report-463fab0a2339" },
  { ordinal: "138", title: "Factorio", language: "zh-TW", report: "report-463fab0a2339" },
  { ordinal: "142", title: "Stardew Valley", language: "en", report: "report-1416c415a7e5" },
  { ordinal: "143", title: "Stardew Valley", language: "zh-CN", report: "report-1416c415a7e5" },
  { ordinal: "144", title: "Stardew Valley", language: "zh-TW", report: "report-1416c415a7e5" },
  { ordinal: "198", title: "A Short Hike", language: "en", report: "report-257baab15975" },
  { ordinal: "199", title: "A Short Hike", language: "zh-CN", report: "report-257baab15975" },
  { ordinal: "200", title: "A Short Hike", language: "zh-TW", report: "report-257baab15975" },
  { ordinal: "206", title: "Cities: Skylines II", language: "en", report: "report-dc0326dd4fd6" },
  { ordinal: "207", title: "Cities: Skylines II", language: "zh-CN", report: "report-dc0326dd4fd6" },
  { ordinal: "208", title: "Cities: Skylines II", language: "zh-TW", report: "report-dc0326dd4fd6" },
  { ordinal: "265", title: "Baba Is You", language: "en", report: "report-d0beb2198c0d" },
  { ordinal: "266", title: "Baba Is You", language: "zh-CN", report: "report-d0beb2198c0d" },
  { ordinal: "267", title: "Baba Is You", language: "zh-TW", report: "report-d0beb2198c0d" },
  { ordinal: "277", title: "Frostpunk 2", language: "en", report: "report-ed90aecc3bbf" },
  { ordinal: "278", title: "Frostpunk 2", language: "zh-CN", report: "report-ed90aecc3bbf" },
  { ordinal: "279", title: "Frostpunk 2", language: "zh-TW", report: "report-ed90aecc3bbf" },
] as const;

const remainingEditions = [
  { ordinal: "160", title: "Factorio", language: "en", report: "report-463fab0a2339" },
  { ordinal: "161", title: "Factorio", language: "zh-CN", report: "report-463fab0a2339" },
  { ordinal: "162", title: "Factorio", language: "zh-TW", report: "report-463fab0a2339" },
  { ordinal: "166", title: "Stardew Valley", language: "en", report: "report-1416c415a7e5" },
  { ordinal: "167", title: "Stardew Valley", language: "zh-CN", report: "report-1416c415a7e5" },
  { ordinal: "168", title: "Stardew Valley", language: "zh-TW", report: "report-1416c415a7e5" },
  { ordinal: "173", title: "Stardew Valley · Revised passages", language: "en", report: "report-1416c415a7e5" },
  { ordinal: "174", title: "Stardew Valley · 修订段落", language: "zh-CN", report: "report-1416c415a7e5" },
  { ordinal: "175", title: "Stardew Valley · 修訂段落", language: "zh-TW", report: "report-1416c415a7e5" },
  { ordinal: "212", title: "A Short Hike · 修訂段落", language: "zh-TW", report: "report-257baab15975" },
  { ordinal: "214", title: "Cities: Skylines II · Revised passages", language: "en", report: "report-dc0326dd4fd6" },
  { ordinal: "216", title: "Cities: Skylines II · 修订段落", language: "zh-CN", report: "report-dc0326dd4fd6" },
  { ordinal: "218", title: "Cities: Skylines II · 修訂段落", language: "zh-TW", report: "report-dc0326dd4fd6" },
  { ordinal: "224", title: "A Short Hike · 同類遊戲比較", language: "zh-TW", report: "report-257baab15975" },
  { ordinal: "226", title: "Cities: Skylines II · Player perspective", language: "en", report: "report-dc0326dd4fd6" },
  { ordinal: "229", title: "A Short Hike", language: "en", report: "report-257baab15975" },
  { ordinal: "230", title: "A Short Hike", language: "zh-CN", report: "report-257baab15975" },
  { ordinal: "231", title: "A Short Hike", language: "zh-TW", report: "report-257baab15975" },
  { ordinal: "255", title: "A Short Hike · 修訂版同類遊戲比較 (255)", language: "zh-TW", report: "report-257baab15975" },
  { ordinal: "256", title: "A Short Hike · 修订版价格与同类游戏比较 (256)", language: "zh-CN", report: "report-257baab15975" },
  { ordinal: "258", title: "A Short Hike · 修訂版同類遊戲比較 (258)", language: "zh-TW", report: "report-257baab15975" },
  { ordinal: "259", title: "A Short Hike · 修订版价格与同类游戏比较 (259)", language: "zh-CN", report: "report-257baab15975" },
  { ordinal: "252", title: "A Short Hike · 修訂版同類遊戲比較 (252)", language: "zh-TW", report: "report-257baab15975" },
  { ordinal: "253", title: "A Short Hike · 修订版价格与同类游戏比较 (253)", language: "zh-CN", report: "report-257baab15975" },
  { ordinal: "249", title: "A Short Hike · 修訂版同類遊戲比較", language: "zh-TW", report: "report-257baab15975" },
  { ordinal: "250", title: "A Short Hike · 修订版价格与同类游戏比较", language: "zh-CN", report: "report-257baab15975" },
  { ordinal: "238", title: "Cities: Skylines II", language: "en", report: "report-dc0326dd4fd6" },
  { ordinal: "239", title: "Cities: Skylines II", language: "zh-CN", report: "report-dc0326dd4fd6" },
  { ordinal: "240", title: "Cities: Skylines II", language: "zh-TW", report: "report-dc0326dd4fd6" },
] as const;

const attributionPairs = [
  { ordinal: "148", title: "OpenTTD", language: "en", report: "report-cb609f31f15f" },
  { ordinal: "149", title: "OpenTTD", language: "zh-CN", report: "report-cb609f31f15f" },
  { ordinal: "150", title: "OpenTTD", language: "zh-TW", report: "report-cb609f31f15f" },
  { ordinal: "154", title: "OpenTTD · 存檔回饋", language: "zh-TW", report: "report-cb609f31f15f" },
] as const;
export const wordingLabel = {
  en: "Approved wording (one correction per line)",
  "zh-CN": "已批准的修订措辞（每行一处）",
  "zh-TW": "已核准的修訂措辭（每行一處）",
};
type Selected = PairDelivery & { report: string };

export function ScopedStudyReader({ account, candidateOnly = false, firstEditions = false, attribution = false, remainingEditionsOnly = false }: {
  account: AccountSession; candidateOnly?: boolean; firstEditions?: boolean; attribution?: boolean; remainingEditionsOnly?: boolean;
}) {
  const pairs = remainingEditionsOnly ? remainingEditions : attribution ? attributionPairs : firstEditions ? firstEditionPairs : previousPairs;
  const language = useWebsiteLanguage();
  const t = copy[language];
  const [wording, setWording] = useState("");
  const [index, setIndex] = useState(0);
  const [arm, setArm] = useState<StudyArm>(candidateOnly ? "candidate" : "baseline");
  const [selected, setSelected] = useState<Selected>();
  const tickets = useRef(new Map<string, string>());
  const pair = pairs[index];
  const ordinal = candidateOnly && "revised" in pair ? pair.revised : pair.ordinal;
  function open() {
    const key = ordinal + arm;
    const confirmation = tickets.current.get(key) ?? crypto.randomUUID();
    tickets.current.set(key, confirmation);
    setSelected({ ordinal, confirmation, report: pair.report, ...(attribution && { wording }) });
  }
  return <section aria-label={t.title}><h3>{t.title}</h3>
    <label>{t.language} <select value={index} onChange={e => {
      setSelected(undefined); setWording(""); setIndex(Number(e.target.value));
    }}>{pairs.map((p, i) => <option key={p.ordinal} value={i}>{p.title} · {REPORT_LANGUAGE_NAMES[p.language]}</option>)}</select></label>
    <label>{t.version} <select value={arm} disabled={candidateOnly} onChange={e => {
      setSelected(undefined); setArm(e.target.value === "candidate" ? "candidate" : "baseline");
    }}>{!candidateOnly && <option value="baseline">{t.baseline}</option>}<option value="candidate">{t.candidate}</option></select></label>
    {attribution && !selected && <label>{wordingLabel[language]} <textarea autoComplete="off" spellCheck={false} maxLength={512} value={wording} onChange={e => setWording(e.target.value)} /></label>}
    {!selected && <Button disabled={attribution && !wording.trim()} onClick={open}>{t.open}</Button>}
    {selected && <UiLanguageScope language={pair.language}><ReadEdition key={pair.ordinal + arm}
      account={account} language={pair.language} arm={arm} pair={selected} /></UiLanguageScope>}
  </section>;
}

function ReadEdition({ account, language, arm, pair, controlled, redelivery = false, active = true }: {
  account: AccountSession; language: ReportLanguage; arm: StudyArm; pair?: Selected; controlled?: ControlledDelivery;
  redelivery?: boolean; active?: boolean;
}) {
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
    if (!active) return;
    const controller = new AbortController();
    const unregister = account.cleanupOnInvalidation(() => { controller.abort(); setReading(undefined); });
    async function load() {
      setReading(undefined);
      try {
        const permit = account.lease();
        const reply = await account.transport.request("studyReading",
          envelopeGuard(studyReadingGuard(arm, language), HISTORY_ERRORS), permit,
          { body: { view: "reading", arm, language, ...controlled, ...(redelivery ? { redelivery: true } : {}),
            ...(pair && { ordinal: pair.ordinal, confirmation: pair.confirmation, ...(pair.wording && { wording: pair.wording }) }) }, signal: controller.signal });
        if (controller.signal.aborted || !permit.current()) return;
        account.observeFailure(reply, permit);
        if (permit.current()) {
          if (!reply.ok || !reply.readingExpiry || (pair && reply.data.report_id !== pair.report) ||
            (redelivery && reply.data.edition_sha256 !== STUDY_REDELIVERY_DIGEST)) setReading(null);
          else setReading(remaining(reply.readingExpiry) > 0 ? { body: reply.data, expiry: reply.readingExpiry } : "expired");
        }
      } catch { if (!controller.signal.aborted) setReading(null); }
    }
    void load();
    return () => { controller.abort(); unregister(); };
  }, [account, language, arm, pair, controlled, attempt, active, redelivery]);
  if (!active) return null;
  if (reading === "expired" || (reading && remaining(reading.expiry) <= 0)) {
    const text = { en: "The reading window has ended.", "zh-CN": "本次阅读时间已结束。", "zh-TW": "本次閱讀時間已結束。" };
    return <p lang={language} role="status" ref={expiredNotice} tabIndex={-1}>{text[language]}</p>;
  }
  if (!reading) return <div lang={language}>
    <p role="status">{reading === null ? t.unavailable : t.loading}</p>
    {reading === null && !redelivery && <Button onClick={() => setAttempt(i => i + 1)}>{t.retry}</Button>}</div>;
  return <Passages reading={reading.body} expiry={reading.expiry} redelivery={redelivery} pair={pair} controlled={controlled} />;
}

function remaining(expiry: StudyReadingExpiry) {
  return Math.min(expiry.utcMs - Date.now(), expiry.monotonicMs - performance.now());
}

function Passages({ reading, expiry, redelivery, pair, controlled }: {
  reading: StudyReading; expiry: StudyReadingExpiry; redelivery: boolean; pair?: PairDelivery; controlled?: ControlledDelivery;
}) {
  const single = redelivery || !!controlled;
  const { language, arm } = reading, t = copy[language];
  const siteLanguage = useWebsiteLanguage(), deliveryCopy = redeliveryCopy[siteLanguage];
  const [delivery, setDelivery] = useState<"ready" | "preparing" | "requested" | "failed">("ready");
  const sent = useRef(false);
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
    <Button disabled={download.busy || (single && delivery !== "ready")} onClick={async () => {
      if (single) {
        if (sent.current) return;
        sent.current = true;
        setDelivery("preparing");
      }
      const requested = await download.start("pdf", "GameMarketLens-" + reading.report_id + ".pdf", "", undefined,
        { study: arm, language, reportId: reading.report_id, digest: reading.edition_sha256, ...(redelivery ? { redelivery: true } : {}), ...(pair && { pair }), ...(controlled && { controlled }) });
      if (single) setDelivery(requested ? "requested" : "failed");
    }}>{t.pdf}</Button>
    {single && delivery !== "ready" && <p role="status" lang={siteLanguage}>{deliveryCopy[delivery]}</p>}
    {!single && download.note && <p role="status"><UiText text={download.note} /></p>}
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
