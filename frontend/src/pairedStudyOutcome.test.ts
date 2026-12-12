import { describe, expect, it } from "vitest";
import { followupOutcome, pairedOutcome } from "./pairedStudyOutcome";

const h = "a".repeat(64);

describe.each([
  [261, 262, "373e561f-f791-58e1-8fbf-7976da9f90cd", "da7db1ffe48b4cad9481aaf633ac1e53c20a672994303f2a4377274a0e8c5c1c", "4491c8a5-b8a1-580f-931e-54cf8f90cbee"],
  [286, 274, "33d05999-2106-55c6-b71a-49cb9e939919", "ebd369b266baf57c6a50b98524cbe747678ba355d1be2f0a80be2248f8171560", "695599b7-98d7-5dd0-a613-b572abcaee4b"],
] as const)("held-out first reading preview %i", (preview, start, operation, request, final) => {
  it("requires a single matching source, request and operation", () => {
    const prepared = { ordinal: preview, state: "prepared", operation, request_sha256: request,
      parent_sha256: "d1aa176fe28d1c9123f91f38505afcfa2f5acc19ec0bd4782b08aa60f10d6980" };
    expect(followupOutcome(prepared)).toBe(true);
    expect(followupOutcome({ ...prepared, request_sha256: h })).toBe(false);
    expect(followupOutcome({ ...prepared, parent_sha256: h })).toBe(false);
    expect(followupOutcome({ ...prepared, ordinal: preview === 261 ? 286 : 261 })).toBe(false);
  });
  it("isolates the repair path and enforces the registered amount", () => {
    const first = { ordinal: start, state: "settled", operation, request_sha256: request,
      response_sha256: h, parsed_sha256: h, actual_nano_usd: 236_644_000, verdict: "usable", next_ordinal: start + 3 };
    expect(followupOutcome(first)).toBe(true);
    expect(followupOutcome({ ...first, next_ordinal: start + 2 })).toBe(false);
    expect(followupOutcome({ ...first, actual_nano_usd: 236_644_001 })).toBe(false);
    const last = { ...first, ordinal: start + 5, operation: final, next_ordinal: start + 8, actual_nano_usd: 242_788_000 };
    expect(followupOutcome(last)).toBe(true);
    expect(followupOutcome({ ...last, operation })).toBe(false);
    expect(followupOutcome({ ...last, next_ordinal: start + 9 })).toBe(false);
    expect(followupOutcome({ ...last, next_ordinal: null })).toBe(true);
  });
});

describe("saved Chinese reading correction", () => {
  const first = "aa56134a-dedd-59b7-9a99-1dc9cb8867cd", last = "ac42a116-e041-5c84-a19e-f7cf4ad2f55a";
  const settled = { state: "settled", ordinal: 249, operation: first, verdict: "usable",
    request_sha256: "a".repeat(64), response_sha256: "b".repeat(64), parsed_sha256: "c".repeat(64),
    actual_nano_usd: 255_076_000, next_ordinal: 250 };
  it("keeps a lost preview separate from the unspent recovery pair", () => {
    const operation = "06741c5d-71f3-5457-a464-762f1949a5b5";
    const request_sha256 = "ceca048b5133fc7bc66002dc209cc2af71f8544d823e46c1a699a5ecfdd0ac73";
    const preview = { state: "prepared", ordinal: 260, operation, request_sha256,
      parent_sha256: "80ca2c6a6a5a3ff972b515bcef51917df6762217e683a7ac5bce32974f2c86f2" };
    expect(followupOutcome(preview)).toBe(true);
    expect(followupOutcome({ ...preview, request_sha256: h })).toBe(false);
    expect(followupOutcome({ ...preview, ordinal: 257 })).toBe(false);
    const revision = { ...settled, ordinal: 258, operation, request_sha256, next_ordinal: 259 };
    expect(followupOutcome(revision)).toBe(true);
    expect(followupOutcome({ ...revision, next_ordinal: 256 })).toBe(false);
    const final = { ...settled, ordinal: 259, operation: "448e5ae6-fc53-5350-9b1e-bf4ff4d30dc1",
      actual_nano_usd: 242_788_000, next_ordinal: null };
    expect(followupOutcome(final)).toBe(true);
    expect(followupOutcome({ ...final, ordinal: 256 })).toBe(false);
    expect(followupOutcome({ ...final, actual_nano_usd: 242_788_001 })).toBe(false);
  });
  it("checks the earlier verified preview and both bound operations", () => {
    const preview = { state: "prepared", ordinal: 257, operation: "af60042a-61a2-56bb-9af5-2ab98fb05a36",
      request_sha256: "ceca048b5133fc7bc66002dc209cc2af71f8544d823e46c1a699a5ecfdd0ac73",
      parent_sha256: "a2ee48732a84f1b7f743b5eec294532e552b83496f4389c9c41deac96f8fb629" };
    expect(followupOutcome(preview)).toBe(true);
    expect(followupOutcome({ ...preview, request_sha256: h })).toBe(false);
    expect(followupOutcome({ ...preview, parent_sha256: h })).toBe(false);
    const revision = { ...settled, ordinal: 255, operation: preview.operation,
      request_sha256: preview.request_sha256, next_ordinal: 256 };
    expect(followupOutcome(revision)).toBe(true);
    expect(followupOutcome({ ...revision, next_ordinal: 253 })).toBe(false);
    const final = { ...settled, ordinal: 256, operation: "9ad5f48c-4a9e-5b15-ae78-3c47f995a968",
      actual_nano_usd: 242_788_000, next_ordinal: null };
    expect(followupOutcome(final)).toBe(true);
    expect(followupOutcome({ ...final, operation: last })).toBe(false);
    expect(followupOutcome({ ...final, actual_nano_usd: 242_788_001 })).toBe(false);
  });
  it("binds the continuation to its own two operations and requires the final", () => {
    const revision = { ...settled, ordinal: 252, operation: "81b65bd5-539c-5361-b56e-0e8e6a218259", next_ordinal: 253 };
    expect(followupOutcome(revision)).toBe(true);
    expect(followupOutcome({ ...revision, operation: first })).toBe(false);
    expect(followupOutcome({ ...revision, next_ordinal: null })).toBe(false);
    const final = { ...revision, ordinal: 253, operation: "d9e71fc5-3c75-564d-8f80-075f230bb944", next_ordinal: null, actual_nano_usd: 242_788_000 };
    expect(followupOutcome(final)).toBe(true);
    expect(followupOutcome({ ...final, actual_nano_usd: 242_788_001 })).toBe(false);
  });
  it("keeps the price review due even if the comparison revision withdraws", () => {
    expect(followupOutcome(settled)).toBe(true);
    expect(followupOutcome({ ...settled, next_ordinal: null })).toBe(false);
    expect(followupOutcome({ ...settled, actual_nano_usd: 255_076_001 })).toBe(false);
    const completed = { ...settled, ordinal: 250, operation: last, actual_nano_usd: 242_788_000, next_ordinal: null };
    expect(followupOutcome(completed)).toBe(true);
    expect(followupOutcome({ ...completed, actual_nano_usd: 242_788_001 })).toBe(false);
  });
  it("recognizes the preview only with its fixed operation and scope", () => {
    const quoted = { state: "prepared", ordinal: 251, operation: first, request_sha256: "d".repeat(64), parent_sha256: "46fe5a4bdf57f55ea8dff8e6ca049a667453070750995e08a9992d185e33cf3d" };
    expect(followupOutcome(quoted)).toBe(true);
    expect(followupOutcome({ ...quoted, operation: last })).toBe(false);
    expect(followupOutcome({ ...quoted, parent_sha256: "0".repeat(64) })).toBe(false);
  });
});

describe("bounded reviews before first delivery", () => {
  const vote = { state: "settled", ordinal: 231, operation: "8c4057be-f717-59d8-bc86-3f8e468b73f3",
    parsed_sha256: "a".repeat(64), response_sha256: "b".repeat(64),
    request_sha256: "c".repeat(64), actual_nano_usd: 300100, verdict: "usable" };

  it("can finish immediately or proceed to any remaining language with returned passages", () => {
    for (const next_ordinal of [null, 232, 234, 236])
      expect(followupOutcome({ ...vote, next_ordinal })).toBe(true);
    for (const next_ordinal of [229, 233, 237, 238])
      expect(followupOutcome({ ...vote, next_ordinal })).toBe(false);
    expect(followupOutcome({ ...vote, next_ordinal: null, actual_nano_usd: 242_788_001 })).toBe(false);
  });

  it("checks the bound preview and keeps an unusable receipt terminal", () => {
    const preview = { state: "prepared", ordinal: 247, operation: "b9c3f3d6-d3f4-5e9c-b865-563147d03cc1",
      request_sha256: "b".repeat(64), parent_sha256: "ca46838dc3ac5d1126a15496b2bb2b31db12d2baed5d7ac575dac1ca249d2214" };
    expect(followupOutcome(preview)).toBe(true);
    expect(followupOutcome({ ...preview, ordinal: 248 })).toBe(false);
    expect(followupOutcome({ ...vote, verdict: "invalid", next_ordinal: null })).toBe(true);
    expect(followupOutcome({ ...vote, verdict: "invalid", next_ordinal: 232 })).toBe(false);
  });
});
const common = { ordinal: 20, operation: "00000000-0000-0000-0000-000000000001", request_sha256: h };
const settled = { ...common, state: "settled", actual_nano_usd: 10200, provider_status: "completed",
  parsed_sha256: h, response_sha256: h, next_ordinal: null };
const edition = (language: string) => ({ language, edition_sha256: h, units: [] });
const arm = { en: edition("en"), "zh-CN": edition("zh-CN"), "zh-TW": edition("zh-TW") };

describe("paired trial outcomes", () => {
  it("binds the single farm final to its capped receipt and distinguishes an omitted passage", () => {
    const final = { ...settled, ordinal: 171, operation: "b41e0395-00b0-5625-a824-8e40594efa8c", verdict: "usable", retained: true };
    expect(followupOutcome(final)).toBe(true);
    expect(followupOutcome({ ...final, retained: false })).toBe(true);
    expect(followupOutcome({ ...final, actual_nano_usd: 242788001 })).toBe(false);
    expect(followupOutcome({ ...final, operation: common.operation })).toBe(false);
    expect(followupOutcome({ ...final, verdict: "invalid" })).toBe(false);
    const { retained: _reading, ...invalid } = final;
    expect(followupOutcome({ ...invalid, verdict: "invalid" })).toBe(true);
    expect(followupOutcome({ ...final, ordinal: 172 })).toBe(false);
  });
  it("binds the two Factorio analyses to one language, one operation and its own charge", () => {
    const row = { ...settled, ordinal: 176, operation: "5d6b54a4-4d00-5a12-b7ac-e2a46f3f24ac",
      verdict: "usable", accepted: ["f-supported-core", "f-player-contrast"] };
    expect(followupOutcome(row)).toBe(true);
    expect(followupOutcome({ ...row, ordinal: 177 })).toBe(false);
    expect(followupOutcome({ ...row, accepted: ["f-supported-core", "f-supported-core"] })).toBe(false);
    expect(followupOutcome({ ...row, actual_nano_usd: 242_788_001 })).toBe(false);
    expect(followupOutcome({ ...row, accepted: [] })).toBe(true);
  });
  it("binds each saved-report stage to its operation, branch and fee ceiling", () => {
    const review = { ...settled, ordinal: 13, operation: "9de92f27-67fe-500c-a09e-5712dc7914da", verdict: "usable", next_ordinal: 14 };
    expect(followupOutcome(review)).toBe(true);
    expect(followupOutcome({ ...review, next_ordinal: 16 })).toBe(true);
    expect(followupOutcome({ ...review, next_ordinal: 18 })).toBe(false);
    expect(followupOutcome({ ...review, operation: common.operation })).toBe(false);
    expect(followupOutcome({ ...review, actual_nano_usd: 236_644_001 })).toBe(false);
  });
  it("requires an attributable second-game result and the original locations in every language", () => {
    const locations = Object.fromEntries(Array.from({ length: 23 }, (_, index) =>
      ["claim-" + index, { action: "exclude", reason: "outside scope" }]));
    const final = { locations };
    const baseline = arm;
    const review = { first_review: { decisions: locations, errors: {} }, final: { en: final, "zh-CN": final, "zh-TW": final } };
    const value = { ...settled, ordinal: 33, operation: "3293cce3-d174-54b7-aaeb-d612c4074381",
      verdict: "usable", editions: { baseline, candidate: { en: {}, "zh-CN": {}, "zh-TW": {} } }, review };
    expect(followupOutcome(value)).toBe(true);
    const corrected = { ...value, ordinal: 37, operation: "a8f63488-eb67-55f2-8268-cfef8f27081e" };
    expect(followupOutcome(corrected)).toBe(true);
    expect(followupOutcome({ ...corrected, actual_nano_usd: 236_644_001 })).toBe(false);
    expect(followupOutcome({ ...corrected, review: { ...review, final: { en: final } } })).toBe(false);
    const first = { ...settled, ordinal: 34, operation: "9a1c65dd-3b3f-5709-bed5-5440c38a264f",
      request_sha256: "c9ffee479c528ef02a342094790d578312f20e3fe88600589ed6155f972e8afd",
      verdict: "usable", next_ordinal: 35 };
    expect(followupOutcome(first)).toBe(true);
    expect(followupOutcome({ ...first, next_ordinal: 36 })).toBe(false);
    expect(followupOutcome({ ...first, request_sha256: h })).toBe(false);
    expect(followupOutcome({ ...value, operation: common.operation })).toBe(false);
    expect(followupOutcome({ ...value, review: { ...review, final: { ...review.final, "zh-TW": { locations: {} } } } })).toBe(false);
    expect(followupOutcome({ ...value, actual_nano_usd: 236_644_001 })).toBe(false);
  });
  it("binds Factorio reservations and the optional rewrite to their own stage", () => {
    const start = { ...settled, ordinal: 38, operation: "142a1c3b-5c84-53dd-821c-d3cdce5bb406",
      request_sha256: "7b3272f72544a59141f0f8941cd90a01ddbf76cb3011e2a82ef4f1122665bc22", verdict: "usable", next_ordinal: 39 };
    expect(followupOutcome(start)).toBe(true);
    expect(followupOutcome({ ...start, request_sha256: h })).toBe(false);
    const review = { ...settled, ordinal: 43, operation: "1acf7e15-4ad1-5041-9f7a-4b08916a14a2", verdict: "usable" };
    for (const next_ordinal of [44, 46, 47, 48]) expect(followupOutcome({ ...review, next_ordinal })).toBe(true);
    expect(followupOutcome({ ...review, next_ordinal: 45 })).toBe(false);
  });
  it("pins the Hollow Knight original and permits one optional rewrite", () => {
    const start = { ...settled, ordinal: 49, operation: "5306b3bc-9fe6-5706-948a-2dc578aa22d3",
      request_sha256: "ffa3a960200d5c76ca5865940dc8d5611d24111e19ad434bcf12c8aa21a5a68a", verdict: "usable", next_ordinal: 50 };
    expect(followupOutcome(start)).toBe(true);
    expect(followupOutcome({ ...start, request_sha256: h })).toBe(false);
    const review = { ...settled, ordinal: 54, operation: "142a1e19-e626-5ff0-b8bc-ad24d9009831", verdict: "usable" };
    for (const next_ordinal of [55, 57, 58, 59]) expect(followupOutcome({ ...review, next_ordinal })).toBe(true);
    expect(followupOutcome({ ...review, next_ordinal: 56 })).toBe(false);
  });
  it("binds the new English preview and refuses to advance with missing decisions", () => {
    const operation = "65c119e0-c777-5e17-a75c-49314f40e9a1";
    const preview = { state: "prepared", ordinal: 63, operation, request_sha256: h,
      parent_sha256: "d06c5fb7ddf028151801b18d8cfc1ff5ce6178299db2cdf9bf9be5853721941a" };
    expect(followupOutcome(preview)).toBe(true);
    expect(followupOutcome({ ...preview, parent_sha256: h })).toBe(false);
    const locations = Object.fromEntries(Array.from({ length: 40 }, (_, i) =>
      [String(i), { action: "exclude", reason: "outside section" }]));
    const decisions = Object.fromEntries(Object.keys(locations).slice(0, 38).map(k => [k, { action: "omit" }]));
    const value = { ...settled, operation, ordinal: 60, next_ordinal: 61, verdict: "usable",
      actual_nano_usd: 242_788_000, language_final: { locations, decisions, invalid: {} }, published: {} };
    expect(followupOutcome(value)).toBe(true);
    expect(followupOutcome({ ...value, actual_nano_usd: 242_788_001 })).toBe(false);
    expect(followupOutcome({ ...value, next_ordinal: 62 })).toBe(false);
    expect(followupOutcome({ ...value, language_final: { locations, decisions: {}, invalid: {} } })).toBe(false);
    const repair = { ...value, operation: "f5f8a4d7-abaa-5bcc-9aa9-bb367cf7f5a1", ordinal: 64, next_ordinal: 65 };
    expect(followupOutcome(repair)).toBe(true);
    expect(followupOutcome({ ...repair, next_ordinal: 66 })).toBe(false);
    expect(followupOutcome({ ...repair, operation })).toBe(false);
    expect(followupOutcome({ ...repair, language_final: { locations, decisions: {}, invalid: {} } })).toBe(false);
    expect(followupOutcome({ ...preview, operation: repair.operation, ordinal: 67,
      parent_sha256: "9bebed7de42ea1f536b79b3401776477423aa46a6bcd9af8646556aa76b55add" })).toBe(true);
  });
  it.each([
    [68, "zh-TW", "9c46a0a3-f7ab-5c4f-8cab-16d68494b9f1", "32ac8611b3711fdd95ef7ec7522298ef12f705401bf7b7a6153b37d8ac35427d"],
    [70, "zh-CN", "b19eba7b-c110-5de5-98a8-88647caf46da", "c29ebf1b48fb9499273a625982780c4bff17d744a33f174b815f313b3fcd594c"],
  ] as const)("binds final %i to its own edition", (ordinal, language, operation, parent) => {
    const preview = { ordinal: ordinal + 1, operation, state: "prepared", request_sha256: h, parent_sha256: parent };
    expect(followupOutcome(preview)).toBe(true);
    expect(followupOutcome({ ...preview, parent_sha256: h })).toBe(false);
    const locations = Object.fromEntries(Array.from({ length: 40 }, (_, i) =>
      [String(i), { action: "exclude", reason: "Insufficient evidence" }]));
    const decisions = Object.fromEntries(Object.keys(locations).slice(0, 38).map(k => [k, { action: "omit" }]));
    const value = { ...settled, operation, ordinal, verdict: "usable",
      editions: { baseline: arm, candidate: { [language]: {} } },
      review: { first_review: { decisions: locations, errors: {} },
        final: { [language]: { decisions, locations, invalid: {} } } } };
    expect(followupOutcome(value)).toBe(true);
    if (language === "zh-TW") {
      const repair = { ...value, ordinal: 72, operation: "30fcecf9-42b0-5a04-a948-6446c1640542",
        request_sha256: "70d115c0ca75bffe6f8264ff21eb8c0f6a256edc294d501d3b7c139f65c0aba4" };
      expect(followupOutcome(repair)).toBe(true);
      expect(followupOutcome({ ...repair, request_sha256: h })).toBe(false);
      expect(followupOutcome({ ...repair, next_ordinal: 73 })).toBe(false);
      expect(followupOutcome({ ...repair, actual_nano_usd: 242_788_001 })).toBe(false);
    }
    expect(followupOutcome({ ...value, next_ordinal: ordinal + 1 })).toBe(false);
    expect(followupOutcome({ ...value, actual_nano_usd: 242_788_001 })).toBe(false);
    expect(followupOutcome({ ...value, editions: { ...value.editions, candidate: { "zh-CN": {}, "zh-TW": {} } } })).toBe(false);
    expect(followupOutcome({ ...value, review: { ...value.review, final: {
      [language]: { decisions: {}, locations, invalid: {} } } } })).toBe(false);
  });
  it("binds one literal comparison to the rejection and keeps a second rejection visible", () => {
    const operation = "2d363fed-0778-547e-a395-214acb459365";
    const preview = { state: "prepared", ordinal: 194, operation, request_sha256: h, parent_sha256: "501059a12a840fb69b7643ad3aca81bd868325e73c0e2a8a891e435d71d309ef" };
    expect(followupOutcome(preview)).toBe(true);
    expect(followupOutcome({ ...preview, ordinal: 192 })).toBe(false);
    const review = { old_final: 191, old_response_sha256: "3d7706d8189bc7f23aa77f9dfca52623aab0e73e33a68ba35dc80cdd2bd329bc",
      untouched_count: 26, untouched_sha256: h, decisions_sha256: h };
    const row = { ...settled, ordinal: 193, operation, verdict: "usable", review,
      feedback_retained: false, feedback_reason: "unsupported", actual_nano_usd: 242_788_000 };
    expect(followupOutcome(row)).toBe(true);
    expect(followupOutcome({ ...row, feedback_retained: true, feedback_reason: "supported" })).toBe(true);
    expect(followupOutcome({ ...row, review: { ...review, old_final: 154 } })).toBe(false);
    expect(followupOutcome({ ...row, actual_nano_usd: 242_788_001 })).toBe(false);
  });
  it("binds the full Steam rendering to the abridged vote without charging its preview", () => {
    const operation = "83175d01-8db6-5292-a5b5-89a2358f7c32";
    const preview = { state: "prepared", ordinal: 192, operation, request_sha256: h, parent_sha256: "58dac701bc542ccb8ddf47c8f5efe766635968a21a8eaadde482745b181cbf73" };
    expect(followupOutcome(preview)).toBe(true);
    expect(followupOutcome({ ...preview, parent_sha256: h })).toBe(false);
    const review = { old_final: 154, old_response_sha256: "fbf23e8e2f5f3fc6a9234ddfa6c12d71c522c2dd7891ed937630865ae27f0e19", untouched_count: 26,
      untouched_sha256: h, decisions_sha256: h };
    const row = { ...settled, ordinal: 191, operation, verdict: "usable", review,
      feedback_retained: true, feedback_reason: "supported", actual_nano_usd: 242_788_000 };
    expect(followupOutcome(row)).toBe(true);
    expect(followupOutcome({ ...row, feedback_retained: false, feedback_reason: "missing_qualification" })).toBe(true);
    expect(followupOutcome({ ...row, review: { ...review, old_final: 150 } })).toBe(false);
    expect(followupOutcome({ ...row, review: { ...review, untouched_count: 25 } })).toBe(false);
    expect(followupOutcome({ ...row, actual_nano_usd: 242_788_001 })).toBe(false);
  });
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
  it("checks the two corrected Factorio finals against their own language and single target", () => {
    const operations = ["d3378464-5e66-5b24-a5c7-ee81dfd9bc4a", "c149308d-61d5-5e89-8450-5b5689b28ffa"];
    for (const [i, operation] of operations.entries()) {
      const preview = { ordinal: 187 + i, operation, state: "prepared", request_sha256: h,
        parent_sha256: "aec0a0ec4834b5f1c349f770d2fc4a7f80358ec17476426ef4d2653029e53cf5" };
      expect(followupOutcome(preview)).toBe(true);
      expect(followupOutcome({ ...preview, operation: operations[1-i] })).toBe(false);
      const row = { ...settled, ordinal: 185 + i, operation, verdict: "usable",
        next_ordinal: null, accepted: ["f-player-contrast"] };
      expect(followupOutcome(row)).toBe(true);
      expect(followupOutcome({ ...row, accepted: ["f-supported-core"] })).toBe(false);
      expect(followupOutcome({ ordinal: 189 + i, operation, state: "prepared", accepted: false,
        reasons: { "f-player-contrast": "revise_overstatement" } })).toBe(true);
    }
  });
  it("separates current stages, final editions and partial evidence", () => {
    expect(pairedOutcome({ ...common, state: "reserved" })).toBe(true);
    expect(pairedOutcome({ ...settled, verdict: "revise", next_ordinal: 21 })).toBe(true);
    expect(pairedOutcome({ ...settled, verdict: "invalid", next_ordinal: 21 })).toBe(false);
    expect(pairedOutcome({ ...settled, verdict: "invalid", partial_editions: { baseline: arm, candidate: {} } })).toBe(true);
    expect(pairedOutcome({ ...settled, verdict: "usable", review: {}, editions: { baseline: arm, candidate: arm } })).toBe(true);
  });
  it("requires a settled location for every retained or duplicate reader item", () => {
    const original = { unit_id: "original", section: "feedback", support: ["fact"], contrary: [], draft: "One player" };
    const locations = Object.fromEntries(Array.from({ length: 27 }, (_, i) =>
      ["excluded" + i, { action: "exclude", reason: "outside section" }]));
    const review = { en: { ...locations, original: { action: "retain", section: "feedback" },
      alternate: { action: "duplicate", section: "feedback", retained: "original" } } };
    const value = { ...settled, ordinal: 19, operation: "6d10aa30-574f-5dab-8aca-c3ee8473f483",
      request_sha256: "4e14cb35f9cb6d7e201f698e06a4ab48b603e8f803d4d3f5e9735c181462d6d1",
      verdict: "usable", review, editions: { en: { original } } };
    expect(followupOutcome(value)).toBe(true);
    expect(followupOutcome({ ...value, editions: { en: {} } })).toBe(false);
    expect(followupOutcome({ ...value, review: { "zh-CN": review.en } })).toBe(false);
    expect(followupOutcome({ ...value, request_sha256: h })).toBe(false);
    expect(followupOutcome({ ...value, next_ordinal: 20 })).toBe(false);
    for (const [ordinal, operation, request, lang] of [
      [22, "c9a8ca0b-ecbb-544c-8fe2-c85bd8b08552", "7fae8e74de358e61fb57b90f2c06db9fd0355a97b7ec97fe77425008e2f14e23", "zh-CN"],
      [23, "aea42a76-501b-5b66-929c-6375670ea65f", "654c6549f38b4d98e9f03adb59843275a1442246c26c346f76685d430fc0973c", "zh-TW"],
    ] as const) {
      const item = { ...value, ordinal, operation, request_sha256: request,
        review: { [lang]: review.en }, editions: { [lang]: { original } } };
      expect(followupOutcome(item)).toBe(true);
      expect(followupOutcome({ ...item, review })).toBe(false);
    }
  });
  it("keeps the two post-review operations and their budgets distinct", () => {
    const rewrite = { ...settled, ordinal: 9, verdict: "usable", next_ordinal: 10,
      request_sha256: "06f789dd113f4a04f14135c2cd97ff9ab049175161e38dde49e2a667f929535d",
      operation: "d5bbefae-ee82-5a70-9b74-64c4aebada78" };
    expect(followupOutcome(rewrite)).toBe(true);
    expect(followupOutcome({ ...rewrite, actual_nano_usd: 247_396_001 })).toBe(false);
    expect(followupOutcome({ ...rewrite, request_sha256: h })).toBe(false);
    expect(followupOutcome({ ...rewrite, next_ordinal: 11 })).toBe(false);
    const review = { ...settled, ordinal: 10, verdict: "usable",
      operation: "0b6a24ee-b0c9-5420-b8d2-0ffc02f59caf", editions: {}, review: {} };
    expect(followupOutcome(review)).toBe(false);
    expect(followupOutcome({ ...review, state: "reserved" })).toBe(true);
  });
  it("rejects malformed editions, excessive exposure and legacy receipt shape", () => {
    expect(pairedOutcome({ ...settled, verdict: "usable", review: {},
      editions: { baseline: arm, candidate: { ...arm, en: arm["zh-CN"] } } })).toBe(false);
    expect(pairedOutcome({ ...settled, verdict: "usable", next_ordinal: 22, actual_nano_usd: 255076001 })).toBe(false);
    expect(pairedOutcome({ ordinal: 20, operation: common.operation, state: "reserved" })).toBe(false);
  });
});
