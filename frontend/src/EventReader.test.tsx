import { fireEvent, render, screen, within } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import samples from "./test/event-reader.json";
import { isNewsPresentation, type EventPresentation } from "./newsWire";
import { NewsEvidenceSection, NewsSection } from "./NewsReader";

function fixture(mode: keyof typeof samples = "mixed"): EventPresentation {
  const value: unknown = structuredClone(samples[mode]);
  if (!isNewsPresentation(value) || value.version !== "news-reader-v2") throw new Error("Mixed fixture invalid");
  return value;
}
it.each(["mixed", "web", "gap", "absence"] as const)("reads server-generated %s without fabricated Steam provenance", mode => {
  const value = fixture(mode);
  expect(value.web_collection.length).toBeGreaterThan(0);
  if (mode === "web") {
    expect(value.events).toHaveLength(1);
    expect(value.collection.every(c => c.visible_excerpt_count === 0)).toBe(true);
    expect(value.evidence[0].published_at).toBeNull();
  }
  if (mode === "gap") expect(value.events).toHaveLength(1);
  if (mode === "absence") expect(value.events).toHaveLength(0);
});
it.each([
  (v: EventPresentation) => { Object.assign(v.evidence.find(e => e.capture_extent === "provider_extracted_excerpt")!, { published_at: "2026-11-02T00:00:00Z" }); },
  (v: EventPresentation) => { Object.assign(v.evidence.find(e => e.capture_extent === "provider_extracted_excerpt")!, { source_author: "Invented author" }); },
  (v: EventPresentation) => { v.evidence.find(e => e.capture_extent === "provider_extracted_excerpt")!.evidence.web_allowed = false; },
  (v: EventPresentation) => { v.events[1].event.quotes[0].text = "Not in the saved page"; },
  (v: EventPresentation) => { v.web_collection[1].pages[0].evidence_id = "missing"; },
  (v: EventPresentation) => { v.web_collection[1].pages[0].state = "provider_failed"; },
  (v: EventPresentation) => { v.web_collection[0].candidate_count = 6; },
  (v: EventPresentation) => { v.web_collection.push(v.web_collection[0]); },
])("rejects invented provenance, broken page links and unauthorized content %#", change => {
  const value = fixture(); change(value); expect(isNewsPresentation(value)).toBe(false);
});
it("keeps legacy v1 closed to v2 source material", () => {
  const value = fixture();
  const { web_collection: ignored, ...legacy } = value;
  expect(ignored.length).toBe(2);
  expect(isNewsPresentation({ ...legacy, version: "news-reader-v1" })).toBe(false);
});
it.each(["en", "zh-CN", "zh-TW"] as const)("shows mixed sources and unknown publication time clearly in %s", language => {
  const value = fixture(), onInspect = vi.fn(), onReturn = vi.fn();
  const state = { data: { report_id: "report-0123456789ab", original_sha256: "a".repeat(64), news: value },
    busy: false, unconfirmed: false, refresh: vi.fn(), canRead: true };
  const view = render(<>
    <NewsSection state={state} language={language} prefix="mixed" onInspect={onInspect} />
    <NewsEvidenceSection value={value} language={language} prefix="mixed" onReturn={onReturn} />
  </>);
  const web = value.evidence.find(e => e.capture_extent === "provider_extracted_excerpt")!;
  const panel = view.container.querySelector("#mixed-news-evidence-" + web.evidence.evidence_id) as HTMLElement;
  expect(within(panel).getByText(language === "en" ? "Unknown" : "未知")).toBeVisible();
  expect(within(panel).getByText(web.evidence.statement)).toBeVisible();
  expect(panel.textContent).not.toContain("undefined");
  const heading = language === "en" ? /heading comes from search/ : language === "zh-CN" ? /标题来自搜索/ : /標題來自搜尋/;
  expect(within(panel).getByText(heading)).toBeVisible();
  const source = within(panel).getByRole("link") as HTMLAnchorElement;
  expect(source.href).toBe(web.evidence.source_url);
  expect(source.rel).toBe("noopener noreferrer");
  const reference = screen.getByRole("button", { name: (language === "en" ? "Read source excerpt " :
    language === "zh-CN" ? "阅读来源摘录 " : "閱讀來源摘錄 ") + String(value.evidence.indexOf(web) + 1) });
  fireEvent.click(reference); expect(onInspect).toHaveBeenCalledWith(web.evidence.evidence_id);
  fireEvent.click(within(panel).getByRole("button")); expect(onReturn).toHaveBeenCalledOnce();
  const coverage = view.container.querySelectorAll("details")[2];
  fireEvent.click(within(coverage as HTMLElement).getByText(language === "en" ? "Collection scope and coverage" :
    language === "zh-CN" ? "采集范围与覆盖情况" : "採集範圍與涵蓋情況"));
  expect(screen.getByText(language === "en" ? "Web extraction" : language === "zh-CN" ? "网页提取" : "網頁擷取")).toBeVisible();
});
