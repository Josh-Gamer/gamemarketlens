import { fireEvent, render } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { NewsSection } from "./NewsReader";
import type { NewsData } from "./newsWire";

it.each(["en", "zh-CN", "zh-TW"] as const)("shows the saved review action only for the granted report in %s", language => {
  const data: NewsData = { report_id: "report-0123456789ab", original_sha256: "a".repeat(64), news: null };
  const continueReview = vi.fn();
  const state = { data, busy: false, canRead: true, unconfirmed: false, refresh: vi.fn(), continueReview };
  const section = (review_status?: NewsData["review_status"], busy = false) => <NewsSection
    state={{ ...state, data: { ...data, review_status }, busy, reviewBusy: busy }}
    language={language} prefix="saved-review" onInspect={vi.fn()} />;
  const view = render(section());
  expect(view.queryByRole("button")).toBeNull();
  view.rerender(section("available"));
  const first = view.getByRole("button");
  fireEvent.click(first);
  expect(continueReview).toHaveBeenCalledTimes(1);
  view.rerender(section("registered", true));
  expect(view.getByRole("button")).toBeDisabled();
  view.rerender(section("settled"));
  expect(view.getByRole("button").textContent).toMatch(/Check existing review|查看本次补审结果|查看本次補審結果/);
  view.rerender(section("closed"));
  expect(view.queryByRole("button")).toBeNull();
});
