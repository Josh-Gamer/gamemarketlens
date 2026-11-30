import { expect, it } from "vitest";
import { followupOutcome } from "./pairedStudyOutcome";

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
