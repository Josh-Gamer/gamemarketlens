import { record, uuid } from "./bffWire";

export interface PairedStatus { state: string; ordinal: number; operation: string }
const hash = (v: unknown) => typeof v === "string" && /^[a-f0-9]{64}$/.test(v);
const locales = ["en", "zh-CN", "zh-TW"] as const;
function edition(value: unknown, language: string) {
  return record(value) && value.language === language &&
    hash(value.edition_sha256) && Array.isArray(value.units) && value.units.length <= 144 &&
    value.units.every(u => record(u) && typeof u.unit_id === "string" &&
      hash(u.original_sha256) && Array.isArray(u.fact_ids) &&
      u.fact_ids.every(ref => typeof ref === "string" && ref.length <= 160));
}
export function pairedOutcome(value: unknown): value is PairedStatus {
  return checkPaired(value, false);
}

export function followupOutcome(value: unknown): value is PairedStatus {
  if (!record(value) || !uuid(value.operation)) return false;
  if (value.ordinal === 0) return value.state === "prepared" && hash(value.request_sha256) && hash(value.parent_sha256);
  return checkPaired(value, true);
}

function checkPaired(value: unknown, followup: boolean): value is PairedStatus {
  const limit = followup ? 8 : 22;
  if (!record(value) || !uuid(value.operation) || typeof value.ordinal !== "number" ||
      !Number.isInteger(value.ordinal) || value.ordinal < 1 || value.ordinal > limit) return false;
  if (value.state === "closed") return true;
  if (!hash(value.request_sha256)) return false;
  if (value.state !== "settled") return ["reserved", "bound", "already_invoked",
    "unknown_dispatch", "usage_unknown", "unattributed_response"].includes(String(value.state));
  if (!hash(value.parsed_sha256) || !hash(value.response_sha256) ||
      !["usable", "revise", "patched", "invalid"].includes(String(value.verdict)) ||
      typeof value.actual_nano_usd !== "number" || !Number.isSafeInteger(value.actual_nano_usd) ||
      value.actual_nano_usd < 0 || value.actual_nano_usd > 255_076_000) return false;
  if (value.next_ordinal !== null) {
    return value.verdict !== "invalid" && !("partial_editions" in value) && typeof value.next_ordinal === "number" && Number.isInteger(value.next_ordinal) &&
      value.ordinal < value.next_ordinal && value.next_ordinal <= limit && !("editions" in value);
  }
  const partial = value.verdict === "invalid";
  const arms = partial ? value.partial_editions : value.editions;
  if (partial && ("editions" in value || "review" in value)) return false;
  if (!partial && (!record(value.review) || "partial_editions" in value)) return false;
  if (!record(arms)) return false;
  if (partial && Object.keys(arms).length === 0) return true;
  const noContent = followup && !partial && value.ordinal === 2 &&
    record(value.review) && record(value.review.content_decisions) &&
    Object.keys(value.review.content_decisions).length === 19 &&
    Object.values(value.review.content_decisions).every(v => record(v) && (v.action === "omit" || v.action === "revise"));
  return ["baseline", "candidate"].every(arm => {
    if (arm === "candidate" && noContent) return record(arms.candidate) && !Object.keys(arms.candidate).length;
    const versions = arms[arm];
    return record(versions) && Object.keys(versions).every(key => locales.some(lang => lang === key)) &&
      locales.every(lang => partial && !(lang in versions) || edition(versions[lang], lang));
  });
}
