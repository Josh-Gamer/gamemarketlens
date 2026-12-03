import { keys, record } from "./bffWire";

const claimFacts = new Map([
  ["claim-35988096fc7f", "fact-fea8b2847c84"],
  ["claim-1f2a1539b4fa", "fact-044f2767b11b"],
  ["claim-6b3a0a6f44b9", "fact-7d5cefc86a47"],
]);
const languages = ["en", "zh-CN", "zh-TW"];
const operations = [
  "8dff91fd-dec7-55c9-8d74-d62968101e88", "1f2591c4-203d-568d-bbdd-c05392077365",
  "0d80bbe0-3dc4-537b-b157-c1d4a074d7e5", "c59c7e5d-223a-5b27-84d2-c730b080a38a",
  "3a8d6917-b83b-5bf8-85be-cf1fca56a544", "26b6f578-476e-5a0b-b199-d0105d33e909",
];
const caps = [236_644_000, 247_396_000, 236_644_000, 242_788_000, 242_788_000, 242_788_000];
const hash = (value: unknown) => typeof value === "string" && /^[a-f0-9]{64}$/u.test(value);
const text = (value: unknown, limit: number) =>
  typeof value === "string" && value.trim().length > 0 && value.length <= limit;

export function readQuotePassages(raw: string) {
  if (!raw || raw.length > 32_768) return null;
  try {
    const parsed: unknown = JSON.parse(raw);
    if (!keys(parsed, Array.from(claimFacts.keys()))) return null;
    return Object.values(parsed).every(row => keys(row, languages) &&
      languages.every(lang => text(row[lang], 4000))) ? parsed : null;
  } catch {
    return null;
  }
}

function checkedFallback(value: unknown) {
  if (!keys(value, ["text", "language", "source_url", "source_locator"]) || !text(value.text, 4000) ||
      !["en", "zh-CN"].includes(String(value.language)) || !text(value.source_locator, 500) ||
      typeof value.source_url !== "string") return false;
  try {
    const url = new URL(value.source_url);
    // The saved API link identifies the game's reviews. The locator identifies the individual review.
    const savedReviewFeed = "https://api.steampowered.com/IUserReviewsService/GetAppReviews/v1/?appid=413150";
    return url.protocol === "https:" && !url.username && !url.password && !url.port &&
      (value.source_url === savedReviewFeed || ["steamcommunity.com", "store.steampowered.com"].includes(url.hostname));
  } catch { return false; }
}

function checkedRows(value: unknown, final: boolean, ordinal: number): boolean {
  if (!Array.isArray(value) || value.length > 9) return false;
  const statuses = final ? ["retained_original", "retained_revision", "excluded"] :
    ["accepted", "returned", "proposed", "excluded"];
  const seen = new Set<string>();
  return value.every(row => {
    if (!keys(row, ["claim_id", "fact_id", "language", "section", "status", "reason", "reading", "source_credit", "source_fallback"]) ||
        typeof row.claim_id !== "string" || !claimFacts.has(row.claim_id) || claimFacts.get(row.claim_id) !== row.fact_id ||
        typeof row.language !== "string" || !languages.includes(row.language) ||
        (!final && ordinal >= 103 && row.language !== languages[ordinal - 103]) ||
        row.section !== "weaknesses_and_player_pain_points" || !statuses.includes(String(row.status)) || !text(row.reason, 4000)) return false;
    const key = row.claim_id + "/" + row.language;
    if (seen.has(key)) return false;
    seen.add(key);
    if (final && row.status === "excluded") return row.reading === null && row.source_credit === null &&
      (row.source_fallback === null || checkedFallback(row.source_fallback));
    return text(row.reading, 4000) && text(row.source_credit, 1000) &&
      (row.source_fallback === null || (final && checkedFallback(row.source_fallback)));
  });
}

export interface QuotePassage {
  claim_id: string; fact_id: string; language: string; section: string; status: string; reason: string;
  reading: string | null; source_credit: string | null;
  source_fallback: { text: string; language: string; source_url: string; source_locator: string } | null;
}
interface QuoteStatus {
  state: string; ordinal: number; operation?: string; decisions?: QuotePassage[]; passages?: QuotePassage[];
}

export function valleyQuoteOutcome(value: unknown): value is QuoteStatus {
  if (!record(value)) return false;
  if (value.state === "preview") return keys(value, ["state", "ordinal", "next_ordinal", "request_sha256", "material_sha256"]) &&
    value.ordinal === 0 && value.next_ordinal === 100 && hash(value.request_sha256) &&
    value.material_sha256 === "807052ce4fa44e875954b171c66e9d7613ba11c13eb576d32e25d80c42f37b6e";
  const ordinal = value.ordinal;
  if (typeof ordinal !== "number" || !Number.isInteger(ordinal) || ordinal < 100 || ordinal > 105 ||
      value.operation !== operations[ordinal - 100]) return false;
  const base = ["state", "ordinal", "operation"];
  if (value.state === "closed") return "request_sha256" in value ?
    keys(value, [...base, "request_sha256"]) && hash(value.request_sha256) : keys(value, base);
  if (!hash(value.request_sha256)) return false;
  const requested = [...base, "request_sha256"];
  if (["reserved", "already_invoked", "unknown_dispatch", "unattributed_response"].includes(String(value.state))) {
    return keys(value, requested);
  }
  if (value.state === "bound") return keys(value, [...requested, "provider_status"]) &&
    ["queued", "in_progress"].includes(String(value.provider_status));
  const terminals = ["completed", "failed", "cancelled", "incomplete"];
  if (value.state === "usage_unknown") return keys(value, [...requested, "provider_status"]) &&
    terminals.includes(String(value.provider_status));
  if (value.state !== "settled" || !keys(value, [...requested, "provider_status", "response_sha256", "parsed_sha256",
    "actual_nano_usd", "verdict", "next_ordinal", "decisions", "passages"]) ||
    !hash(value.response_sha256) || !hash(value.parsed_sha256) || !terminals.includes(String(value.provider_status)) ||
    typeof value.actual_nano_usd !== "number" || !Number.isSafeInteger(value.actual_nano_usd) ||
    value.actual_nano_usd < 0 || value.actual_nano_usd > caps[ordinal - 100] ||
    !checkedRows(value.decisions, false, ordinal) || !checkedRows(value.passages, true, ordinal)) return false;
  const next = value.next_ordinal;
  if (!Array.isArray(value.decisions) || !Array.isArray(value.passages)) return false;
  if (value.verdict === "invalid") return next === null && !value.decisions.length && !value.passages.length;
  if (value.verdict !== "usable" || value.provider_status !== "completed") return false;
  if (next === null) return value.passages.length === 9;
  return value.passages.length === 0 && typeof next === "number" && Number.isInteger(next) &&
    (ordinal <= 101 ? next === ordinal + 1 : next > ordinal && next <= 105);
}
