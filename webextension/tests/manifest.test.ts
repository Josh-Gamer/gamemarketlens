import { readFileSync } from "node:fs";

import { describe, expect, it } from "vitest";

const root = new URL("../", import.meta.url);
const production = JSON.parse(readFileSync(new URL("manifests/chromium/manifest.json", root), "utf8"));
const acceptance = JSON.parse(readFileSync(new URL("manifests/chromium-test/manifest.json", root), "utf8"));

const icons = {
  "16": "icons/gmi-mark-16.png",
  "32": "icons/gmi-mark-32.png",
  "48": "icons/gmi-mark-48.png",
  "128": "icons/gmi-mark-128.png"
};

const forbidden = [
  "tabs", "cookies", "history", "storage", "webRequest", "declarativeNetRequest",
  "nativeMessaging", "downloads", "clipboardRead", "clipboardWrite"
];

function pngChunks(buffer: Buffer): string[] {
  const chunks: string[] = [];
  let offset = 8;
  while (offset + 12 <= buffer.length) {
    const length = buffer.readUInt32BE(offset);
    const type = buffer.toString("ascii", offset + 4, offset + 8);
    chunks.push(type);
    offset += length + 12;
    if (type === "IEND") break;
  }
  return chunks;
}

describe("Chromium manifest contract", () => {
  it.each([["production", production], ["acceptance", acceptance]])(
    "%s retains the exact permission ceiling",
    (_label, manifest) => {
      expect(manifest.manifest_version).toBe(3);
      expect(manifest.version).toBe("0.1.0");
      expect(manifest.permissions).toEqual(["activeTab", "scripting"]);
      expect(manifest.optional_host_permissions).toEqual([
        "http://127.0.0.1:5173/*", "https://g18f.localhost:8443/*",
        ...(_label === "production" ? ["https://gamemarketlens.com/*"] : [])
      ]);
      expect(manifest.icons).toEqual(icons);
      expect(manifest.action).toEqual({ default_popup: "popup.html", default_icon: icons });
      expect(manifest.background).toEqual({ service_worker: "assets/worker.js", type: "module" });
      expect(forbidden.every((permission) => !manifest.permissions.includes(permission))).toBe(true);
      expect(JSON.stringify(manifest)).not.toContain("<all_urls>");
      expect(JSON.stringify(manifest)).not.toContain("store.steampowered.com");
      expect(manifest).not.toHaveProperty("content_scripts");
      expect(manifest).not.toHaveProperty("externally_connectable");
    }
  );

  it("labels the test-only package without changing production identity", () => {
    expect(production.name).toBe("GameMarketLens — Steam Page Handoff");
    expect(acceptance.name).toBe("GameMarketLens — Steam Page Handoff — Offline Acceptance Harness");
  });

  it.each([16, 32, 48, 128])(
    "validates the repository-owned %i-pixel source icon",
    (dimension) => {
      const png = readFileSync(new URL(`icons/gmi-mark-${dimension}.png`, root));
      expect([...png.subarray(0, 8)]).toEqual([137, 80, 78, 71, 13, 10, 26, 10]);
      expect(png.toString("ascii", 12, 16)).toBe("IHDR");
      expect(png.readUInt32BE(16)).toBe(dimension);
      expect(png.readUInt32BE(20)).toBe(dimension);
      const chunks = pngChunks(png);
      expect(chunks[0]).toBe("IHDR");
      expect(chunks.at(-1)).toBe("IEND");
      expect(chunks).not.toEqual(expect.arrayContaining([
        "tEXt", "zTXt", "iTXt", "tIME", "eXIf"
      ]));
    }
  );
});
