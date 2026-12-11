import { expect, it } from "vitest";
import { followupOutcome } from "./pairedStudyOutcome";

it.each([
  [195, 209, "cb248d08-1bc9-52b0-89c4-7f88c1059933", "f25d66028ab8d1a209a1ee47f33b5fd4d263b9b4fc676caae8c1f56aa7a04f93", 236644000],
  [201, 210, "0e7b11a8-317b-5ee6-a614-3cd5ca19698e", "8b271b55b62ade764fe352ac021bad63452a64440df878d2c0293897aec7c4c9", 242788000],
] as const)("binds comparison %i to its original and first transition", (ordinal, previewId, operation, request_sha256, cap) => {
  const parent_sha256 = "351dde0a57a799ab92d43ee32160001d86b7ee82ee3f07fd9b99b360b4165fec";
  const preview = { state: "prepared", ordinal: previewId, operation, request_sha256, parent_sha256 };
  expect(followupOutcome(preview)).toBe(true);
  expect(followupOutcome({ ...preview, request_sha256: "d".repeat(64) })).toBe(false);
  expect(followupOutcome({ ...preview, ordinal: 419 - previewId })).toBe(false);
  const request = { ordinal, operation, request_sha256, state: "reserved" };
  expect(followupOutcome(request)).toBe(true);
  expect(followupOutcome({ ...request, request_sha256: "f".repeat(64) })).toBe(false);
  const receipt = { ...request, state: "settled", parsed_sha256: parent_sha256, response_sha256: "b".repeat(64),
    actual_nano_usd: cap, verdict: "usable", next_ordinal: ordinal + 1 };
  expect(followupOutcome(receipt)).toBe(true);
  expect(followupOutcome({ ...receipt, next_ordinal: ordinal + 3 })).toBe(ordinal === 195);
  expect(followupOutcome({ ...receipt, next_ordinal: ordinal + 2 })).toBe(false);
  expect(followupOutcome({ ...receipt, actual_nano_usd: cap + 1 })).toBe(false);
  expect(followupOutcome({ ...receipt, verdict: "invalid" })).toBe(false);
  expect(followupOutcome({ ...receipt, hidden_content: "leak" })).toBe(false);
});

it("binds each preview to its report and the same accounting window", () => {
  const root = "4de97beffb1cb5be56af8e03aef38179000c8eafa1ceb8b7a56bba84294c1e58";
  const operations = ["add48c3b-f0c5-5c07-843c-02381e4d6f0e", "bd9b4cac-3399-55f6-8dd4-5037c2b9b490", "5450fdae-31b5-5792-bd71-926b4b46346e"];
  operations.forEach((operation, i) => {
    const preview = { ordinal: 91 + i, state: "prepared", operation, request_sha256: "a".repeat(64), parent_sha256: root };
    expect(followupOutcome(preview)).toBe(true);
    expect(followupOutcome({ ...preview, operation: operations[(i + 1) % 3] })).toBe(false);
    expect(followupOutcome({ ...preview, parent_sha256: "b".repeat(64) })).toBe(false);
  });
});

it("accepts only the approved branches and fee for the content review", () => {
  const hash = "c".repeat(64);
  const receipt = { ordinal: 73, operation: "add48c3b-f0c5-5c07-843c-02381e4d6f0e", state: "settled",
    request_sha256: hash, response_sha256: hash, parsed_sha256: hash, actual_nano_usd: 236644000,
    verdict: "usable", next_ordinal: 76 };
  expect(followupOutcome(receipt)).toBe(true);
  expect(followupOutcome({ ...receipt, next_ordinal: 74 })).toBe(true);
  expect(followupOutcome({ ...receipt, next_ordinal: 79 })).toBe(false);
  expect(followupOutcome({ ...receipt, actual_nano_usd: 236644001 })).toBe(false);
});
