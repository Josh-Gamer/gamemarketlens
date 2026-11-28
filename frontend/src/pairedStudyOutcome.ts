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

const savedNodes: ReadonlyArray<{ operation: string; maximum: number; next: number[]; request?: string }> = [
  { operation: "9edd4081-cc23-5a24-b3b0-a71b1458e388", maximum: 255_076_000, next: [12] },
  { operation: "fb474921-0993-5133-9c7a-2d0e653ffb36", maximum: 255_076_000, next: [13] },
  { operation: "9de92f27-67fe-500c-a09e-5712dc7914da", maximum: 236_644_000, next: [14, 16] },
  { operation: "b6879d15-aeb8-5510-a8e1-16650526f8c1", maximum: 247_396_000, next: [15] },
  { operation: "c3ad6825-608e-53f4-9162-0f01b80ec149", maximum: 236_644_000, next: [16] },
  { operation: "7f637483-7521-555a-bd34-9148fdc6e572", maximum: 236_644_000, next: [17] },
  { operation: "69ed0339-d0d9-5e80-b8bd-50d3b9cf1cf6", maximum: 236_644_000, next: [18] },
  { operation: "3f2e7a9b-0f86-5305-abb0-379dc934a3cc", maximum: 236_644_000, next: [] },
  { operation: "6d10aa30-574f-5dab-8aca-c3ee8473f483", maximum: 236_644_000, next: [],
    request: "4e14cb35f9cb6d7e201f698e06a4ab48b603e8f803d4d3f5e9735c181462d6d1" },
  { operation: "ef4b689c-3309-5556-ae97-1344c2bbc19f", maximum: 236_644_000, next: [],
    request: "28d898e8441989bb93fbae1fa659588b1323c3a998dce89ad551f4c16108db20" },
  { operation: "fd32d1c1-4ee1-5709-ba86-3b1b5f821a17", maximum: 236_644_000, next: [],
    request: "7e1d3c2dc71272db906e49bb945ce09817634e556c901e52891eb8bf1f420d46" },
  { operation: "c9a8ca0b-ecbb-544c-8fe2-c85bd8b08552", maximum: 236_644_000, next: [],
    request: "7fae8e74de358e61fb57b90f2c06db9fd0355a97b7ec97fe77425008e2f14e23" },
  { operation: "aea42a76-501b-5b66-929c-6375670ea65f", maximum: 236_644_000, next: [],
    request: "654c6549f38b4d98e9f03adb59843275a1442246c26c346f76685d430fc0973c" },
];

function readerEdition(arms: Record<string, unknown>, review: unknown, lang: string) {
  if (!record(review) || Object.keys(arms).length !== 1 || Object.keys(review).length !== 1) return false;
  const rows = arms[lang], locations = review[lang];
  if (!record(rows) || !record(locations) || Object.keys(locations).length !== 29) return false;
  const retained = Object.entries(locations).filter(([, v]) => record(v) && v.action === "retain");
  if (retained.length !== Object.keys(rows).length) return false;
  return Object.entries(locations).every(([key, item]) => {
    if (!record(item)) return false;
    if (item.action === "exclude") return !(key in rows) && typeof item.reason === "string" && item.reason.length > 0;
    const target = item.action === "retain" ? key : item.retained;
    if (typeof target !== "string" || typeof item.section !== "string" ||
        (item.action !== "retain" && (item.action !== "duplicate" || key in rows))) return false;
    const row = rows[target];
    return record(row) && row.unit_id === target && row.section === item.section &&
      Array.isArray(row.support) && Array.isArray(row.contrary) && (typeof row.draft === "string" || record(row.draft));
  });
}

function checkPaired(value: unknown, followup: boolean): value is PairedStatus {
  const limit = followup ? 10 + savedNodes.length : 22;
  if (!record(value) || !uuid(value.operation) || typeof value.ordinal !== "number" ||
      !Number.isInteger(value.ordinal) || value.ordinal < 1 || value.ordinal > limit) return false;
  const saved = followup && value.ordinal >= 11 ? savedNodes[value.ordinal - 11] : undefined;
  if (saved && value.operation !== saved.operation) return false;
  const postReview = followup && value.ordinal >= 9 && value.ordinal <= 10;
  if (postReview && value.operation !== (value.ordinal === 9 ? "d5bbefae-ee82-5a70-9b74-64c4aebada78" : "0b6a24ee-b0c9-5420-b8d2-0ffc02f59caf")) return false;
  if (value.state === "closed") return true;
  if (!hash(value.request_sha256) || (saved?.request && saved.request !== value.request_sha256) || (value.ordinal === 9 && postReview &&
    value.request_sha256 !== "06f789dd113f4a04f14135c2cd97ff9ab049175161e38dde49e2a667f929535d")) return false;
  if (value.state !== "settled") return ["reserved", "bound", "already_invoked",
    "unknown_dispatch", "usage_unknown", "unattributed_response"].includes(String(value.state));
  const maximum = saved ? saved.maximum : postReview ? (value.ordinal === 9 ? 247_396_000 : 236_644_000) : 255_076_000;
  if (!hash(value.response_sha256) || !hash(value.parsed_sha256) ||
      !["usable", "revise", "patched", "invalid"].includes(String(value.verdict)) ||
      typeof value.actual_nano_usd !== "number" || !Number.isSafeInteger(value.actual_nano_usd) ||
      value.actual_nano_usd < 0 || value.actual_nano_usd > maximum) return false;
  if (value.next_ordinal !== null) {
    if (saved) return value.verdict === "usable" && typeof value.next_ordinal === "number" &&
      saved.next.includes(value.next_ordinal) && !("editions" in value) && !("partial_editions" in value);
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
  if (saved?.request) {
    if (partial) return Object.keys(arms).length === 0;
    return value.verdict === "usable" && readerEdition(arms, value.review, locales[value.ordinal >= 22 ? value.ordinal - 21 : value.ordinal - 19]);
  }
  if (saved) {
    if (partial) return !("baseline" in arms) || (record(arms.baseline) && Object.entries(arms.baseline)
      .every(([language, v]) => locales.some(l => l === language) && edition(v, language)));
    if (![13, 15, 18].includes(value.ordinal) || value.verdict !== "usable" || !record(value.review) ||
        !record(value.review.first_review) || Object.keys(value.review.first_review).length !== 29 ||
        !record(arms.baseline) || !record(arms.candidate)) return false;
    const { baseline, candidate } = arms;
    return locales.every(lang => edition(baseline[lang], lang)) &&
      (value.ordinal === 18 ? locales.every(lang => record(candidate[lang])) : Object.keys(candidate).length === 0);
  }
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
