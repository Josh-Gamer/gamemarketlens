import { render, within } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { NewsSection } from "./NewsReader";
import { isNewsPresentation } from "./newsWire";
import { newsFixture } from "./test/newsFixture";

it.each(["en", "zh-CN", "zh-TW"] as const)("distinguishes legacy suggestions, reviewed relations and omitted links in %s", language => {
  const news = newsFixture(), first = news.events[0], next = structuredClone(first);
  next.event.event_id = "event-related";
  next.event.relation = "duplicate_report";
  next.event.related_event_id = first.event.event_id;
  news.events = [first, next];
  expect(isNewsPresentation(news)).toBe(true);
  const props = { language, prefix: "semantic", onInspect: vi.fn(), subjects: { [first.event.subject_id]: "Celeste" } };
  const state = { data: { report_id: "report-0123456789ab", original_sha256: "a".repeat(64), news },
    busy: false, unconfirmed: false, refresh: vi.fn(), canRead: true };
  const view = render(<NewsSection {...props} state={state} />);
  expect(view.container.textContent).toMatch(/did not separately verify|未单独核对|未單獨核對/);
  const cards = view.container.querySelectorAll("ol > li");
  expect(cards[0].firstElementChild?.textContent).not.toContain("Celeste");
  expect(cards[1].textContent).toMatch(/Earlier suggested link [(]unverified[)]|此前建议的关联（未核实）|先前建議的關聯（未核實）/);
  for (const row of news.events) row.subject_review = "named_subject_and_relation";
  expect(isNewsPresentation(news)).toBe(true);
  view.rerender(<NewsSection {...props} state={state} />);
  expect(view.container.textContent).not.toMatch(/did not separately verify|未单独核对|未單獨核對/);
  expect(cards[0].firstElementChild?.textContent).toContain("Celeste");
  expect(cards[1].textContent).toMatch(/Another report of|同一事件的另一报道|同一事件的另一報導/);
  next.event.relation = "none"; next.event.related_event_id = null; next.relation_omitted = true;
  expect(isNewsPresentation(news)).toBe(true);
  view.rerender(<NewsSection {...props} state={state} />);
  expect(cards[1].textContent).toMatch(/link to another entry is unconfirmed|与另一条动态的关系尚未证实|與另一條動態的關係尚未證實/);
  expect(within(cards[1] as HTMLElement).queryByRole("link")).toBeNull();
  expect(state.refresh).not.toHaveBeenCalled();
});

it.each(["null", "unknown", "unreviewed-omission", "still-linked", "false-omission", "extra"])("rejects unsupported semantic projection %s", fault => {
  const news = newsFixture(), row = news.events[0];
  if (fault === "null") Object.assign(row, { subject_review: null });
  if (fault === "unknown") Object.assign(row, { subject_review: "supported" });
  if (fault === "unreviewed-omission") row.relation_omitted = true;
  if (fault === "false-omission") Object.assign(row, { relation_omitted: false });
  if (fault === "extra") Object.assign(row, { subject_verified: true });
  if (fault === "still-linked") {
    const other = structuredClone(row); other.event.event_id = "event-other";
    news.events.push(other);
    Object.assign(row, { subject_review: "named_subject_and_relation", relation_omitted: true });
    row.event.relation = "revision"; row.event.related_event_id = other.event.event_id;
  }
  expect(isNewsPresentation(news)).toBe(false);
});
