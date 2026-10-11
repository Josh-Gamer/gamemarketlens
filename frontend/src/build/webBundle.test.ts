// @vitest-environment node
import { createHash } from "node:crypto";
import { describe, expect, it } from "vitest";
import type { Manifest } from "vite";
import { describeWebBundle, isWebFile, WEB_LIMITS } from "./webBundle";

function fixture() {
  const manifest: Manifest = {
    "index.html": { file: "assets/index-abcdefgh.js", isEntry: true,
      css: ["assets/index-abcdefgh.css"], dynamicImports: ["src/RecentReportsEntry.tsx"] },
    "src/RecentReportsEntry.tsx": { file: "assets/RecentReportsEntry-abcdefgh.js",
      isDynamicEntry: true, css: ["assets/RecentReportsEntry-abcdefgh.css"] }
  };
  const files = new Map<string, Uint8Array>([
    ["index.html", Buffer.from('<link rel="icon" href="/gmi-mark.svg"><link rel="stylesheet" href="/assets/index-abcdefgh.css"><script type="module" src="/assets/index-abcdefgh.js"></script>')],
    ["gmi-mark.svg", Buffer.from("<svg/>")],
    ["assets/index-abcdefgh.js", Buffer.from('import("./RecentReportsEntry-abcdefgh.js")')],
    ["assets/index-abcdefgh.css", Buffer.from("body{margin:0}")],
    ["assets/RecentReportsEntry-abcdefgh.js", Buffer.from("export const recent = true;")],
    ["assets/RecentReportsEntry-abcdefgh.css", Buffer.from("main{display:block}")]
  ]);
  return { manifest, files };
}

describe("same-build Web descriptor", () => {
  it.each(["local", "protected"])("binds the actual %s profile, every byte and lazy dependency", profile => {
    const { manifest, files } = fixture();
    const before = [...files].map(([path, bytes]) => [path, Buffer.from(bytes)]);
    const descriptor = describeWebBundle(profile, manifest, files);
    expect(descriptor).toMatchObject({ schema_version: 1, profile, base: "/", entry: "index.html" });
    expect(descriptor.files.map(file => file.path)).toEqual([...files.keys()].sort());
    for (const file of descriptor.files) {
      expect(file.bytes).toBe(files.get(file.path)!.byteLength);
      expect(file.sha256).toBe(createHash("sha256").update(files.get(file.path)!).digest("hex"));
    }
    expect(descriptor.files.find(file => file.path === "assets/index-abcdefgh.js")?.dynamic_imports)
      .toEqual(["assets/RecentReportsEntry-abcdefgh.js"]);
    expect(descriptor.files.find(file => file.path === "assets/RecentReportsEntry-abcdefgh.js")?.imports)
      .toEqual(["assets/RecentReportsEntry-abcdefgh.css"]);
    expect(descriptor.files.find(file => file.path === "index.html")?.imports)
      .not.toContain("assets/RecentReportsEntry-abcdefgh.js");
    expect([...files]).toEqual(before);
    expect(describeWebBundle(profile, manifest, new Map([...files].reverse()))).toEqual(descriptor);
    expect(JSON.stringify(descriptor)).not.toMatch(/src\/|credential|node_modules|[A-Z]:\\/);
  });

  it.each([64, 65, 66])("enforces the finite file inventory at %s reachable members", count => {
    const { manifest, files } = fixture();
    for (let index = files.size; index < count; index++) {
      const key = `src/Extra${index}.tsx`;
      const path = `assets/extra${index}-abcdefgh.js`;
      files.set(path, Buffer.from("export {};"));
      manifest[key] = { file: path, isDynamicEntry: true };
      manifest["index.html"].dynamicImports!.push(key);
    }
    expect(WEB_LIMITS.files).toBe(65);
    if (count <= 65) expect(describeWebBundle("protected", manifest, files).files).toHaveLength(count);
    else expect(() => describeWebBundle("protected", manifest, files)).toThrow("Web build descriptor is invalid.");
  });

  it("admits only the exact Auth0 logo as an external dependency and still binds its bytes", () => {
    const { manifest, files } = fixture();
    const logo = Buffer.from('<svg xmlns="http://www.w3.org/2000/svg"/>');
    files.set("gmi-login-mark.svg", logo);
    const descriptor = describeWebBundle("protected", manifest, files);
    expect(descriptor.files.find(file => file.path === "gmi-login-mark.svg")).toEqual({
      path: "gmi-login-mark.svg", bytes: logo.byteLength,
      sha256: createHash("sha256").update(logo).digest("hex"), imports: [], dynamic_imports: [],
    });
    files.set("gmi-login-other.svg", logo);
    expect(() => describeWebBundle("protected", manifest, files)).toThrow();
  });

  it.each([undefined, "unknown", "", null, 1, true])("rejects unknown profile %s", profile => {
    const { manifest, files } = fixture();
    expect(() => describeWebBundle(profile, manifest, files)).toThrow("Web build descriptor is invalid.");
  });

  it.each(["../index.html", "/index.html", "assets\\index-abcdefgh.js", "assets/../index.html",
    "assets/index-abcdefgh.js:secret", "assets/%2e%2e.js", "assets/x.js", "assets/index-abcdefgh.js.map",
    ".env", "C:/index.html", "assets/index-abcdefgh.js\0", "legacy.html"])("rejects unsafe path %s", path => {
    expect(isWebFile(path)).toBe(false);
    const { manifest, files } = fixture();
    files.set(path, Buffer.from("not public"));
    expect(() => describeWebBundle("protected", manifest, files)).toThrow();
  });

  it.each(["missing-icon", "missing-chunk", "mixed-reference", "orphan", "legacy-entry",
    "too-large", "too-many", "too-total", "empty"])("rejects %s", failure => {
    const { manifest, files } = fixture();
    if (failure === "missing-icon") files.delete("gmi-mark.svg");
    if (failure === "missing-chunk") files.delete("assets/RecentReportsEntry-abcdefgh.js");
    if (failure === "mixed-reference") manifest["index.html"].dynamicImports = ["other-build"];
    if (failure === "orphan") files.set("assets/orphan-abcdefgh.js", Buffer.from("x"));
    if (failure === "legacy-entry") manifest["legacy.html"] = { file: "assets/index-abcdefgh.js", isEntry: true };
    if (failure === "too-large") files.set("assets/index-abcdefgh.js", new Uint8Array(WEB_LIMITS.fileBytes + 1));
    if (failure === "too-many") {
      for (let i = 0; i < WEB_LIMITS.files; i++) files.set(`assets/x${i}-abcdefgh.js`, Buffer.from("x"));
    }
    if (failure === "too-total") {
      for (const path of files.keys()) files.set(path, new Uint8Array(WEB_LIMITS.fileBytes));
    }
    if (failure === "empty") files.set("gmi-mark.svg", new Uint8Array());
    expect(() => describeWebBundle("protected", manifest, files)).toThrow("Web build descriptor is invalid.");
  });
});
