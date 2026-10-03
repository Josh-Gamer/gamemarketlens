import { describe, expect, it } from "vitest";
import { decimalLabel, moneyLabel, originalScoreLabel, percentLabel, scoreLabel } from "./format";

describe("canonical-value and supplier-format display boundaries", () => {
  it.each([
    ["87", "x%", "87%"], ["87.50", "x.x %", "87.50%"],
    ["4", "x.5/5 stars", "4 /5 stars"], ["4", "x / 5", "4 / 5"],
    ["9.1", "x.x/10.0", "9.1 /10.0"], ["0", "x%", "0%"],
    ["4", "Custom x label", "4 Custom x label"], ["4", "x + 5", "4 x + 5"],
    ["4", "x / 10 points", "4 x / 10 points"], [null, "x%", "Unknown x%"],
    ["4", null, "4 Scale unknown"], [null, null, "Unknown Scale unknown"]
  ])("keeps the verdict and exact units for %s / %s", (score, format, expected) => {
    expect(originalScoreLabel(score, format)).toBe(expected);
  });
  it("localizes absent values without inventing a score or scale", () => {
    expect(originalScoreLabel(null, null, "未知", "评分量表未知")).toBe("未知 评分量表未知");
  });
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
