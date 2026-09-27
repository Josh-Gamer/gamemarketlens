import { describe, expect, it } from "vitest";
import { decimalLabel, moneyLabel, percentLabel, scoreLabel } from "./format";

describe("canonical-value display boundaries", () => {
  it("keeps unknowns distinct from a measured zero", () => {
    expect(scoreLabel(null)).toBe("Unknown");
    expect(percentLabel(undefined)).toBe("Unknown");
    expect(percentLabel("0")).toBe("0.0%");
    expect(moneyLabel(null, "USD")).toBe("Unknown");
    expect(moneyLabel("0", "USD")).toBe("USD 0.00");
  });
  it("rounds supplier decimal strings without IEEE-754 loss or changing the original", () => {
    const original = "9007199254740993.995";
    expect(moneyLabel(original, "USD")).toBe("USD 9007199254740994.00");
    expect(original).toBe("9007199254740993.995");
    expect(decimalLabel("1.005", 2)).toBe("1.01");
    expect(decimalLabel("99.95", 1)).toBe("100.0");
  });
  it("does not give malformed values plausible numbers or units", () => {
    expect(percentLabel("NaN")).toBe("Unknown");
    expect(scoreLabel("1e2")).toBe("Unknown");
    expect(moneyLabel("3.1", "unconfirmed")).toBe("Unknown");
  });
});
