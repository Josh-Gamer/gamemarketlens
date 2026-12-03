import { keys, record } from "./bffWire";

const manifest = "4149aae540de40b6ded15fefb463627ef88ce3159fab5e79eaf41def26a65af4";
const cases = [
  ["d4d1b216-b32e-5fa5-bb4b-7a43f6ed7708", 82, "88cd87e4b1a668d5e6704ca99f3388bd0c130b71bcd12906f6c74bbe3e17f285"],
  ["1058f0c7-584c-533c-83db-57cfe10c0acb", 83, "70af6211f8ddfad317f03ebd9325ce43146725ef58470d12cd7c3b69eb3e406c"],
  ["7e7ae390-6aed-5a77-b2eb-4a769627b998", 84, "8a4b248145ccb5b334fc3c3b1d1503a28ae71f6a6fe69a6661b284771fe79702"],
  ["ea144922-aefe-560a-8937-985dc031b195", 78, "c700950028112106296bf57ed607f30b406e19fa420138e0cdf422010487a9d9"],
] as const;
const critics: Record<string, readonly string[]> = {
  "claim-7d67e9f98480": ["fact-c52e38cab2a3", "professional_critic_evaluation", "NintendoWorldReport"],
  "claim-34268a11c5aa": ["fact-e4135e58882f", "professional_critic_evaluation", "SECTOR.sk"],
  "claim-141fd70ed6a3": ["fact-96c7834df73c", "professional_critic_evaluation", "PC Gamer"],
  "claim-d5a844c98d96": ["fact-96c7834df73c", "executive_summary", "PC Gamer"],
};
const airport: typeof critics = {
  "claim-9a45a6facd06": ["fact-3703283a7ca6", "player_feedback_themes", "Steam"],
  "claim-31891e7c7d91": ["fact-3703283a7ca6", "strengths", "Steam"],
};
const digest = (v: unknown) => typeof v === "string" && /^[0-9a-f]{64}$/.test(v);
const wording = (v: unknown) => typeof v === "string" && v.trim().length > 0 && v.length <= 16_384;
const matchesRef = (v: unknown, ref: string) => Array.isArray(v) && v.length === 1 && v[0] === ref;

function checkedReview(value: unknown, index: number) {
  if (!keys(value, ["old_final", "old_response_sha256", "untouched_count", "untouched_sha256",
    "decisions", "errors", "locations", "retained"])) return false;
  const { decisions, errors, locations, retained } = value;
  const targets = index === 3 ? airport : critics;
  if (value.old_final !== cases[index][1] || value.old_response_sha256 !== cases[index][2] ||
    !digest(value.untouched_sha256) || typeof value.untouched_count !== "number" ||
    !Number.isSafeInteger(value.untouched_count) || value.untouched_count < 0 || value.untouched_count > 144 ||
    !record(decisions) || !record(errors) || !keys(locations, Object.keys(targets)) || !record(retained)) return false;
  if (![...Object.keys(decisions), ...Object.keys(errors), ...Object.keys(retained)].every(k => Object.hasOwn(targets, k))) return false;
  return Object.entries(targets).every(([id, [ref, section, source]]) => {
    const vote = decisions[id], issue = errors[id], place = locations[id];
    if (!record(place) || Object.hasOwn(decisions, id) === Object.hasOwn(errors, id)) return false;
    if (Object.hasOwn(errors, id)) {
      if (!wording(issue)) return false;
    } else if (!keys(vote, ["action", "reason", "explanation", "evidence_ids", "duplicate_of"]) ||
      !["accept", "omit", "revise"].includes(String(vote.action)) || !wording(vote.explanation) ||
      !wording(vote.reason) || vote.duplicate_of !== null || !matchesRef(vote.evidence_ids, ref)) return false;
    if (place.action === "exclude") return keys(place, ["action", "reason"]) && wording(place.reason) && !(id in retained);
    if (place.action === "duplicate") {
      const other = place.retained;
      if (!keys(place, ["action", "retained", "section"]) || typeof other !== "string" || !Object.hasOwn(targets, other) ||
        id === other || targets[other][0] !== ref || targets[other][1] !== place.section || id in retained) return false;
      const destination = locations[other];
      return record(destination) && destination.action === "retain" && other in retained;
    }
    const row = retained[id];
    return keys(place, ["action", "section"]) && place.action === "retain" && place.section === section &&
      record(vote) && vote.action === "accept" && keys(row, ["section", "text", "sha256", "evidence", "credit"]) &&
      row.section === section && wording(row.text) && digest(row.sha256) && matchesRef(row.evidence, ref) &&
      typeof row.credit === "string" && row.credit.includes(source);
  });
}

export function scopedFinalOutcome(value: Record<string, unknown>, ordinal: number): boolean {
  const preview = ordinal >= 115;
  const index = ordinal - (preview ? 115 : 111);
  if (!Number.isInteger(index) || index < 0 || index >= cases.length || value.operation !== cases[index][0]) return false;
  const core = ["state", "ordinal", "operation"];
  if (preview) return keys(value, [...core, "request_sha256", "parent_sha256"]) && value.state === "prepared" &&
    digest(value.request_sha256) && value.parent_sha256 === manifest;
  if (value.state === "closed") return keys(value, core);
  const request = [...core, "request_sha256"];
  if (!digest(value.request_sha256)) return false;
  const statusKeys = "provider_status" in value ? [...request, "provider_status"] : request;
  if (value.state !== "settled") return (!("provider_status" in value) || typeof value.provider_status === "string") &&
    keys(value, statusKeys) && ["reserved", "bound", "already_invoked", "unknown_dispatch",
    "usage_unknown", "unattributed_response"].includes(String(value.state));
  const settled = [...request, "next_ordinal", "verdict", "actual_nano_usd", "provider_status", "response_sha256", "parsed_sha256"];
  return value.next_ordinal === null && typeof value.provider_status === "string" && digest(value.response_sha256) &&
    digest(value.parsed_sha256) && typeof value.actual_nano_usd === "number" && Number.isSafeInteger(value.actual_nano_usd) &&
    value.actual_nano_usd >= 0 && value.actual_nano_usd <= 242_788_000 &&
    (value.verdict === "invalid" ? keys(value, settled) :
      value.verdict === "usable" && keys(value, [...settled, "review"]) && checkedReview(value.review, index));
}
