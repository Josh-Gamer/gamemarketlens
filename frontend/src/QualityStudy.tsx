import { useRef, useState, type FormEvent } from "react";
import type { AccountSession } from "./accountSession";
import { followupOutcome, pairedOutcome } from "./pairedStudyOutcome";
import { envelopeGuard, HISTORY_ERRORS, keys, record, uuid } from "./bffWire";
import { useWebsiteLanguage } from "./i18n/InterfaceLanguage";
import StudyReader from "./StudyReader";

const cohortStage = {
  en: ["Content review", "Targeted revision", "Independent re-review", "English final", "Simplified Chinese final", "Traditional Chinese final"],
  "zh-CN": ["内容首审", "定向改写", "独立复审", "英文终审", "简体终审", "繁体终审"],
  "zh-TW": ["內容首審", "定向改寫", "獨立複審", "英文終審", "簡體終審", "繁體終審"],
} as const;

const copy = {
  en: {
    followupTitle: "Report review follow-up", followupOrdinal: "Review stage", simplifiedPreview: "Verify four Simplified Chinese decisions", traditionalPreview: "Verify Traditional Chinese review input", repairPreview: "Verify four English decisions", preview: "Check original receipts", finalsPreview: "Verify Hollow Knight final review input", prepared: "Original receipts verified.",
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
    followupTitle: "报告内容补审", followupOrdinal: "补审阶段", simplifiedPreview: "核对简体四条补审输入", traditionalPreview: "核对繁体终审输入", repairPreview: "核对四条英文决定", preview: "核对原批次回执", finalsPreview: "核对《空洞骑士》终审输入", prepared: "已核对原批次回执。",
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
    followupTitle: "報告內容補審", followupOrdinal: "補審階段", simplifiedPreview: "核對簡體四條補審輸入", traditionalPreview: "核對繁體終審輸入", repairPreview: "核對四條英文決定", preview: "核對原批次回執", finalsPreview: "核對《空洞騎士》終審輸入", prepared: "已核對原批次回執。",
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

export default function QualityStudy({ account, paired = false, followup = false }: { account: AccountSession; paired?: boolean; followup?: boolean }) {
  const language = useWebsiteLanguage();
  const t = copy[language];
  const [ordinal, setOrdinal] = useState(followup ? "0" : "1");
  const [confirmation, setConfirmation] = useState("");
  const [state, setState] = useState<StudyStatus | "unavailable" | null>(null);
  const [result, setResult] = useState("");
  const [busy, setBusy] = useState(false);
  const locked = useRef(false);
  async function run(event: FormEvent, dispatch: boolean) {
    event.preventDefault();
    if (locked.current || (dispatch && (!uuid(confirmation) || state !== "reserved"))) return;
    locked.current = true;
    setBusy(true);
    setState(null);
    setResult("");
    try {
      const permit = account.lease();
      const experiment = followup ? "followup" : paired ? "paired" : null;
      const body = { ordinal, ...(experiment ? { experiment } : {}), ...(dispatch ? { confirmation } : {}) };
      setConfirmation("");
      const guard = followup ? followupOutcome : paired ? pairedOutcome : outcome;
      const reply = await account.transport.request(experiment ? "pairedStudy" : "qualityStudy", envelopeGuard(guard, HISTORY_ERRORS),
        permit, { body });
      if (!permit.current()) return;
      if (!reply.ok || reply.data.ordinal !== Number(ordinal)) {
        account.observeFailure(reply, permit);
        setState("unavailable");
        return;
      }
      const s = reply.data.state;
      const invalid = experiment && s === "settled" && "verdict" in reply.data && reply.data.verdict === "invalid";
      const status = s === "prepared" || s === "reserved" || s === "bound" || s === "closed" || s === "settled" ? s : "unresolved";
      setState(invalid ? "invalid" : status);
      if (s === "settled" || s === "prepared") {
        const data = reply.data;
        // Keep study text in the session-bound reader.
        const summary = followup && Number(ordinal) >= 94 && "actual_nano_usd" in data
          ? { ordinal: data.ordinal, operation: data.operation, actual_nano_usd: data.actual_nano_usd,
            next_ordinal: "next_ordinal" in data ? data.next_ordinal : null } : data;
        setResult(JSON.stringify(summary, null, 2));
      }
    } catch {
      setState("unavailable");
    } finally {
      locked.current = false;
      setBusy(false);
    }
  }
  const title = followup ? t.followupTitle : paired ? t.pairedTitle : t.title;
  return <section aria-label={title}>
    <h2>{title}</h2>
    <form onSubmit={e => void run(e, false)}>
      <label>{followup ? t.followupOrdinal : paired ? t.pairedOrdinal : t.ordinal} <select value={ordinal} disabled={busy} onChange={e => {
        setOrdinal(e.target.value); setState(null); setResult(""); setConfirmation("");
      }}>{followup && <option value="0">{t.preview}</option>}{followup && <option value="63">{t.finalsPreview}</option>}{followup && <option value="71">{t.simplifiedPreview}</option>}{followup && <option value="69">{t.traditionalPreview}</option>}{followup && <option value="67">{t.repairPreview}</option>}{Array.from({ length: followup ? 62 : paired ? 22 : 17 }, (_, i) => <option key={i} value={i + 1}>{i + 1}</option>)}{followup && [64, 65, 66, 68, 70, 72].map(i => <option key={i} value={i}>{i}</option>)}{followup && ["OpenTTD", "Factorio", "Stardew Valley"].map((game, i) => <optgroup key={game} label={game}>
        <option value={91 + i}>{t.preview}</option>
        {Array.from({ length: 6 }, (_, step) => {
          const stage = 73 + i * 6 + step;
          return <option key={stage} value={stage}>{stage} · {cohortStage[language][step]}</option>;
        })}
      </optgroup>)}{followup && <optgroup label={"Stardew Valley · " + t.pairedTitle}>
        <option value="100">{t.preview}</option>
        {cohortStage[language].map((name, i) => <option key={name} value={94 + i}>{94 + i} · {name}</option>)}
      </optgroup>}</select></label>
      <button type="submit" disabled={busy}>{[91, 92, 93, 100].includes(Number(ordinal)) ? t.preview : ordinal === "71" ? t.simplifiedPreview : ordinal === "69" ? t.traditionalPreview : ordinal === "67" ? t.repairPreview : ordinal === "63" ? t.finalsPreview : ordinal === "0" ? t.preview : t.reserve}</button>
      {state === "reserved" && <>
        <label>{t.proof} <input type="password" autoComplete="off" value={confirmation}
          maxLength={36} onChange={e => setConfirmation(e.target.value)} /></label>
        <button type="button" disabled={busy || !uuid(confirmation)} onClick={e => void run(e, true)}>{t.send}</button>
      </>}
    </form>
    <p role="status">{busy ? t.busy : state ? t[state] : ""}</p>
    {result && <pre style={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere" }}>{result}</pre>}
    {followup && Number(ordinal) >= 94 && <StudyReader account={account} />}
  </section>;
}
