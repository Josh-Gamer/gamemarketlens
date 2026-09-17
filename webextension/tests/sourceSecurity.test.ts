import { readFileSync, readdirSync, statSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";

const sourceRoot = fileURLToPath(new URL("../src/", import.meta.url));

function sourceFiles(path: string): string[] {
  const output: string[] = [];
  for (const name of readdirSync(path)) {
    const child = join(path, name);
    if (statSync(child).isDirectory()) output.push(...sourceFiles(child));
    else output.push(child);
  }
  return output;
}

const files = sourceFiles(sourceRoot);
const sources = files.map((file) => [file, readFileSync(file, "utf8")] as const);

describe("production extension source security inventory", () => {
  it("contains no network, browser-state, persistent-listener, or unsafe DOM APIs", () => {
    const forbidden = [
      "fetch(", "XMLHttpRequest", "localStorage", "sessionStorage", "indexedDB",
      "chrome.storage", "chrome.cookies", "chrome.history", "chrome.webRequest",
      "declarativeNetRequest", "nativeMessaging", "eval(", "DOMParser",
      ".innerHTML", ".outerHTML", "insertAdjacentHTML", "document.cookie"
    ];
    for (const [file, source] of sources) {
      for (const token of forbidden) expect(source, `${file} contains ${token}`).not.toContain(token);
    }
  });

  it("checks the closed target origins before posting, without wildcard or backend URL", () => {
    const bridge = readFileSync(new URL("../src/bridge/postCapture.ts", import.meta.url), "utf8");
    for (const origin of ["http://127.0.0.1:5173", "https://g18f.localhost:8443", "https://gmi-portfolio.onrender.com"]) {
      expect(bridge).toContain(origin);
    }
    expect(bridge).toContain("origin !== expectedOrigin");
    expect(bridge).toContain("window.postMessage(orderedMessage, expectedOrigin)");
    expect(bridge).not.toContain('postMessage(message, "*")');
    expect(sources.map((entry) => entry[1]).join("\n")).not.toContain("/api/");
  });

  it("keeps the offline identity adapter outside the production entrypoint graph", () => {
    const production = readFileSync(new URL("../src/adapters/productionIdentity.ts", import.meta.url), "utf8");
    const worker = readFileSync(new URL("../src/background/worker.ts", import.meta.url), "utf8");
    expect(production).not.toContain("offlineAcceptance");
    expect(worker).not.toContain("offlineAcceptance");
    expect(worker).not.toContain("test-fixtures");
  });
});
