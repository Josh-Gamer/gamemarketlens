import { readFileSync } from "node:fs";

import { describe, expect, it } from "vitest";

const root = new URL("../", import.meta.url);
const production = JSON.parse(readFileSync(new URL("manifests/chromium/manifest.json", root), "utf8"));
const acceptance = JSON.parse(readFileSync(new URL("manifests/chromium-test/manifest.json", root), "utf8"));

const forbidden = [
  "tabs", "cookies", "history", "storage", "webRequest", "declarativeNetRequest",
  "nativeMessaging", "downloads", "clipboardRead", "clipboardWrite"
];

describe("Chromium manifest contract", () => {
  it.each([["production", production], ["acceptance", acceptance]])(
    "%s retains the exact permission ceiling",
    (_label, manifest) => {
      expect(manifest.manifest_version).toBe(3);
      expect(manifest.version).toBe("0.1.0");
      expect(manifest.permissions).toEqual(["activeTab", "scripting"]);
      expect(manifest.optional_host_permissions).toEqual(["http://127.0.0.1:5173/*"]);
      expect(manifest.action).toEqual({ default_popup: "popup.html" });
      expect(manifest.background).toEqual({ service_worker: "assets/worker.js", type: "module" });
      expect(forbidden.every((permission) => !manifest.permissions.includes(permission))).toBe(true);
      expect(JSON.stringify(manifest)).not.toContain("<all_urls>");
      expect(JSON.stringify(manifest)).not.toContain("store.steampowered.com");
      expect(manifest).not.toHaveProperty("content_scripts");
      expect(manifest).not.toHaveProperty("externally_connectable");
    }
  );

  it("labels the test-only package without changing production identity", () => {
    expect(production.name).toBe("GMI Steam Page Handoff");
    expect(acceptance.name).toContain("Offline Acceptance Harness");
  });
});