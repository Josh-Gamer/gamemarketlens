import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { AccountSecurityPanel } from "./AccountSecurityPanel";
import { InterfaceLanguageProvider, UiText } from "./i18n/InterfaceLanguage";
import { formatAccountTime, LoginBrowserDetails } from "./AccountPresentation";
import { accountNotice } from "./accountNotices";

const summary = {
  session_id: "00000000-0000-0000-0000-000000000001",
  created_at: "2026-10-03T23:07:09Z", last_seen_at: "2026-10-03T23:08:09Z",
  idle_expires_at: "2026-10-03T23:38:09Z", absolute_expires_at: "2026-10-04T03:07:09Z"
};

describe("readable login records", () => {
  it.each([
    ["2026-10-03T23:07:09Z", "Asia/Shanghai", "Oct 4, 2026", "07:07", "GMT+8"],
    ["2026-10-03T23:07:09Z", "America/New_York", "Oct 3, 2026", "19:07", "GMT-4"],
    ["2026-01-03T23:07:09Z", "America/New_York", "Jan 3, 2026", "18:07", "GMT-5"]
  ])("preserves the instant across local date and daylight-saving changes: %s / %s", (value, zone, date, time, offset) => {
    const text = formatAccountTime(value, "en", zone);
    expect(text).toContain(date); expect(text).toContain(time); expect(text).toContain(offset);
  });
  it("does not invent browser information for an unrecorded login", () => {
    const item = { ...summary, is_current: false, browser_family: null, operating_system_family: null } as const;
    const view = render(<InterfaceLanguageProvider><LoginBrowserDetails item={item} /></InterfaceLanguageProvider>);
    expect(view.container).toBeEmptyDOMElement();
    view.rerender(<InterfaceLanguageProvider><LoginBrowserDetails item={{ ...item, browser_family: "chrome" }} /></InterfaceLanguageProvider>);
    expect(screen.getByText("Chrome")).toBeVisible();
    expect(view.container).not.toHaveTextContent(/Unknown|Windows/);
  });
  it.each([
    ["en", "Current login", "Technical details", "Other login management", "No other active logins were found.",
      "You've signed out of GameMarketLens in this browser."],
    ["zh-CN", "当前登录", "技术详情", "其他登录管理", "未发现其他有效登录。",
      "已退出当前浏览器中的 GameMarketLens。"],
    ["zh-TW", "目前登入", "技術詳情", "其他登入管理", "未發現其他有效登入。",
      "已登出目前瀏覽器中的 GameMarketLens。"]
  ] as const)("shows truthful localized records in %s without exposing technical IDs initially",
    (language, heading, details, management, empty, signedOut) => {
      const onLoad = vi.fn(), onConfirm = vi.fn(), onCheck = vi.fn();
      const view = render(<InterfaceLanguageProvider initialLanguage={language}>
        <AccountSecurityPanel summary={summary} sessionPolicy="r5-research-idle1800-absolute14400-v2" disabled={false} inventoryBusy={false}
          inventoryError="" inventory={{ sessions: [{ ...summary, is_current: true,
            browser_family: "other", operating_system_family: null }] }}
          onLoad={onLoad} onConfirm={onConfirm} onCheck={onCheck} />
        <UiText text={accountNotice("Current application session signed out.")} />
      </InterfaceLanguageProvider>);
      expect(screen.getByRole("heading", { name: heading })).toBeVisible();
      const time = view.container.querySelector('time[datetime="2026-10-03T23:07:09Z"]')!;
      expect(time).toHaveTextContent(formatAccountTime(summary.created_at, language));
      expect(time).toHaveAttribute("title", summary.created_at);
      expect(time).not.toHaveTextContent("T23");
      expect(view.container.querySelectorAll("time")).toHaveLength(4);
      expect(screen.getByText(empty)).not.toBeVisible();
      fireEvent.click(screen.getByText(management));
      expect(screen.getByText(empty)).toBeVisible();
      expect(view.container.querySelectorAll("time")).toHaveLength(4);
      expect(screen.getByText(summary.session_id)).not.toBeVisible();
      expect(screen.getByText(signedOut)).toBeVisible();
      fireEvent.click(screen.getByText(details));
      expect(screen.getByText(summary.session_id)).toBeVisible();
      expect(onLoad).not.toHaveBeenCalled();
      expect(onConfirm).not.toHaveBeenCalled();
      expect(onCheck).not.toHaveBeenCalled();
    });
});
