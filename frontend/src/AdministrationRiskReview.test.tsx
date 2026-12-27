/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { AccountSession } from "./accountSession";
import { AdministrationProvider, useAdministrationEntry } from "./AdministrationContext";
import { AdministrationRiskInventory } from "./AdministrationRiskInventory";
import { AdministrationRiskReview } from "./AdministrationRiskReview";
import type { RiskReviewReceipt } from "./administrationRiskReviewWire";
import { BffTransport } from "./bffTransport";
import { InterfaceLanguageProvider, translateUi, type InterfaceLanguage } from "./i18n/InterfaceLanguage";
import { adminJson, adminSession, ADMIN_NOW, ADMIN_OPERATION } from "./test/administrationFixtures";

const sessions: AccountSession[] = [];
afterEach(() => {
  cleanup();
  sessions.splice(0).forEach(account => account.dispose());
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

type Page = Pick<RiskReviewReceipt, "request_id" | "page">;
function receipt(page: Page, state: RiskReviewReceipt["state"]): RiskReviewReceipt {
  return { ...page, state, started_at: ADMIN_NOW, observed_at: ADMIN_NOW, reviewed: page.page,
    posted: 0, released: 0, exceptions: 0, held: 80, remaining: 1, cap: 4000, available: 3920 };
}

function Surface({ account, refresh, inventory }: { account: AccountSession; refresh: () => void; inventory: boolean }) {
  const entry = useAdministrationEntry();
  if (entry?.entry.status !== "ready") return null;
  return inventory ? <AdministrationRiskInventory account={account} denied={entry.deny} />
    : <AdministrationRiskReview account={account} denied={entry.deny} refreshInventory={refresh} />;
}

async function open(options: {
  inventory?: unknown;
  write: (page: Page) => Response | Promise<Response>;
  read?: (request: { request_id?: string }) => RiskReviewReceipt | null;
  language?: InterfaceLanguage;
  fresh?: boolean;
}) {
  vi.spyOn(Date, "now").mockReturnValue(Date.parse(ADMIN_NOW));
  const write = vi.fn(options.write);
  const read = vi.fn(options.read ?? (() => null));
  const refresh = vi.fn();
  vi.stubGlobal("fetch", async (path: string, init: RequestInit) => {
    if (path === "/api/v1/session") return adminJson(adminSession);
    if (path.endsWith("/access")) return adminJson({
      capabilities: ["manual_recovery", "observe"], reauthenticated: options.fresh !== false,
      notifications_enabled: false, risk_inventory_enabled: true, observed_at: ADMIN_NOW,
      sensitive_expires_at: options.fresh === false ? null : "2026-10-11T01:04:00Z"
    });
    if (path.endsWith("/summary")) return adminJson({ observed_at: ADMIN_NOW, has_unread: false });
    if (path.endsWith("/risk-inventory") && options.inventory) return adminJson(options.inventory);
    if (path.endsWith("/risk-review-status")) return adminJson({ receipt: read(JSON.parse(init.body as string)) });
    if (path.endsWith("/risk-review")) return write(JSON.parse(init.body as string));
    throw new Error("Unexpected request");
  });
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: window.location.origin }));
  sessions.push(account);
  await account.check();
  render(<InterfaceLanguageProvider initialLanguage={options.language ?? "en"}>
    <AdministrationProvider account={account}>
      <Surface account={account} refresh={refresh} inventory={!!options.inventory} />
    </AdministrationProvider>
  </InterfaceLanguageProvider>);
  return { read, write, refresh };
}

const verify = "Verify and release eligible reservations";
const done = "Reservation verification finished.";

it.each(["en", "zh-CN", "zh-TW"] as const)("shows read-only experiment risk and original day in %s", async language => {
  const copy = (message: string) => translateUi(message, language);
  const cursor = "ea170000-0000-0000-0000-000000000030";
  const units = 255_076_000;
  const day = "2026-10-10T00:00:00Z";
  const balance = { cap: 1_000_000_000, held: 0, evaluation_assessed: units, available: 744_924_000 };
  const { write } = await open({
    language,
    inventory: {
      ...balance, observed_at: ADMIN_NOW, oldest_observed: day, count: 1, balanced: true, item_total: 0,
      undated: 0, proxy_dates: 0, has_more: false,
      items: [{ kind: "evaluation", operation_id: cursor, owner_user_id: ADMIN_OPERATION,
        provider: "openai", stage: "reservation", units, date_basis: "account_day", observed_from: day,
        reason: "evaluation_assessed", case_id: null, attempt_id: null, ended: null, review_at: null }],
    },
    read: () => ({ ...receipt({ request_id: ADMIN_OPERATION, page: 1 }, "complete"), ...balance }),
    write: () => { throw new Error("Unexpected change"); },
  });
  await screen.findByText(copy(done));
  await screen.findByText(copy("Original accounting day (UTC)"));
  expect(screen.getByText("2026-10-10")).toBeVisible();
  expect(screen.getAllByText(copy("Assessed experiment risk"))).toHaveLength(2);
  expect(screen.getAllByText("USD 0.744924")).toHaveLength(2);
  expect(document.body.textContent).not.toContain(cursor);
  expect(screen.queryByText(copy("Operation reference"))).toBeNull();
  expect(write).not.toHaveBeenCalled();
});

async function enabledButton(name: string) {
  const button = await screen.findByRole("button", { name });
  await waitFor(() => expect(button).toBeEnabled());
  return button;
}

it.each(["en", "zh-CN", "zh-TW"] as const)("continues only acknowledged pages under one reference in %s", async language => {
  const copy = (message: string) => translateUi(message, language);
  const { write, read, refresh } = await open({ language, write: page =>
    adminJson({ receipt: receipt(page, page.page === 1 ? "continue" : "complete") }) });
  const start = await enabledButton(copy(verify));
  expect(read).toHaveBeenCalledWith({});
  expect(write).not.toHaveBeenCalled();
  fireEvent.click(start);
  fireEvent.click(start);
  await screen.findByText(copy(done));
  const requestId = write.mock.calls[0][0].request_id;
  expect(write.mock.calls).toEqual([[{ request_id: requestId, page: 1 }], [{ request_id: requestId, page: 2 }]]);
  expect(refresh).toHaveBeenCalledTimes(1);
});

it("recovers a lost posting receipt by its own reference without sending the change again", async () => {
  let saved: RiskReviewReceipt | null = null;
  const { write, read } = await open({ write: page => {
    saved = receipt(page, "complete");
    throw new TypeError("Synthetic disconnect");
  }, read: query => query.request_id === saved?.request_id ? saved : null });
  fireEvent.click(await enabledButton(verify));
  fireEvent.click(await enabledButton("Read saved verification"));
  await screen.findByText(done);
  expect(read.mock.calls).toEqual([[{}], [{ request_id: write.mock.calls[0][0].request_id }]]);
  expect(write).toHaveBeenCalledTimes(1);
});

it("distinguishes a rejected write from an interrupted read and preserves the reference", async () => {
  let reads = 0;
  const { write, read } = await open({ write: () => adminJson(null, 409, "recovery_conflict"),
    read: query => {
      if (query.request_id && ++reads === 1) throw new TypeError("Synthetic read interruption");
      return null;
    } });
  fireEvent.click(await enabledButton(verify));
  await screen.findByText("The manual check was refused. Read its status before leaving this view.");
  fireEvent.click(await enabledButton("Read saved verification"));
  await screen.findByText("The saved verification could not be read. Try reading it again.");
  expect(screen.queryByRole("button", { name: "Retry this verification with the same reference" })).toBeNull();
  fireEvent.click(await enabledButton("Read saved verification"));
  await enabledButton("Retry this verification with the same reference");
  expect(write).toHaveBeenCalledTimes(1);
  expect(read.mock.calls[1]).toEqual(read.mock.calls[2]);
});

it("retries the original reference only on request after a missing receipt", async () => {
  let attempts = 0;
  const { write } = await open({ write: page => {
    if (++attempts === 1) throw new TypeError("Synthetic disconnect");
    return adminJson({ receipt: receipt(page, "complete") });
  } });
  fireEvent.click(await enabledButton(verify));
  fireEvent.click(await enabledButton("Read saved verification"));
  const retry = await enabledButton("Retry this verification with the same reference");
  expect(write).toHaveBeenCalledTimes(1);
  fireEvent.click(retry);
  await screen.findByText(done);
  expect(write.mock.calls).toHaveLength(2);
  expect(write.mock.calls[1]).toEqual(write.mock.calls[0]);
});

it("reads the checkpoint after reopening and resumes its next page only on request", async () => {
  const first = receipt({ request_id: ADMIN_OPERATION, page: 1 }, "continue");
  const { write } = await open({ read: () => first, write: page => adminJson({ receipt: receipt(page, "complete") }) });
  const resume = await enabledButton("Continue reservation verification");
  expect(write).not.toHaveBeenCalled();
  fireEvent.click(resume);
  await screen.findByText(done);
  expect(write.mock.calls).toEqual([[{ request_id: ADMIN_OPERATION, page: 2 }]]);
});

it("keeps the stored receipt readable after recent authentication expires", async () => {
  const { write } = await open({ fresh: false,
    read: () => receipt({ request_id: ADMIN_OPERATION, page: 1 }, "complete"),
    write: () => { throw new Error("Unexpected change"); } });
  await screen.findByText(done);
  const start = screen.getByRole("button", { name: verify });
  expect(start).toBeDisabled();
  fireEvent.click(start);
  expect(write).not.toHaveBeenCalled();
});
