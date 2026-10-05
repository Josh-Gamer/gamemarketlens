/** Closed public presentation dependencies; no browser/runtime import. */
export const STABLE_WEB_FILES = ["gmi-mark.svg", "gmi-login-mark.svg", "favicon.ico", "apple-touch-icon.png", "icon-192.png", "icon-512.png", "icon-maskable-512.png", "opengraph.png", "site.webmanifest"] as const;
export function isRegionalHanFont(path: string): boolean {
  return /^assets\/gml-han-(?:cn|tw)-vf-[0-9]{2}-[A-Za-z0-9_-]{8,64}\.woff$/.test(path);
}
export function publicWebPath(path: string): boolean {
  return path === "index.html" || (STABLE_WEB_FILES as readonly string[]).includes(path) ||
    /^assets\/[A-Za-z0-9_-]+-[A-Za-z0-9_-]{8,64}\.(?:js|css|svg|png|woff)$/.test(path);
}
const invalid = () => new Error("Web build descriptor is invalid.");
const unique = (items: string[]) => [...new Set(items)].sort();
function absoluteReference(value: string): string {
  if (!value.startsWith("/") || !publicWebPath(value.slice(1))) throw invalid();
  return value.slice(1);
}
export function htmlReferences(text: string): string[] {
  const references: string[] = [];
  for (const tag of text.matchAll(/<(?:script|link|img|meta)\b[^>]*>/g)) {
    for (const attribute of tag[0].matchAll(/\b(?:src|href)="([^"]*)"/g)) references.push(absoluteReference(attribute[1]));
    if (/^<meta\s/.test(tag[0]) && /\bproperty="og:image"/.test(tag[0])) {
      const content = /\bcontent="([^"]*)"/.exec(tag[0]);
      if (!content) throw invalid();
      references.push(absoluteReference(content[1]));
    }
  }
  return unique(references);
}
export function cssReferences(text: string): string[] {
  const references: string[] = [];
  for (const match of text.matchAll(/url\(\s*["']?([^"'()\s]+)["']?\s*\)/g)) {
    const value = match[1];
    const path = value.startsWith("/") ? value.slice(1) : "assets/" + value.replace(/^\.\//, "");
    if (!publicWebPath(path) || !/^assets\/.+\.(?:woff|png|svg)$/.test(path)) throw invalid();
    references.push(path);
  }
  return unique(references);
}
export function manifestReferences(text: string): string[] {
  const manifest: unknown = JSON.parse(text);
  if (!manifest || typeof manifest !== "object" || Array.isArray(manifest)) throw invalid();
  const data = manifest as Record<string, unknown>;
  if (Object.keys(data).sort().join(",") !== "icons,name,scope,short_name,start_url" ||
      data.name !== "GameMarketLens" || data.short_name !== "GameMarketLens" || data.scope !== "/" || data.start_url !== "/" || !Array.isArray(data.icons) || data.icons.length !== 3) throw invalid();
  const expected = [
    { src: "/icon-192.png", sizes: "192x192", type: "image/png", purpose: "any" },
    { src: "/icon-512.png", sizes: "512x512", type: "image/png", purpose: "any" },
    { src: "/icon-maskable-512.png", sizes: "512x512", type: "image/png", purpose: "maskable" }
  ];
  for (let index = 0; index < expected.length; index++) {
    const actual = data.icons[index];
    if (!actual || typeof actual !== "object" || Array.isArray(actual) || Object.keys(actual).sort().join(",") !== "purpose,sizes,src,type" ||
        Object.entries(expected[index]).some(([key, value]) => actual[key] !== value)) throw invalid();
  }
  return expected.map(icon => absoluteReference(icon.src)).sort();
}
