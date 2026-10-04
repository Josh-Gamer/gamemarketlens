/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { act, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AccountSessionProvider } from "./AccountSessionBoundary";
import { AccountSession } from "./accountSession";
import { BffTransport } from "./bffTransport";
import { ResearchCapacityNotice } from "./ResearchCapacityNotice";
import { InterfaceLanguageProvider } from "./i18n/InterfaceLanguage";
import { ordinaryRetention, testRetention } from "./test/pagedHistoryFixture";

const active = { authenticated: true, csrf_token: "c1.test." + "a".repeat(43),
  session_policy: "r5-research-idle1800-absolute14400-v2", revocation_intents_enabled: true,
  session: { session_id: "00000000-0000-0000-0000-000000000001",
    created_at: "2026-09-11T00:00:00Z", last_seen_at: "2026-09-11T01:00:00Z",
    idle_expires_at: "2026-09-11T01:30:00Z", absolute_expires_at: "2026-09-11T04:00:00Z" } };
const json = (data: unknown) => new Response(JSON.stringify({ data, warnings: [], errors: [] }),
  { headers: { "Content-Type": "application/json" } });
const accounts: AccountSession[] = [];
afterEach(() => { act(() => accounts.forEach(account => account.dispose())); accounts.length = 0; });
function setup(fetcher: ReturnType<typeof vi.fn>, language: "en" | "zh-CN" | "zh-TW" = "en") {
  vi.stubGlobal("fetch", fetcher);
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: window.location.origin }));
  accounts.push(account);
  render(<InterfaceLanguageProvider initialLanguage={language}><AccountSessionProvider account={account}>
    <ResearchCapacityNotice limitedEvidence retention />
  </AccountSessionProvider></InterfaceLanguageProvider>);
  return account;
}
const exemptCopy = "This account has no report storage limit. Reports are kept until you delete them. Source and service limits still apply.";
const unknownCopy = "Saved report capacity has not been confirmed for this account.";
const ordinaryCopy = "Save up to five reports per account, kept until you delete them.";

describe("research preparation uses current effective report policy", () => {
  it.each([
    ["en", exemptCopy],
    ["zh-CN", "此账号的报告保存数量不限，报告会保留至手动删除。来源与服务限制仍然适用。"],
    ["zh-TW", "此帳號的報告儲存數量不限，報告會保留至手動刪除。來源與服務限制仍然適用。"],
  ] as const)("explains the confirmed storage exemption in %s", async (language, copy) => {
    const fetcher = vi.fn((path: string) => Promise.resolve(json(path === "/api/v1/session" ? active
      : { active_count: 8, retention: testRetention })));
    setup(fetcher, language);
    expect(await screen.findByText(copy)).toBeVisible();
    expect(document.body).not.toHaveTextContent(/five|五個|五个|5/);
    expect(fetcher.mock.calls.map(([path]) => path)).toEqual(["/api/v1/session", "/api/v1/reports?view=capacity"]);
  });

  it("preserves the ordinary account limit regardless of its displayed email", async () => {
    const fetcher = vi.fn((path: string) => Promise.resolve(json(path === "/api/v1/session"
      ? { ...active, account_email: "long-term-tester@example.test" }
      : { active_count: 4, retention: ordinaryRetention })));
    setup(fetcher);
    expect(await screen.findByText(ordinaryCopy)).toBeVisible();
    expect(screen.getByText(/can occupy one of your five saved slots/)).toBeVisible();
    expect(screen.queryByText(exemptCopy)).not.toBeInTheDocument();
  });

  it("does not guess an exemption or a five-report limit while capacity is unavailable", async () => {
    const fetcher = vi.fn((path: string) => Promise.resolve(path === "/api/v1/session" ? json(active)
      : new Response("", { status: 503 })));
    setup(fetcher);
    expect(await screen.findByText(unknownCopy)).toBeVisible();
    await act(async () => {});
    expect(screen.queryByText(exemptCopy)).not.toBeInTheDocument();
    expect(screen.queryByText(ordinaryCopy)).not.toBeInTheDocument();
    expect(document.body).not.toHaveTextContent("five saved slots");
    expect(fetcher).toHaveBeenCalledTimes(2);
  });

  it("removes the old exemption while checking and applies the next account's server limit", async () => {
    let changed = false;
    const fetcher = vi.fn((path: string) => Promise.resolve(json(path === "/api/v1/session"
      ? { ...active, csrf_token: "c1.test." + (changed ? "b" : "a").repeat(43) }
      : { active_count: 2, retention: changed ? ordinaryRetention : testRetention })));
    const account = setup(fetcher);
    await screen.findByText(exemptCopy);
    changed = true;
    let checking!: Promise<void>;
    act(() => { checking = account.check(); });
    expect(screen.queryByText(exemptCopy)).not.toBeInTheDocument();
    expect(screen.getByText(unknownCopy)).toBeVisible();
    await act(async () => { await checking; });
    expect(await screen.findByText(ordinaryCopy)).toBeVisible();
    expect(screen.queryByText(exemptCopy)).not.toBeInTheDocument();
  });
});
