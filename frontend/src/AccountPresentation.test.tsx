import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { AccountSecurityPanel } from "./AccountSecurityPanel";
import { InterfaceLanguageProvider, UiText } from "./i18n/InterfaceLanguage";
import { accountNotice } from "./accountNotices";

const summary = {
  session_id: "00000000-0000-0000-0000-000000000001",
  created_at: "2026-10-03T23:07:09Z", last_seen_at: "2026-10-03T23:08:09Z",
  idle_expires_at: "2026-10-03T23:38:09Z", absolute_expires_at: "2026-10-04T03:07:09Z"
};

describe("readable login records", () => {
  it.each([
    ["en", "Current login", "Technical details", "Oct 3, 2026", "Other browser / Unknown operating system",
      "You've signed out of GameMarketLens in this browser."],
    ["zh-CN", "当前登录", "技术详情", "2026年10月3日", "其他浏览器 / 未知操作系统",
      "已退出当前浏览器中的 GameMarketLens。"],
    ["zh-TW", "目前登入", "技術詳情", "2026年10月3日", "其他瀏覽器 / 未知作業系統",
      "已登出目前瀏覽器中的 GameMarketLens。"]
  ] as const)("shows truthful localized records in %s without exposing technical IDs initially",
    (language, heading, details, date, device, signedOut) => {
      const onLoad = vi.fn(), onConfirm = vi.fn(), onCheck = vi.fn();
      const view = render(<InterfaceLanguageProvider initialLanguage={language}>
        <AccountSecurityPanel summary={summary} researchPolicy disabled={false} inventoryBusy={false}
          inventoryError="" inventory={{ sessions: [{ ...summary, is_current: true,
            browser_family: "other", operating_system_family: null }] }}
          onLoad={onLoad} onConfirm={onConfirm} onCheck={onCheck} />
        <UiText text={accountNotice("Current application session signed out.")} />
      </InterfaceLanguageProvider>);
      expect(screen.getByRole("heading", { name: heading })).toBeVisible();
      const time = view.container.querySelector('time[datetime="2026-10-03T23:07:09Z"]')!;
      expect(time).toHaveTextContent(date);
      expect(time).toHaveTextContent("23:07");
      expect(time).toHaveTextContent("UTC");
      expect(time).not.toHaveTextContent("T23");
      expect(screen.getByText(device)).toBeVisible();
      expect(screen.getByText(summary.session_id)).not.toBeVisible();
      expect(screen.getByText(signedOut)).toBeVisible();
      fireEvent.click(screen.getByText(details));
      expect(screen.getByText(summary.session_id)).toBeVisible();
      expect(onLoad).not.toHaveBeenCalled();
      expect(onConfirm).not.toHaveBeenCalled();
      expect(onCheck).not.toHaveBeenCalled();
    });
});
