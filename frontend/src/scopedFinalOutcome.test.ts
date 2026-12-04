import { describe, expect, it } from "vitest";
import { followupOutcome } from "./pairedStudyOutcome";

const operation = "ea144922-aefe-560a-8937-985dc031b195";
const hash = "c".repeat(64);
const theme = "claim-9a45a6facd06", strength = "claim-31891e7c7d91", ref = "fact-3703283a7ca6";
const review = {
  old_final: 78, old_response_sha256: "c700950028112106296bf57ed607f30b406e19fa420138e0cdf422010487a9d9",
  untouched_count: 8, untouched_sha256: hash,
  decisions: Object.fromEntries([theme, strength].map(key => [key, { action: "accept", reason: "supported",
    explanation: "This is one player's account.", evidence_ids: [ref], duplicate_of: null }])),
  errors: {},
  locations: { [theme]: { action: "retain", section: "player_feedback_themes" },
    [strength]: { action: "duplicate", retained: theme, section: "player_feedback_themes" } },
  retained: { [theme]: { section: "player_feedback_themes", text: "Fixture story.", sha256: hash,
    evidence: [ref], credit: "一位 Steam 玩家的評論" } },
};
const settled = { operation, ordinal: 114, state: "settled", provider_status: "completed",
  actual_nano_usd: 32000, response_sha256: hash, request_sha256: hash, parsed_sha256: hash, verdict: "usable", next_ordinal: null, review };

it("reads one save-feedback decision and requires an explicit retention outcome", () => {
  const scoped = { ...settled, ordinal: 154, operation: "563e5d55-ecf0-54dd-83dd-690981f574fa",
    feedback_retained: false, feedback_reason: "missing_qualification", review: { old_final: 150,
      old_response_sha256: "c18e2ccb38d71d5c5d581550e6c24f669285b6746e562761bd114b4b67001bc5",
      untouched_count: 26, untouched_sha256: hash, decisions_sha256: hash } };
  expect(followupOutcome(scoped)).toBe(true);
  expect(followupOutcome({ ...scoped, feedback_retained: true, feedback_reason: "supported" })).toBe(true);
  expect(followupOutcome({ ...scoped, feedback_retained: undefined })).toBe(false);
  expect(followupOutcome({ ...scoped, review: { ...scoped.review, old_final: 132 } })).toBe(false);
});

describe("the four scoped language finals", () => {
  it("binds the no-charge preview and each paid result to its own operation", () => {
    const preview = { operation, ordinal: 118, state: "prepared", request_sha256: hash,
      parent_sha256: "4149aae540de40b6ded15fefb463627ef88ce3159fab5e79eaf41def26a65af4" };
    expect(followupOutcome(preview)).toBe(true);
    expect(followupOutcome({ ...preview, ordinal: 115 })).toBe(false);
    expect(followupOutcome({ ...preview, parent_sha256: hash })).toBe(false);
    expect(followupOutcome(settled)).toBe(true);
    expect(followupOutcome({ ...settled, actual_nano_usd: 242_788_001 })).toBe(false);
    expect(followupOutcome({ ...settled, ordinal: 111 })).toBe(false);
    expect(followupOutcome({ ...settled, next_ordinal: 115 })).toBe(false);
  });
  it("requires the printed destination and the same original source for a duplicate", () => {
    expect(followupOutcome({ ...settled, review: { ...review, retained: {} } })).toBe(false);
    expect(followupOutcome({ ...settled, review: { ...review, retained: {
      [theme]: { ...review.retained[theme], evidence: ["fact-from-another-report"] },
    } } })).toBe(false);
    expect(followupOutcome({ ...settled, review: { ...review, old_final: 84 } })).toBe(false);
  });
});
