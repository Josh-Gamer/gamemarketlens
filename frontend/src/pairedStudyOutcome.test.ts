import { describe, expect, it } from "vitest";
import { followupOutcome, pairedOutcome } from "./pairedStudyOutcome";

const h = "a".repeat(64);
const common = { ordinal: 20, operation: "00000000-0000-0000-0000-000000000001", request_sha256: h };
const settled = { ...common, state: "settled", actual_nano_usd: 10200, provider_status: "completed",
  parsed_sha256: h, response_sha256: h, next_ordinal: null };
const edition = (language: string) => ({ language, edition_sha256: h, units: [] });
const arm = { en: edition("en"), "zh-CN": edition("zh-CN"), "zh-TW": edition("zh-TW") };

describe("paired trial outcomes", () => {
  it("checks the linked preview and the outcome when no body items survive", () => {
    const preview = { ...common, ordinal: 0, state: "prepared", parent_sha256: h };
    expect(followupOutcome(preview)).toBe(true);
    expect(pairedOutcome(preview)).toBe(false);
    expect(followupOutcome({ ...preview, parent_sha256: null })).toBe(false);
    expect(followupOutcome({ ...settled, ordinal: 8, verdict: "usable", next_ordinal: 9 })).toBe(false);
    const votes = Object.fromEntries(Array.from({ length: 19 }, (_, i) => [i, { action: "omit" }]));
    const noContent = { ...settled, ordinal: 2, verdict: "usable", review: { content_decisions: votes },
      editions: { baseline: arm, candidate: {} } };
    expect(followupOutcome(noContent)).toBe(true);
    votes[1] = { action: "accept" };
    expect(followupOutcome(noContent)).toBe(false);
  });
  it("separates current stages, final editions and partial evidence", () => {
    expect(pairedOutcome({ ...common, state: "reserved" })).toBe(true);
    expect(pairedOutcome({ ...settled, verdict: "revise", next_ordinal: 21 })).toBe(true);
    expect(pairedOutcome({ ...settled, verdict: "invalid", next_ordinal: 21 })).toBe(false);
    expect(pairedOutcome({ ...settled, verdict: "invalid", partial_editions: { baseline: arm, candidate: {} } })).toBe(true);
    expect(pairedOutcome({ ...settled, verdict: "usable", review: {}, editions: { baseline: arm, candidate: arm } })).toBe(true);
  });
  it("rejects wrong language, excessive exposure and legacy receipt shape", () => {
    expect(pairedOutcome({ ...settled, verdict: "usable", review: {},
      editions: { baseline: arm, candidate: { ...arm, en: arm["zh-CN"] } } })).toBe(false);
    expect(pairedOutcome({ ...settled, verdict: "usable", next_ordinal: 22, actual_nano_usd: 255076001 })).toBe(false);
    expect(pairedOutcome({ ordinal: 20, operation: common.operation, state: "reserved" })).toBe(false);
  });
});
