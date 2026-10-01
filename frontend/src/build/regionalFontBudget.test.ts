// @vitest-environment node
import { expect, it } from "vitest";
import type { Manifest } from "vite";
import { describeWebBundle, WEB_LIMITS } from "./webBundle";

function fontBundle(count: number, size: number, prefix = "gml-han-cn-vf") {
  const fontNames = Array.from({ length: count }, (_, index) =>
    `assets/${prefix}-${String(index).padStart(2, "0")}-abcdefgh.woff`);
  const manifest: Manifest = {
    "index.html": { file: "assets/index-abcdefgh.js", isEntry: true,
      css: ["assets/index-abcdefgh.css"] }
  };
  const files = new Map<string, Uint8Array>([
    ["index.html", Buffer.from('<link rel="icon" href="/gmi-mark.svg"><link rel="stylesheet" href="/assets/index-abcdefgh.css"><script src="/assets/index-abcdefgh.js"></script>')],
    ["gmi-mark.svg", Buffer.from("<svg/>")],
    ["assets/index-abcdefgh.js", Buffer.from("export {}")],
    ["assets/index-abcdefgh.css", Buffer.from(fontNames.map(path => `@font-face{src:url("/${path}")}`).join("\n"))]
  ]);
  for (const name of fontNames) files.set(name, new Uint8Array(size));
  return { manifest, files };
}

it("admits a hash-bound regional font graph beyond the ordinary 8 MiB budget", () => {
  const { manifest, files } = fontBundle(10, WEB_LIMITS.fontFileBytes);
  const result = describeWebBundle("protected", manifest, files);
  expect(result.files).toHaveLength(14);
  expect(result.files.find(file => file.path.endsWith(".css"))?.imports).toHaveLength(10);
});
it.each([
  [19, WEB_LIMITS.fontFileBytes, "gml-han-cn-vf"],
  [1, WEB_LIMITS.fontFileBytes + 1, "gml-han-tw-vf"],
  [9, WEB_LIMITS.fontFileBytes, "other-font"],
  [9, WEB_LIMITS.fontFileBytes, "gml-han-tw-regular"]
])("rejects excessive or misclassified fonts: %s/%s/%s", (count, size, prefix) => {
  const { manifest, files } = fontBundle(count as number, size as number, prefix as string);
  expect(() => describeWebBundle("protected", manifest, files)).toThrow("Web build descriptor is invalid.");
});
