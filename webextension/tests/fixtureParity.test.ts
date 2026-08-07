import { readFileSync } from "node:fs";

import { JSDOM } from "jsdom";
import { afterEach, describe, expect, it, vi } from "vitest";

import { captureCurrentSteamPage } from "../src/capture/captureCurrentPage";

const fixture = readFileSync(new URL("../test-fixtures/steam-product.html", import.meta.url), "utf8");
const expected = readFileSync(
  new URL("../test-fixtures/expected-capsule.html", import.meta.url),
  "utf8"
).trimEnd();

afterEach(() => vi.unstubAllGlobals());

describe("offline fixture capsule parity", () => {
  it("serializes the checked-in page into the checked-in Python parser capsule", () => {
    const dom = new JSDOM(fixture, {
      url: "https://store.steampowered.com/app/1145360/synthetic-quest/"
    });
    vi.stubGlobal("document", dom.window.document);
    vi.stubGlobal("location", dom.window.location);
    vi.stubGlobal("Node", dom.window.Node);
    const capture = captureCurrentSteamPage();
    expect(capture.ok).toBe(true);
    if (capture.ok) expect(capture.page_html).toBe(expected);
  });
});