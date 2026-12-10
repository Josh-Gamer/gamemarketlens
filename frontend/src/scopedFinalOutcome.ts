import { keys, record } from "./bffWire";

const manifest = "4149aae540de40b6ded15fefb463627ef88ce3159fab5e79eaf41def26a65af4";
const cases = [
  ["d4d1b216-b32e-5fa5-bb4b-7a43f6ed7708", 82, "88cd87e4b1a668d5e6704ca99f3388bd0c130b71bcd12906f6c74bbe3e17f285"],
  ["1058f0c7-584c-533c-83db-57cfe10c0acb", 83, "70af6211f8ddfad317f03ebd9325ce43146725ef58470d12cd7c3b69eb3e406c"],
  ["7e7ae390-6aed-5a77-b2eb-4a769627b998", 84, "8a4b248145ccb5b334fc3c3b1d1503a28ae71f6a6fe69a6661b284771fe79702"],
  ["ea144922-aefe-560a-8937-985dc031b195", 78, "c700950028112106296bf57ed607f30b406e19fa420138e0cdf422010487a9d9"],
] as const;
const attributionManifest = "9bcddbcbc5eb3c32ea21f5ca0424d9f3d46d31d85b9353a9de50623fea589add";
const saveManifest = "d93318f99718fdaff3d1ee229c0a8d7841bacdc9eebd70f2ab519c571351bd9b";
const literalManifest = "501059a12a840fb69b7643ad3aca81bd868325e73c0e2a8a891e435d71d309ef";
const literalFinal = [["2d363fed-0778-547e-a395-214acb459365", 191, "3d7706d8189bc7f23aa77f9dfca52623aab0e73e33a68ba35dc80cdd2bd329bc"]] as const;
const qualifiedManifest = "58dac701bc542ccb8ddf47c8f5efe766635968a21a8eaadde482745b181cbf73";
const qualifiedFinal = [["83175d01-8db6-5292-a5b5-89a2358f7c32", 154, "fbf23e8e2f5f3fc6a9234ddfa6c12d71c522c2dd7891ed937630865ae27f0e19"]] as const;
const saveFinal = [["563e5d55-ecf0-54dd-83dd-690981f574fa", 150, "c18e2ccb38d71d5c5d581550e6c24f669285b6746e562761bd114b4b67001bc5"]] as const;
const attributions = [
  ["2d0be5db-c691-5056-880a-e3c5fecba353", 130, "2977ec8f3c771bf6b0a0952f9da70065c82f55533cbd5197652b270a89e83a5d"],
  ["650cc201-9c4e-5a07-a70c-39164f0076d3", 131, "fed2a738590c69eb1be9b950a2305dd1784b7f70cae450b1f9ca9f5c5dda7cf8"],
  ["d3bf91d7-78bf-511c-967c-6cbceffdd88d", 132, "4143d8b599d360788f7efad73cab2cad5adb8f10b710b1ea2c2220844650ffd8"],
] as const;
const remaining = [
  ["8309490c-e578-5727-a694-fef82495a65d", 111, "47f506108e121c29e54ce4bb4c27c2404f1d8cdbe8166f79c8e76af1006fe257"],
  ["8fc75376-1b9e-59f8-b817-39c570af14db", 112, "b0d249d9867e5d4f22945b60948e9bcbcd9c096425e7f2ec445858eb555a7443"],
  ["d059315c-1a8a-5401-85dd-1167056070f6", 113, "64a7266f56c05b66e3f1eab90e65daa628ee35786b054e8557f81e16acac1590"],
  ["47cfe86f-8771-5bde-88e4-6963afacd5dc", 114, "2342c90ac7fa41e7f65c0828cfe069248ce87ff3798a0391a1e0dd2346a5cf40"],
] as const;
type Targets = Record<string, readonly string[]>;
const konsoli: Targets = {
  "claim-4e860e1e999e": ["fact-3dff322977a7", "professional_critic_evaluation", "KonsoliFIN"],
};
const newTargets: Targets[] = [
  { ...konsoli, "claim-5ac1eae32d0e": ["fact-c6aabe76dabe", "professional_critic_evaluation", "Paste Magazine"] },
  konsoli, konsoli, {
    "claim-1c4c93048526": ["fact-9c9d72108906", "strengths", "Steam"],
    "claim-a58ea7eef45c": ["fact-1cfecd8a8a98", "strengths", "Steam"],
  },
];
const critics: Targets = {
  "claim-7d67e9f98480": ["fact-c52e38cab2a3", "professional_critic_evaluation", "NintendoWorldReport"],
  "claim-34268a11c5aa": ["fact-e4135e58882f", "professional_critic_evaluation", "SECTOR.sk"],
  "claim-141fd70ed6a3": ["fact-96c7834df73c", "professional_critic_evaluation", "PC Gamer"],
  "claim-d5a844c98d96": ["fact-96c7834df73c", "executive_summary", "PC Gamer"],
};
const airport: typeof critics = {
  "claim-9a45a6facd06": ["fact-3703283a7ca6", "player_feedback_themes", "Steam"],
  "claim-31891e7c7d91": ["fact-3703283a7ca6", "strengths", "Steam"],
};
const feedbackReasons = ["wrong_subject", "outside_section", "unsupported", "overstatement",
  "conflicting_fields", "missing_qualification", "unavailable_evidence"];
const digest = (v: unknown) => typeof v === "string" && /^[0-9a-f]{64}$/.test(v);
const wording = (v: unknown) => typeof v === "string" && v.trim().length > 0 && v.length <= 16_384;
const matchesRef = (v: unknown, ref: string) => Array.isArray(v) && v.length === 1 && v[0] === ref;

function checkedReview(value: unknown, index: number, successor: boolean) {
  if (!keys(value, ["old_final", "old_response_sha256", "untouched_count", "untouched_sha256",
    "decisions", "errors", "locations", "retained"])) return false;
  const { decisions, errors, locations, retained } = value;
  const targets = successor ? newTargets[index] : index === 3 ? airport : critics;
  const parent = (successor ? remaining : cases)[index];
  if (value.old_final !== parent[1] || value.old_response_sha256 !== parent[2] ||
    !digest(value.untouched_sha256) || typeof value.untouched_count !== "number" ||
    !Number.isSafeInteger(value.untouched_count) || value.untouched_count < 0 || value.untouched_count > 144 ||
    !record(decisions) || !record(errors) || !keys(locations, Object.keys(targets)) || !record(retained)) return false;
  if (![...Object.keys(decisions), ...Object.keys(errors), ...Object.keys(retained)].every(k => Object.hasOwn(targets, k))) return false;
  return Object.entries(targets).every(([id, [ref, section, source]]) => {
    const vote = decisions[id], issue = errors[id], place = locations[id];
    if (!record(place) || Object.hasOwn(decisions, id) === Object.hasOwn(errors, id)) return false;
    if (Object.hasOwn(errors, id)) {
      if (!wording(issue)) return false;
    }
    const moved = successor && index === 3 && record(vote) && digest(vote.feedback_placement_sha256);
    if (!Object.hasOwn(errors, id) && (!keys(vote, ["action", "reason", "explanation", "evidence_ids", "duplicate_of",
      ...(moved ? ["feedback_placement_sha256"] : [])]) ||
      !["accept", "omit", "revise"].includes(String(vote.action)) || !wording(vote.explanation) ||
      !wording(vote.reason) || vote.duplicate_of !== null || !matchesRef(vote.evidence_ids, ref))) return false;
    if (place.action === "exclude") return keys(place, ["action", "reason"]) && wording(place.reason) && !(id in retained);
    if (place.action === "duplicate") {
      const other = place.retained;
      if (!keys(place, ["action", "retained", "section"]) || typeof other !== "string" || !Object.hasOwn(targets, other) ||
        id === other || targets[other][0] !== ref || targets[other][1] !== place.section || id in retained) return false;
      const destination = locations[other];
      return record(destination) && destination.action === "retain" && other in retained;
    }
    const row = retained[id], destination = moved ? "player_feedback_themes" : section;
    return keys(place, ["action", "section"]) && place.action === "retain" && place.section === destination &&
      record(vote) && vote.action === "accept" && keys(row, ["section", "text", "sha256", "evidence", "credit"]) &&
      row.section === destination && wording(row.text) && digest(row.sha256) && matchesRef(row.evidence, ref) &&
      typeof row.credit === "string" && row.credit.includes(source);
  });
}

const synthesisOperations = [
  "5d6b54a4-4d00-5a12-b7ac-e2a46f3f24ac", "3b160d39-9521-5524-bda2-279d21bead8d", "b28c5c14-3f2c-5cc9-8466-acb8ecaf238a"
] as const;
const comparisonOperations = ["d3378464-5e66-5b24-a5c7-ee81dfd9bc4a","c149308d-61d5-5e89-8450-5b5689b28ffa"] as const;
function passageOutcome(value: Record<string, unknown>, ordinal: number): boolean {
  const synthesis = ordinal >= 176;
  const comparison = ordinal >= 185;
  const findings = comparison ? ["f-player-contrast"] : ["f-supported-core", "f-player-contrast"];
  const operation = comparison ? comparisonOperations[(ordinal - 185) % 2] : synthesis ? synthesisOperations[(ordinal - 176) % 3] : "b41e0395-00b0-5625-a824-8e40594efa8c";
  if (value.operation !== operation) return false;
  const base = ["state", "ordinal", "operation"];
  const request = [...base, "request_sha256"];
  if (ordinal >= (comparison ? 189 : 182)) {
    if (value.state !== "prepared") return false;
    if (value.accepted === false) return keys(value, [...base, "accepted", "reasons"]) &&
      keys(value.reasons, findings) && Object.values(value.reasons).every(reason => typeof reason === "string");
    return keys(value, [...base, "accepted", "report", "content", "content_sha256", "edition_sha256", "review_sha256", "retain_until"]) &&
      value.accepted === true && value.report === "report-463fab0a2339" && typeof value.content === "string" &&
      new TextEncoder().encode(value.content).length <= 65536 && digest(value.content_sha256) &&
      digest(value.edition_sha256) && digest(value.review_sha256) &&
      (value.retain_until === null || typeof value.retain_until === "string" && Number.isFinite(Date.parse(value.retain_until)));
  }
  if (ordinal >= (comparison ? 187 : 179)) return value.state === "prepared" && keys(value, [...request, "parent_sha256"]) &&
    digest(value.request_sha256) && value.parent_sha256 === (comparison ? "aec0a0ec4834b5f1c349f770d2fc4a7f80358ec17476426ef4d2653029e53cf5" : "cb1cdf4f4937e5e96c3c05a338c17af2db6609f3b0e2e9ce71a9aadd655204cd");
  if (ordinal === 172) return value.state === "prepared" && keys(value, [...request, "parent_sha256"]) &&
    digest(value.request_sha256) && value.parent_sha256 === "e787cd1a4a9a575034b0c54894bf4d119a340c8196974595a6160a087517655e";
  if (value.state === "closed") return keys(value, base);
  if (!digest(value.request_sha256)) return false;
  if (value.state !== "settled") return ["reserved", "bound", "already_invoked", "unknown_dispatch",
    "unattributed_response", "usage_unknown"].includes(String(value.state)) &&
    ("provider_status" in value ? typeof value.provider_status === "string" && keys(value, [...request, "provider_status"]) : keys(value, request));
  const settlement = [...request, "verdict", "provider_status", "actual_nano_usd", "response_sha256", "parsed_sha256", "next_ordinal"];
  return value.next_ordinal === null && digest(value.response_sha256) && digest(value.parsed_sha256) &&
    typeof value.provider_status === "string" && typeof value.actual_nano_usd === "number" &&
    Number.isSafeInteger(value.actual_nano_usd) && value.actual_nano_usd >= 0 && value.actual_nano_usd <= 242_788_000 &&
    ((value.verdict === "invalid" && keys(value, settlement)) ||
      (value.verdict === "usable" && (synthesis
        ? keys(value, [...settlement, "accepted"]) && Array.isArray(value.accepted) &&
          value.accepted.every(k => findings.includes(k)) && new Set(value.accepted).size === value.accepted.length
        : typeof value.retained === "boolean" && keys(value, [...settlement, "retained"]))));
}

export function scopedFinalOutcome(value: Record<string, unknown>, ordinal: number): boolean {
  if (ordinal === 171 || ordinal === 172 || ordinal >= 176 && ordinal <= 190) return passageOutcome(value, ordinal);
  const literal = ordinal === 193 || ordinal === 194;
  const qualified = literal || ordinal === 191 || ordinal === 192;
  const save = qualified || ordinal === 154 || ordinal === 155;
  const attribution = ordinal >= 148;
  const successor = ordinal >= 119;
  const first = literal ? 193 : qualified ? 191 : save ? 154 : attribution ? 148 : successor ? 119 : 111;
  const count = save ? 1 : attribution ? 3 : 4;
  const preview = ordinal >= first + count;
  const index = ordinal - first - (preview ? count : 0);
  const records = literal ? literalFinal : qualified ? qualifiedFinal : save ? saveFinal : attribution ? attributions : successor ? remaining : cases;
  if (!Number.isInteger(index) || index < 0 || index >= records.length || value.operation !== records[index][0]) return false;
  const core = ["state", "ordinal", "operation"];
  if (preview) return keys(value, [...core, "request_sha256", "parent_sha256"]) && value.state === "prepared" &&
    digest(value.request_sha256) && value.parent_sha256 === (literal ? literalManifest : qualified ? qualifiedManifest : save ? saveManifest : attribution ? attributionManifest : successor ? "624c85b9aa067db0b37ac666af95896a1f03bf8a587dfa2c0ccd255212c0c194" : manifest);
  if (value.state === "closed") return keys(value, core);
  const request = [...core, "request_sha256"];
  if (!digest(value.request_sha256)) return false;
  const statusKeys = "provider_status" in value ? [...request, "provider_status"] : request;
  if (value.state !== "settled") return (!("provider_status" in value) || typeof value.provider_status === "string") &&
    keys(value, statusKeys) && ["reserved", "bound", "already_invoked", "unknown_dispatch",
    "usage_unknown", "unattributed_response"].includes(String(value.state));
  const settled = [...request, "next_ordinal", "verdict", "actual_nano_usd", "provider_status", "response_sha256", "parsed_sha256"];
  const review = value.review;
  const matchesReview = attribution ?
    record(review) && keys(review, ["old_final", "old_response_sha256", "untouched_count", "untouched_sha256", "decisions_sha256"]) &&
    review.old_final === records[index][1] && review.old_response_sha256 === records[index][2] &&
    review.untouched_count === (index === 2 ? 24 : 26) && digest(review.untouched_sha256) && digest(review.decisions_sha256) :
    checkedReview(review, index, successor);
  return value.next_ordinal === null && typeof value.provider_status === "string" && digest(value.response_sha256) &&
    digest(value.parsed_sha256) && typeof value.actual_nano_usd === "number" && Number.isSafeInteger(value.actual_nano_usd) &&
    value.actual_nano_usd >= 0 && value.actual_nano_usd <= 242_788_000 &&
    (value.verdict === "invalid" ? keys(value, settled) :
      value.verdict === "usable" && keys(value, [...settled, "review", ...(save ? ["feedback_retained", "feedback_reason"] : [])]) &&
      (!save || (value.feedback_retained === true && value.feedback_reason === "supported") ||
        (value.feedback_retained === false && feedbackReasons.includes(String(value.feedback_reason)))) && matchesReview);
}
