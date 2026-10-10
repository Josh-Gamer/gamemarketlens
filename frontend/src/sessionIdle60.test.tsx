import { render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { AccountSecurityPanel } from "./AccountSecurityPanel";
import { isSessionData, type SessionPolicy } from "./bffWire";
import { InterfaceLanguageProvider } from "./i18n/InterfaceLanguage";

const session = {
  session_id: "00000000-0000-0000-0000-000000000001",
  created_at: "2030-01-01T00:00:00Z", last_seen_at: "2030-01-01T00:00:00Z",
  idle_expires_at: "2030-01-01T01:00:00Z", absolute_expires_at: "2030-01-01T04:00:00Z"
};
const v2 = "r5-research-idle1800-absolute14400-v2", v3 = "r5-research-idle3600-absolute14400-v3";
it.each([
  ["en", "60 minutes of inactivity", "30 minutes of inactivity"],
  ["zh-CN", "闲置 60 分钟后", "闲置 30 分钟后"],
  ["zh-TW", "閒置 60 分鐘後", "閒置 30 分鐘後"]
] as const)("renders the stored session policy in %s without renewing it", (language, sixty, thirty) => {
  const onLoad = vi.fn(), onConfirm = vi.fn(), onCheck = vi.fn();
  function panel(policy: SessionPolicy) {
    return <InterfaceLanguageProvider initialLanguage={language}>
      <AccountSecurityPanel summary={session} sessionPolicy={policy} disabled={false}
        inventory={null} inventoryBusy={false} inventoryError=""
        onLoad={onLoad} onConfirm={onConfirm} onCheck={onCheck} />
    </InterfaceLanguageProvider>;
  }
  const view = render(panel(v3));
  expect(screen.getByText(text => text.includes(sixty))).toBeVisible();
  expect(screen.queryByText(text => text.includes(thirty))).not.toBeInTheDocument();
  view.rerender(panel(v2));
  expect(screen.getByText(text => text.includes(thirty))).toBeVisible();
  expect(screen.queryByText(text => text.includes(sixty))).not.toBeInTheDocument();
  expect(onLoad).not.toHaveBeenCalled();
  expect(onConfirm).not.toHaveBeenCalled();
  expect(onCheck).not.toHaveBeenCalled();
});
it("accepts only the finite session versions and retains deadline ordering", () => {
  const data = { authenticated: true, session, csrf_token: "c1.test." + "a".repeat(43),
    revocation_intents_enabled: true };
  for (const policy of ["r5-fresh-auth-300-v1", v2, v3]) {
    expect(isSessionData({ ...data, session_policy: policy })).toBe(true);
  }
  expect(isSessionData({ ...data, session_policy: "r5-research-idle7200-absolute14400-v4" })).toBe(false);
  expect(isSessionData({ ...data, session_policy: v3, session: {
    ...session, idle_expires_at: "2030-01-01T05:00:00Z"
  } })).toBe(false);
});
