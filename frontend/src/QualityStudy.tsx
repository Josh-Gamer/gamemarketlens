import { useRef, useState, type FormEvent } from "react";
import type { AccountSession } from "./accountSession";
import { sealPublication } from "./sealPublication";
import { followupOutcome, pairedOutcome, type PairedStatus } from "./pairedStudyOutcome";
import { readQuotePassages, valleyQuoteOutcome, type QuoteStatus } from "./valleyQuoteOutcome";
import { envelopeGuard, HISTORY_ERRORS, keys, record, uuid } from "./bffWire";
import { useWebsiteLanguage } from "./i18n/InterfaceLanguage";
import StudyReader, { wordingLabel } from "./StudyReader";
import QuoteStudyResult from "./QuoteStudyResult";

const strategyStage = {
  en: ["Shared strategy draft", "Independent strategy review"],
  "zh-CN": ["共用战略草稿", "独立战略审查"],
  "zh-TW": ["共用策略草稿", "獨立策略審查"],
};

const cohortStage = {
  en: ["Content review", "Targeted revision", "Independent re-review", "English final", "Simplified Chinese final", "Traditional Chinese final"],
  "zh-CN": ["内容首审", "定向改写", "独立复审", "英文终审", "简体终审", "繁体终审"],
  "zh-TW": ["內容首審", "定向改寫", "獨立複審", "英文終審", "簡體終審", "繁體終審"],
} as const;

const copy = {
  en: {
    returnedTitle: "Stardew Valley translation follow-up", quotesTitle: "Stardew Valley player review check", passagesLabel: "Three saved reviews in English, Simplified Chinese and Traditional Chinese (JSON)", quotesPrepared: "Saved report, reviews and wording in all three languages verified.",
    quotesPreview: "Check the three reviews", followupTitle: "Report review follow-up", followupOrdinal: "Review stage", simplifiedPreview: "Verify four Simplified Chinese decisions", traditionalPreview: "Verify Traditional Chinese review input", repairPreview: "Verify four English decisions", preview: "Check original receipts", finalsPreview: "Verify Hollow Knight final review input", prepared: "Original receipts verified.",
    title: "Blinded review", pairedTitle: "Paired report trial", pairedOrdinal: "Stage (1–22)",
    ordinal: "Case (1–17)", proof: "Reservation confirmation",
    reserve: "Reserve or retrieve this case", send: "Submit confirmed case", busy: "Checking…",
    unavailable: "The outcome could not be confirmed. Check the ledger before continuing.",
    reserved: "Reserved. Independently verify the ledger before submitting.",
    bound: "The provider received this case. Retrieve it again to check for a result.",
    invalid: "Receipt settled. This stage did not produce a usable result.",
    settled: "Receipt settled",
    closed: "The study window has closed.",
    unresolved: "Dispatch, receipt or usage is unresolved. Check the ledger before continuing.",
  },
  "zh-CN": {
    returnedTitle: "《星露谷物语》评论译文补审", quotesTitle: "《星露谷物语》玩家评论复验", passagesLabel: "三条已存评论的英、简、繁表述（JSON）", quotesPrepared: "已核对原报告、三条评论及其三语表述。",
    quotesPreview: "核对三条评论", followupTitle: "报告内容补审", followupOrdinal: "补审阶段", simplifiedPreview: "核对简体四条补审输入", traditionalPreview: "核对繁体终审输入", repairPreview: "核对四条英文决定", preview: "核对原批次回执", finalsPreview: "核对《空洞骑士》终审输入", prepared: "已核对原批次回执。",
    title: "质量盲审", pairedTitle: "报告配对试验", pairedOrdinal: "阶段编号（1–22）",
    ordinal: "样本编号（1–17）", proof: "预留确认码",
    reserve: "预留或查询本样本", send: "提交已确认的样本", busy: "正在核对…",
    unavailable: "暂时无法确认结果。请核对账本后再继续。",
    reserved: "已预留。请独立核对账本，再提交此样本。",
    bound: "供应商已收到此样本。可再次查询结果。", settled: "回执已结算",
    invalid: "回执已结算。这个阶段没有可用结果。",
    closed: "试验窗口已关闭。", unresolved: "派发、回执或用量尚待核实。请先核对账本。",
  },
  "zh-TW": {
    returnedTitle: "《星露谷物語》評論譯文補審", quotesTitle: "《星露谷物語》玩家評論複驗", passagesLabel: "三條已存評論的英、簡、繁表述（JSON）", quotesPrepared: "已核對原報告、三條評論及其三語表述。",
    quotesPreview: "核對三條評論", followupTitle: "報告內容補審", followupOrdinal: "補審階段", simplifiedPreview: "核對簡體四條補審輸入", traditionalPreview: "核對繁體終審輸入", repairPreview: "核對四條英文決定", preview: "核對原批次回執", finalsPreview: "核對《空洞騎士》終審輸入", prepared: "已核對原批次回執。",
    title: "品質盲審", pairedTitle: "報告配對試驗", pairedOrdinal: "階段編號（1–22）",
    ordinal: "樣本編號（1–17）", proof: "預留確認碼",
    reserve: "預留或查詢本樣本", send: "提交已確認的樣本", busy: "正在核對…",
    unavailable: "暫時無法確認結果。請核對帳本後再繼續。",
    reserved: "已預留。請獨立核對帳本，再提交此樣本。",
    bound: "供應商已收到此樣本。可再次查詢結果。", settled: "回執已結算",
    invalid: "回執已結算。這個階段沒有可用結果。",
    closed: "試驗時段已結束。", unresolved: "派發、回執或用量尚待核實。請先核對帳本。",
  },
};

const publicationLabels = {
  en: { prepare: "Prepare reviewed edition", key: "Publisher public key", copy: "Copy encrypted edition", copied: "Encrypted edition copied." },
  "zh-CN": { prepare: "准备已审查版本", key: "发布端公钥", copy: "复制加密的审查稿", copied: "已复制加密的审查稿。" },
  "zh-TW": { prepare: "準備已審查版本", key: "發布端公鑰", copy: "複製加密的審查稿", copied: "已複製加密的審查稿。" }
};

type StudyStatus = "prepared" | "reserved" | "bound" | "settled" | "invalid" | "closed" | "unresolved";
interface Outcome { state: string; ordinal: number; operation: string }
const digest = (value: unknown) => typeof value === "string" && /^[0-9a-f]{64}$/.test(value);
function outcome(value: unknown): value is Outcome {
  if (!record(value) || !uuid(value.operation) || !Number.isInteger(value.ordinal) ||
      typeof value.ordinal !== "number" || value.ordinal < 1 || value.ordinal > 17) return false;
  const basic = ["ordinal", "operation", "state"];
  if (value.state === "settled") {
    return keys(value, [...basic, "provider_status", "review_status", "actual_nano_usd",
      "response_sha256", "edition_sha256", "decisions"]) && digest(value.response_sha256) &&
      digest(value.edition_sha256) && typeof value.actual_nano_usd === "number" &&
      Number.isSafeInteger(value.actual_nano_usd) && value.actual_nano_usd >= 0 &&
      value.actual_nano_usd <= 236_644_000 && typeof value.review_status === "string" &&
      /^(validated|edition_mismatch|decision_coverage|evidence_mismatch|absent_text|invalid_structure|unusable_output|failed|cancelled|incomplete)$/.test(value.review_status) &&
      ["completed", "failed", "cancelled", "incomplete"].includes(String(value.provider_status)) &&
      Array.isArray(value.decisions) && value.decisions.length <= 7 && value.decisions.every(row =>
        record(row) && (keys(row, ["unit_id", "action"]) || keys(row, ["unit_id", "action", "evidence_ids"])) &&
        typeof row.unit_id === "string" && row.unit_id.length <= 128 &&
        ["accept", "revise", "omit"].includes(String(row.action)) &&
        (!("evidence_ids" in row) || (Array.isArray(row.evidence_ids) && row.evidence_ids.length <= 7 &&
          row.evidence_ids.every(id => typeof id === "string" && id.length <= 128))));
  }
  if (value.state === "bound") return keys(value, [...basic, "provider_status"]) &&
    ["queued", "in_progress"].includes(String(value.provider_status));
  return keys(value, basic) && ["closed", "reserved", "already_invoked", "unknown_dispatch",
    "unattributed_response", "usage_unknown"].includes(String(value.state));
}

export default function QualityStudy({ account, paired = false, followup = false, valleyQuotes = false, returnedQuotes = false }: {
  account: AccountSession; paired?: boolean; followup?: boolean; valleyQuotes?: boolean; returnedQuotes?: boolean;
}) {
  const language = useWebsiteLanguage();
  const t = copy[language];
  const [ordinal, setOrdinal] = useState(followup || valleyQuotes ? "0" : "1");
  const [passageText, setPassageText] = useState("");
  const [verifiedPassages, setVerifiedPassages] = useState(false);
  const needsWording = followup && ((Number(ordinal) >= 148 && Number(ordinal) <= 155) || ordinal === "171" || ordinal === "172" || (Number(ordinal) >= 185 && Number(ordinal) <= 194));
  const [wording, setWording] = useState("");
  const transferPassages = valleyQuotes && !returnedQuotes;
  const passages = transferPassages ? readQuotePassages(passageText) : null;
  const [confirmation, setConfirmation] = useState("");
  const [state, setState] = useState<StudyStatus | "unavailable" | null>(null);
  const [result, setResult] = useState("");
  const [publication, setPublication] = useState<{ content: string; current: () => boolean }>();
  const [recipient, setRecipient] = useState("");
  const [copyNote, setCopyNote] = useState("");
  const [busy, setBusy] = useState(false);
  const locked = useRef(false);
  async function run(event: FormEvent, dispatch: boolean) {
    event.preventDefault();
    if (locked.current || (transferPassages && !passages) || (valleyQuotes && ordinal !== "0" && !verifiedPassages) ||
        (dispatch && (!uuid(confirmation) || state !== "reserved"))) return;
    locked.current = true;
    setBusy(true);
    setState(null);
    setResult("");
    setPublication(undefined);
    setCopyNote("");
    try {
      const permit = account.lease();
      const experiment = returnedQuotes ? "returned_quotes" : valleyQuotes ? "valley_quotes" : followup ? "followup" : paired ? "paired" : null;
      const body = { ordinal, ...(experiment ? { experiment } : {}), ...(passages ? { passages } : {}), ...(needsWording && { wording }),
        ...(dispatch ? { confirmation } : {}) };
      setConfirmation("");
      const guard = valleyQuotes ? valleyQuoteOutcome : followup ? followupOutcome : paired ? pairedOutcome : outcome;
      const endpoint = valleyQuotes ? "valleyQuoteStudy" : experiment ? "pairedStudy" : "qualityStudy";
      const reply = await account.transport.request(endpoint,
        envelopeGuard<Outcome | PairedStatus | QuoteStatus>(guard, HISTORY_ERRORS), permit, { body });
      if (!permit.current()) return;
      if (!reply.ok || reply.data.ordinal !== Number(ordinal) ||
          (valleyQuotes && reply.data.state === "preview" && (!("next_ordinal" in reply.data) ||
            reply.data.next_ordinal !== (returnedQuotes ? 106 : 100)))) {
        account.observeFailure(reply, permit);
        setState("unavailable");
        return;
      }
      const s = valleyQuotes && reply.data.state === "preview" ? "prepared" : reply.data.state;
      if (valleyQuotes && ordinal === "0" && s === "prepared") setVerifiedPassages(true);
      const invalid = experiment && s === "settled" && "verdict" in reply.data && reply.data.verdict === "invalid";
      const status = s === "prepared" || s === "reserved" || s === "bound" || s === "closed" || s === "settled" ? s : "unresolved";
      setState(invalid ? "invalid" : status);
      if (s === "settled" || s === "prepared") {
        const data = reply.data;
        // Keep study text in the session-bound reader.
        const summary = followup && Number(ordinal) >= 94 && Number(ordinal) <= 99 && "actual_nano_usd" in data
          ? { ordinal: data.ordinal, operation: data.operation, actual_nano_usd: data.actual_nano_usd,
            next_ordinal: "next_ordinal" in data ? data.next_ordinal : null } : data;
        if ("content" in data && typeof data.content === "string" && "content_sha256" in data) {
          const bytes = new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(data.content)));
          const hash = Array.from(bytes, b => b.toString(16).padStart(2, "0")).join("");
          if (!permit.current()) return;
          if (hash !== data.content_sha256) { setState("unavailable"); return; }
          const { content, ...metadata } = data;
          setPublication({ content, current: () => permit.current() });
          setResult(JSON.stringify(metadata, null, 2));
        } else setResult(JSON.stringify(summary, null, 2));
      }
    } catch {
      setState("unavailable");
    } finally {
      locked.current = false;
      setBusy(false);
    }
  }
  const previewLabel = returnedQuotes ? t.preview : t.quotesPreview;
  const stageIds = returnedQuotes ? [106, 107, 108, 110] : [100, 101, 102, 103, 104, 105];
  const title = returnedQuotes ? t.returnedTitle : valleyQuotes ? t.quotesTitle : followup ? t.followupTitle : paired ? t.pairedTitle : t.title;
  return <section aria-label={title}>
    <h2>{title}</h2>
    <form onSubmit={e => void run(e, false)}>
      {transferPassages && <label>{t.passagesLabel} <textarea value={passageText} maxLength={32_768} autoComplete="off"
        spellCheck={false} disabled={busy} onChange={e => {
          setPassageText(e.target.value); setVerifiedPassages(false); setOrdinal("0");
          setState(null); setResult(""); setConfirmation("");
        }} /></label>}
      <label>{followup || valleyQuotes ? t.followupOrdinal : paired ? t.pairedOrdinal : t.ordinal} <select value={ordinal} disabled={busy} onChange={e => {
        setOrdinal(e.target.value); setWording(""); setState(null); setResult(""); setConfirmation("");
        setPublication(undefined); setCopyNote("");
      }}>{valleyQuotes && <option value="0">{previewLabel}</option>}{valleyQuotes && stageIds.map(id =>
        <option key={id} value={id} disabled={!verifiedPassages}>{id} · {cohortStage[language][id - (returnedQuotes ? 105 : 100)]}</option>)}{followup && <option value="0">{t.preview}</option>}{followup && <option value="63">{t.finalsPreview}</option>}{followup && <option value="71">{t.simplifiedPreview}</option>}{followup && <option value="69">{t.traditionalPreview}</option>}{followup && <option value="67">{t.repairPreview}</option>}{Array.from({ length: valleyQuotes ? 0 : followup ? 62 : paired ? 22 : 17 }, (_, i) => <option key={i} value={i + 1}>{i + 1}</option>)}{followup && [64, 65, 66, 68, 70, 72].map(i => <option key={i} value={i}>{i}</option>)}
      {followup && ["Baba Is You", "Frostpunk 2"].map((game, i) => {
        const preview = i === 0 ? 261 : 286;
        return <optgroup key={game} label={game}>
          <option value={preview}>{preview} · {t.preview}</option>
          {Array.from({ length: 12 }, (_, step) => {
            const ordinal = 262 + 12 * i + step;
            const index = step < 6 ? step : 1 + step % 2;
            const locale = step < 6 ? "" : ["en", "zh-CN", "zh-TW"][Math.floor((step - 6) / 2)] + " · ";
            return <option key={ordinal} value={ordinal}>{ordinal} · {locale}{cohortStage[language][index]}</option>;
          })}
        </optgroup>;
      })}
      {followup && ["A Short Hike", "Cities: Skylines II"].map((game, i) => <optgroup key={game} label={game}>
        {i === 0 && <>
          <option value={260}>260 · zh-CN · {t.preview}</option>
          <option value={258}>258 · zh-CN · {cohortStage[language][1]}</option>
          <option value={259}>259 · zh-CN · {cohortStage[language][2]}</option>
          <option value={257}>257 · zh-CN · {t.preview}</option>
          <option value={255}>255 · zh-CN · {cohortStage[language][1]}</option>
          <option value={256}>256 · zh-CN · {cohortStage[language][2]}</option>
          <option value={254}>254 · zh-CN · {t.preview}</option>
          <option value={252}>252 · zh-CN · {cohortStage[language][1]}</option>
          <option value={253}>253 · zh-CN · {cohortStage[language][2]}</option>
          <option value={251}>251 · zh-CN · {t.preview}</option>
          <option value={249}>249 · zh-CN · {cohortStage[language][1]}</option>
          <option value={250}>250 · zh-CN · {cohortStage[language][2]}</option>
        </>}
        <option value={247 + i}>{247 + i} · {t.preview}</option>
        {Array.from({ length: 9 }, (_, j) => {
          const stage = 229 + 9 * i + j;
          const lang = ["en", "zh-CN", "zh-TW"][j < 3 ? j : Math.floor((j - 3) / 2)];
          const label = cohortStage[language][j < 3 ? j + 3 : j % 2 === 1 ? 1 : 2];
          return <option key={stage} value={stage}>{stage} · {lang} · {label}</option>;
        })}
        <option value={209 + i}>{209 + i} · {t.preview}</option>
        <option value={227 + i}>{227 + i} · {i === 0 ? "zh-TW" : "en"} · {t.preview}</option>
        <option value={223 + 2 * i}>{223 + 2 * i} · {i === 0 ? "zh-TW" : "en"} · {cohortStage[language][1]}</option>
        <option value={224 + 2 * i}>{224 + 2 * i} · {i === 0 ? "zh-TW" : "en"} · {cohortStage[language][2]}</option>
        {(i === 0 ? [0] : [1, 2, 3]).flatMap(group => {
          const stage = 211 + group * 2;
          const tag = ["zh-TW", "en", "zh-CN", "zh-TW"][group];
          return [
            <option key={219 + group} value={219 + group}>{219 + group} · {tag} · {t.preview}</option>,
            <option key={stage} value={stage}>{stage} · {tag} · {cohortStage[language][1]}</option>,
            <option key={stage + 1} value={stage + 1}>{stage + 1} · {tag} · {cohortStage[language][2]}</option>,
          ];
        })}
        {i === 1 && strategyStage[language].map((label, j) =>
          <option key={201 + j} value={201 + j}>{201 + j} · {label}</option>)}
        {cohortStage[language].map((label, step) => {
          const stage = (i === 0 ? 195 : 203) + step;
          return <option key={stage} value={stage}>{stage} · {label}</option>;
        })}
      </optgroup>)}{followup && ["OpenTTD", "Factorio", "Stardew Valley"].map((game, i) => <optgroup key={game} label={game}>
        <option value={91 + i}>{t.preview}</option>
        {Array.from({ length: 6 }, (_, step) => {
          const stage = 73 + i * 6 + step;
          return <option key={stage} value={stage}>{stage} · {cohortStage[language][step]}</option>;
        })}
        <option value={145 + i}>{145 + i} · {t.preview}</option>
        {cohortStage[language].map((label, step) => {
          const id = 127 + i * 6 + step;
          return <option value={id} key={id}>{id} · {label}</option>;
        })}
        {i > 0 && <>
          <option value={168 + i}>{168 + i} · {t.preview}</option>
          {cohortStage[language].map((label, step) => {
            const id = 157 + (i - 1) * 6 + step;
            return <option value={id} key={id}>{id} · {label}</option>;
          })}
        </>}
      </optgroup>)}{followup && ["en", "zh-CN", "zh-TW"].map((lang, i) => <optgroup key={176 + i} label={"Factorio · " + lang}>
        <option value={179 + i}>{179 + i} · {t.preview}</option>
        <option value={176 + i}>{176 + i} · {cohortStage[language][3 + i]}</option>
        <option value={182 + i}>{182 + i} · {publicationLabels[language].prepare}</option>
        {i > 0 && <>
          <option value={186 + i}>{186 + i} · {t.preview}</option>
          <option value={184 + i}>{184 + i} · {cohortStage[language][3 + i]}</option>
          <option value={188 + i}>{188 + i} · {publicationLabels[language].prepare}</option>
        </>}
      </optgroup>)}{followup && <optgroup label={`Stardew Valley · ${t.pairedTitle}`}>
        <option value="172">172 · {t.preview}</option>
        <option value="171">171 · {cohortStage[language][4]}</option>
        <option value="100">{t.preview}</option>
        {cohortStage[language].map((name, i) => <option key={name} value={94 + i}>{94 + i} · {name}</option>)}
      </optgroup>}{followup && ["Factorio", "Factorio", "Factorio", "OpenTTD"].map((game, i) => {
        const stage = cohortStage[language][3 + Math.min(i, 2)];
        return <optgroup key={111 + i} label={game + " · " + stage}>
          <option value={115 + i}>{115 + i} · {t.preview}</option>
          <option value={111 + i}>{111 + i} · {stage}</option>
          <option value={123 + i}>{123 + i} · {t.preview}</option>
          <option value={119 + i}>{119 + i} · {stage}</option>
        </optgroup>;
      })}{followup && ["en", "zh-CN", "zh-TW"].map((lang, i) => <optgroup key={148 + i} label={"OpenTTD · " + lang}>
        <option value={151 + i}>{151 + i} · {t.preview}</option><option value={148 + i}>{148 + i} · {cohortStage[language][3 + i]}</option>
      </optgroup>)}{followup && <optgroup label="OpenTTD · 存檔回饋">
        <option value="192">192 · {t.preview}</option><option value="191">191 · {cohortStage[language][5]}</option>
        <option value="194">194 · {t.preview}</option><option value="193">193 · {cohortStage[language][5]}</option>
        <option value="155">155 · {t.preview}</option><option value="154">154 · {cohortStage[language][5]}</option>
      </optgroup>}</select></label>
      {needsWording && <label>{wordingLabel[language]} <textarea autoComplete="off" spellCheck={false} maxLength={512} value={wording}
        disabled={busy || state === "reserved"} onChange={e => { setWording(e.target.value); setState(null); }} /></label>}
      <button type="submit" disabled={busy || (transferPassages && !passages) || (needsWording && !wording.trim())}>{valleyQuotes ? (ordinal === "0" ? previewLabel : t.reserve) : [182, 183, 184, 189, 190].includes(Number(ordinal)) ? publicationLabels[language].prepare : [91, 92, 93, 100, 115, 116, 117, 118, 123, 124, 125, 126, 145, 146, 147, 151, 152, 153, 155, 169, 170, 172, 179, 180, 181, 187, 188, 192, 194, 209, 210, 219, 220, 221, 222, 227, 228, 247, 248, 251, 254, 257, 260, 261, 286].includes(Number(ordinal)) ? t.preview : ordinal === "71" ? t.simplifiedPreview : ordinal === "69" ? t.traditionalPreview : ordinal === "67" ? t.repairPreview : ordinal === "63" ? t.finalsPreview : ordinal === "0" ? t.preview : t.reserve}</button>
      {state === "reserved" && <>
        <label>{t.proof} <input type="password" autoComplete="off" value={confirmation}
          maxLength={36} onChange={e => setConfirmation(e.target.value)} /></label>
        <button type="button" disabled={busy || !uuid(confirmation)} onClick={e => void run(e, true)}>{t.send}</button>
      </>}
    </form>
    <p role="status">{busy ? t.busy : transferPassages && state === "prepared" ? t.quotesPrepared : state ? t[state] : ""}</p>
    {publication && <><label>{publicationLabels[language].key} <input value={recipient} maxLength={392}
      spellCheck={false} autoComplete="off" onChange={e => setRecipient(e.target.value.trim())} /></label>
      <button type="button" disabled={recipient.length !== 392} onClick={async () => {
      if (!publication.current()) { setPublication(undefined); setCopyNote(t.unavailable); return; }
      try {
        const envelope = await sealPublication(publication.content, recipient);
        if (!publication.current()) { setPublication(undefined); setCopyNote(t.unavailable); return; }
        await navigator.clipboard.writeText(envelope);
        setCopyNote(publicationLabels[language].copied);
      }
      catch { setCopyNote(t.unavailable); }
    }}>{publicationLabels[language].copy}</button></>}
    {copyNote && <p role="status">{copyNote}</p>}
    {result && (valleyQuotes ? <QuoteStudyResult result={result} /> :
      <pre style={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere" }}>{result}</pre>)}
    {followup && Number(ordinal) >= 94 && Number(ordinal) <= 100 && <StudyReader account={account} />}
  </section>;
}
