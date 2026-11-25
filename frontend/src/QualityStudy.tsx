import { useRef, useState, type FormEvent } from "react";
import type { AccountSession } from "./accountSession";
import { envelopeGuard, HISTORY_ERRORS, keys, record, uuid } from "./bffWire";
import { useWebsiteLanguage } from "./i18n/InterfaceLanguage";

const copy = {
  en: {
    title: "Blinded review", ordinal: "Case (1–17)", proof: "Reservation confirmation",
    reserve: "Reserve or retrieve this case", send: "Submit confirmed case", busy: "Checking…",
    unavailable: "The outcome could not be confirmed. Check the ledger before continuing.",
    reserved: "Reserved. Independently verify the ledger before submitting.",
    bound: "The provider received this case. Retrieve it again to check for a result.",
    settled: "Receipt settled", closed: "The study window has closed.",
    unresolved: "Dispatch, receipt or usage is unresolved. Check the ledger before continuing.",
  },
  "zh-CN": {
    title: "质量盲审", ordinal: "样本编号（1–17）", proof: "预留确认码",
    reserve: "预留或查询本样本", send: "提交已确认的样本", busy: "正在核对…",
    unavailable: "暂时无法确认结果。请核对账本后再继续。",
    reserved: "已预留。请独立核对账本，再提交此样本。",
    bound: "供应商已收到此样本。可再次查询结果。", settled: "回执已结算",
    closed: "本次盲审窗口已关闭。", unresolved: "派发、回执或用量尚待核实。请先核对账本。",
  },
  "zh-TW": {
    title: "品質盲審", ordinal: "樣本編號（1–17）", proof: "預留確認碼",
    reserve: "預留或查詢本樣本", send: "提交已確認的樣本", busy: "正在核對…",
    unavailable: "暫時無法確認結果。請核對帳本後再繼續。",
    reserved: "已預留。請獨立核對帳本，再提交此樣本。",
    bound: "供應商已收到此樣本。可再次查詢結果。", settled: "回執已結算",
    closed: "本次盲審時段已結束。", unresolved: "派發、回執或用量尚待核實。請先核對帳本。",
  },
};

type StudyStatus = "reserved" | "bound" | "settled" | "closed" | "unresolved";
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

export default function QualityStudy({ account }: { account: AccountSession }) {
  const t = copy[useWebsiteLanguage()];
  const [ordinal, setOrdinal] = useState("1");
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
      const body = dispatch ? { ordinal, confirmation } : { ordinal };
      setConfirmation("");
      const reply = await account.transport.request("qualityStudy", envelopeGuard(outcome, HISTORY_ERRORS),
        permit, { body });
      if (!permit.current()) return;
      if (!reply.ok || reply.data.ordinal !== Number(ordinal)) {
        account.observeFailure(reply, permit);
        setState("unavailable");
        return;
      }
      const s = reply.data.state;
      setState(s === "reserved" || s === "bound" || s === "closed" || s === "settled" ? s : "unresolved");
      if (s === "settled") setResult(JSON.stringify(reply.data, null, 2));
    } catch {
      setState("unavailable");
    } finally {
      locked.current = false;
      setBusy(false);
    }
  }
  return <section aria-label={t.title}>
    <h2>{t.title}</h2>
    <form onSubmit={e => void run(e, false)}>
      <label>{t.ordinal} <select value={ordinal} disabled={busy} onChange={e => {
        setOrdinal(e.target.value); setState(null); setResult(""); setConfirmation("");
      }}>{Array.from({ length: 17 }, (_, i) => <option key={i} value={i + 1}>{i + 1}</option>)}</select></label>
      <button type="submit" disabled={busy}>{t.reserve}</button>
      {state === "reserved" && <>
        <label>{t.proof} <input type="password" autoComplete="off" value={confirmation}
          maxLength={36} onChange={e => setConfirmation(e.target.value)} /></label>
        <button type="button" disabled={busy || !uuid(confirmation)} onClick={e => void run(e, true)}>{t.send}</button>
      </>}
    </form>
    <p role="status">{busy ? t.busy : state ? t[state] : ""}</p>
    {result && <pre style={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere" }}>{result}</pre>}
  </section>;
}
