import { describe, expect, it } from "vitest";
import { resolveApplicationProfile } from "./applicationProfile";

const location = new URL("https://127.0.0.1:8443/?profile=local#protected");
describe("fixed public application profile", () => {
  it.each([undefined, "local"])("preserves explicit local compatibility for %s", (profile) => {
    expect(resolveApplicationProfile(profile, "http://localhost:8000", location)).toEqual({ kind: "local" });
  });
  it("uses only the startup setting and freezes the HTTPS origin", () => {
    const result = resolveApplicationProfile("protected", undefined, location);
    expect(result).toEqual({ kind: "protected", origin: "https://127.0.0.1:8443" });
    expect(Object.isFrozen(result)).toBe(true);
  });
  it.each(["", "Protected", " protected", false, null, 1])("rejects invalid profile %s", (profile) => {
    expect(() => resolveApplicationProfile(profile, undefined, location)).toThrow();
  });
  it.each(["https://other.test", "/", 0, null])("rejects protected API overrides %s", (base) => {
    expect(() => resolveApplicationProfile("protected", base, location)).toThrow();
  });
  it.each(["http://127.0.0.1:8443", "file:///tmp/test", "https://user:pass@127.0.0.1:8443"])("rejects unsafe location %s", (href) => {
    expect(() => resolveApplicationProfile("protected", undefined, new URL(href))).toThrow();
  });
});
