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
const studyEvidence = {
  "claim-a0367c894c6d": ["fact-9da7e5c41b99"],
  "claim-33f4e99ac871": ["fact-37dd5313fde4"],
  "finding-4": ["e-0-fact-9da7e5c41b99", "e-0-fact-37dd5313fde4", "e-history-subject-0", "e-profile-igdb-1951-projection_limitations"],
};

function checkedRevisions(value: unknown) {
  if (!record(value) || !hash(value.revision_sha256) || !record(value.rewrites) || !record(value.decisions)) return false;
  const { rewrites, decisions } = value;
  if (Object.keys(rewrites).length !== 3 || Object.keys(decisions).length !== 3) return false;
  return Object.entries(studyEvidence).every(([key, refs]) => {
    const wording = rewrites[key], votes = decisions[key];
    if (!record(wording) || !record(votes) || Object.keys(wording).length !== 3 || Object.keys(votes).length !== 3) return false;
    return locales.every(lang => {
      const vote = votes[lang], reading = wording[lang];
      return typeof reading === "string" && reading.trim().length > 0 && reading.length <= 4000 &&
        record(vote) && (vote.verdict === "accept" || vote.verdict === "exclude") &&
        typeof vote.reason === "string" && vote.reason.trim().length > 0 &&
        Array.isArray(vote.evidence_ids) && vote.evidence_ids.length === refs.length &&
        refs.every(ref => Array.isArray(vote.evidence_ids) && vote.evidence_ids.includes(ref));
    });
  });
}

export function pairedOutcome(input: unknown): input is PairedStatus {
  return checkPaired(input, false);
}

export function followupOutcome(value: unknown): value is PairedStatus {
  if (!record(value) || !uuid(value.operation)) return false;
  if (value.ordinal === 0) return value.state === "prepared" && hash(value.request_sha256) && hash(value.parent_sha256);
  return checkPaired(value, true);
}

function checkPaired(value: unknown, followup: boolean): value is PairedStatus {
  const limit = followup ? 10 : 22;
  if (!record(value) || !uuid(value.operation) || typeof value.ordinal !== "number" ||
      !Number.isInteger(value.ordinal) || value.ordinal < 1 || value.ordinal > limit) return false;
  const postReview = followup && value.ordinal >= 9;
  if (postReview && value.operation !== (value.ordinal === 9 ? "d5bbefae-ee82-5a70-9b74-64c4aebada78" : "0b6a24ee-b0c9-5420-b8d2-0ffc02f59caf")) return false;
  if (value.state === "closed") return true;
  if (!hash(value.request_sha256) || (value.ordinal === 9 && postReview &&
    value.request_sha256 !== "06f789dd113f4a04f14135c2cd97ff9ab049175161e38dde49e2a667f929535d")) return false;
  if (value.state !== "settled") return ["reserved", "bound", "already_invoked",
    "unknown_dispatch", "usage_unknown", "unattributed_response"].includes(String(value.state));
  const maximum = postReview ? (value.ordinal === 9 ? 247_396_000 : 236_644_000) : 255_076_000;
  if (!hash(value.response_sha256) || !hash(value.parsed_sha256) ||
      !["usable", "revise", "patched", "invalid"].includes(String(value.verdict)) ||
      typeof value.actual_nano_usd !== "number" || !Number.isSafeInteger(value.actual_nano_usd) ||
      value.actual_nano_usd < 0 || value.actual_nano_usd > maximum) return false;
  if (value.next_ordinal !== null) {
    if (followup && (postReview ? value.ordinal !== 9 || value.next_ordinal !== 10 : Number(value.next_ordinal) > 8)) return false;
    return (postReview ? value.verdict === "usable" : value.verdict !== "invalid") &&
      !("partial_editions" in value) && typeof value.next_ordinal === "number" && Number.isInteger(value.next_ordinal) &&
      value.ordinal < value.next_ordinal && value.next_ordinal <= limit && !("editions" in value);
  }
  const partial = value.verdict === "invalid";
  const arms = partial ? value.partial_editions : value.editions;
  if (partial && ("editions" in value || "review" in value)) return false;
  if (!partial && (!record(value.review) || "partial_editions" in value)) return false;
  if (!record(arms)) return false;
  if (partial && Object.keys(arms).length === 0) return true;
  if (postReview) {
    return !partial && value.ordinal === 10 && value.verdict === "usable" && Object.keys(arms).length === 0 &&
      checkedRevisions(value.review);
  }
  const noContent = !partial && followup && value.ordinal === 2 &&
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
