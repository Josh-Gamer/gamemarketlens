/** Build-only descriptor. This module is never imported by the browser entry. */
import { createHash } from "node:crypto";
import { readFile, writeFile } from "node:fs/promises";
import { resolve } from "node:path";
import type { Manifest, Plugin, ResolvedConfig } from "vite";
import { STABLE_WEB_FILES, publicWebPath, isRegionalHanFont, htmlReferences, cssReferences, manifestReferences } from "./webReferences";

export const WEB_DESCRIPTOR = "gmi-web-bundle.json";
export const WEB_LIMITS = Object.freeze({ files: 65, fileBytes: 2 * 1024 * 1024,
  totalBytes: 24 * 1024 * 1024, otherBytes: 8 * 1024 * 1024,
  regionalFontBytes: 18 * 1024 * 1024, fontFileBytes: 1024 * 1024, descriptorBytes: 64 * 1024 });

interface WebFile {
  path: string;
  bytes: number;
  sha256: string;
  imports: string[];
  dynamic_imports: string[];
}

export interface WebDescriptor {
  schema_version: 1;
  profile: "local" | "protected";
  base: "/";
  entry: "index.html";
  files: WebFile[];
}

const invalid = () => new Error("Web build descriptor is invalid.");
const sorted = (values: Iterable<string>) => [...new Set(values)].sort();

export function isWebFile(path: string): boolean {
  return publicWebPath(path);
}

export function describeWebBundle(
  profile: unknown,
  manifest: Manifest,
  files: ReadonlyMap<string, Uint8Array>
): WebDescriptor {
  if (profile !== "local" && profile !== "protected") throw invalid();
  if (files.size < 4 || files.size > WEB_LIMITS.files ||
      !files.has("index.html") || !files.has("gmi-mark.svg")) throw invalid();
  const names = sorted(files.keys());
  if (new Set(names.map(name => name.toLowerCase())).size !== names.length ||
      names.some(name => !isWebFile(name))) throw invalid();
  const entries = Object.entries(manifest).filter(([, value]) => value.isEntry);
  if (entries.length !== 1 || entries[0][0] !== "index.html") throw invalid();
  const primary = manifest["index.html"];
  if (!primary?.file.endsWith(".js")) throw invalid();
  const records = new Map<string, WebFile>();
  let total = 0, regionalFonts = 0, other = 0;
  for (const name of names) {
    const bytes = files.get(name)!;
    total += bytes.byteLength;
    const regional = isRegionalHanFont(name);
    if (regional) regionalFonts += bytes.byteLength;
    else other += bytes.byteLength;
    if (bytes.byteLength === 0 || bytes.byteLength > WEB_LIMITS.fileBytes ||
        regional && bytes.byteLength > WEB_LIMITS.fontFileBytes ||
        total > WEB_LIMITS.totalBytes || regionalFonts > WEB_LIMITS.regionalFontBytes ||
        other > WEB_LIMITS.otherBytes) throw invalid();
    records.set(name, { path: name, bytes: bytes.byteLength,
      sha256: createHash("sha256").update(bytes).digest("hex"),
      imports: [], dynamic_imports: [] });
  }
  for (const chunk of Object.values(manifest)) {
    const record = records.get(chunk.file);
    if (!record) throw invalid();
    const reference = (key: string) => {
      const target = manifest[key]?.file;
      if (!target || !records.has(target) || !target.endsWith(".js")) throw invalid();
      return target;
    };
    record.imports = sorted([...record.imports, ...(chunk.imports ?? []).map(reference),
      ...(chunk.css ?? []), ...(chunk.assets ?? [])]);
    record.dynamic_imports = sorted((chunk.dynamicImports ?? []).map(reference));
    if ([...record.imports, ...record.dynamic_imports].some(path => !records.has(path))) {
      throw invalid();
    }
  }
  const entryReferences = htmlReferences(Buffer.from(files.get("index.html")!).toString("utf8"));
  if (![primary.file, "gmi-mark.svg", ...(primary.css ?? [])].every(path => entryReferences.includes(path))) throw invalid();
  records.get("index.html")!.imports = entryReferences;
  for (const [name, record] of records) {
    if (name.endsWith(".css")) record.imports = cssReferences(Buffer.from(files.get(name)!).toString("utf8"));
    if (name === "site.webmanifest") record.imports = manifestReferences(Buffer.from(files.get(name)!).toString("utf8"));
  }
  const seen = new Set<string>();
  const visit = (name: string) => {
    if (seen.has(name)) return;
    seen.add(name);
    const record = records.get(name);
    if (!record) throw invalid();
    [...record.imports, ...record.dynamic_imports].forEach(visit);
  };
  visit("index.html");
  // Auth0 consumes this exact public brand asset outside the application graph.
  if (records.has("gmi-login-mark.svg")) visit("gmi-login-mark.svg");
  if (seen.size !== records.size) throw invalid();
  const descriptor: WebDescriptor = { schema_version: 1, profile, base: "/",
    entry: "index.html", files: [...records.values()] };
  if (Buffer.byteLength(JSON.stringify(descriptor)) + 1 > WEB_LIMITS.descriptorBytes) throw invalid();
  return descriptor;
}

export function webBundlePlugin(): Plugin {
  let config: ResolvedConfig;
  let profile: "local" | "protected";
  return {
    name: "gmi-web-bundle",
    apply: "build",
    configResolved(resolved) {
      config = resolved;
      const actual = resolved.env.VITE_GMI_APP_PROFILE ?? "local";
      if ((actual !== "local" && actual !== "protected") || resolved.base !== "/" ||
          resolved.build.manifest !== true || resolved.build.ssr || resolved.build.lib ||
          (actual === "protected" && resolved.env.VITE_GMI_API_BASE)) throw invalid();
      // Vite's resolved env also supplies import.meta.env in this same build.
      profile = actual;
    },
    transformIndexHtml() {
      return [{ tag: "meta", attrs: { name: "gmi-build-profile", content: profile },
        injectTo: "head" }];
    },
    writeBundle: {
      // Bind the bytes already emitted by this build.
      order: "post",
      async handler(_options, bundle) {
        if (profile === "protected" && [...this.getModuleIds()].some(id =>
          /node_modules[\/](?:@mui|@emotion)[\/]/.test(id))) {
          throw new Error("Protected presentation must not import MUI or Emotion.");
        }
        const output = resolve(config.root, config.build.outDir);
        const manifestAsset = bundle[".vite/manifest.json"];
        if (!manifestAsset || manifestAsset.type !== "asset") throw invalid();
        const manifest = JSON.parse(Buffer.from(manifestAsset.source).toString("utf8")) as Manifest;
        const files = new Map<string, Uint8Array>();
        for (const [name, emitted] of Object.entries(bundle)) {
          if (name === ".vite/manifest.json") continue;
          if (!isWebFile(name)) throw invalid();
          const bytes = await readFile(resolve(output, name));
          const expected = Buffer.from(emitted.type === "chunk" ? emitted.code : emitted.source);
          if (!bytes.equals(expected)) throw invalid();
          files.set(name, bytes);
        }
        // These exact public members are copied by Vite; no directory-wide admission.
        for (const name of STABLE_WEB_FILES) files.set(name, await readFile(resolve(output, name)));
        const descriptor = describeWebBundle(profile, manifest, files);
        await writeFile(resolve(output, WEB_DESCRIPTOR), JSON.stringify(descriptor) + "\n", { flag: "wx" });
      }
    }
  };
}
