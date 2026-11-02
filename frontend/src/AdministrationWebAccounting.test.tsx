/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { AccountSession } from "./accountSession";
import { BffTransport } from "./bffTransport";
import { AdministrationProvider, useAdministrationEntry } from "./AdministrationContext";
import { AdministrationWebAccounting } from "./AdministrationWebAccounting";
import { isAdministrationAccess } from "./administrationWire";
import { isWebAccountingItem, webAccountingEnvelope, webMoneyEnvelope, type WebAccountingItem, type WebMoneyRequest } from "./administrationWebAccountingWire";
import { InterfaceLanguageProvider, translateUi, type InterfaceLanguage } from "./i18n/InterfaceLanguage";
import { adminJson, adminSession, ADMIN_NOW, ADMIN_OWNER } from "./test/administrationFixtures";
import { webItem, webQuery, webReceipt } from "./test/administrationWebAccountingFixture";
import { overageItem, overageProposal } from "./test/administrationWebQuoteFixture";
import { webQuoteEnvelope } from "./administrationWebQuoteWire";

const sessions: AccountSession[] = [];
afterEach(() => { cleanup(); sessions.splice(0).forEach(value => value.dispose()); vi.restoreAllMocks(); vi.unstubAllGlobals(); });
function Surface({ account }: { account: AccountSession }) {
  const context = useAdministrationEntry();
  return context?.entry.status === "ready"
    ? <AdministrationWebAccounting account={account} denied={context.deny} ownerId={ADMIN_OWNER} />
    : <p>Management pending</p>;
}
async function setup(options: {
  override?: (path: string, init: RequestInit) => Response | Promise<Response> | undefined;
  enabled?: boolean; manual?: boolean; language?: InterfaceLanguage; fresh?: boolean; overage?: boolean;
} = {}) {
  vi.spyOn(Date, "now").mockReturnValue(Date.parse(ADMIN_NOW));
  const fetcher = vi.fn(async (path: string, init: RequestInit) => {
    const custom = options.override?.(path, init); if (custom) return custom;
    if (path === "/api/v1/session") return adminJson(adminSession);
    if (path.endsWith("/access")) return adminJson({
      capabilities: options.manual === false ? ["observe"] : ["manual_recovery", "observe"],
      reauthenticated: options.fresh !== false, notifications_enabled: false,
      ...(options.enabled === false ? {} : { web_accounting_enabled: true }),
      observed_at: ADMIN_NOW, sensitive_expires_at: options.fresh === false ? null : "2026-10-11T01:04:00Z"
    });
    if (path.endsWith("/summary")) return adminJson({ observed_at: ADMIN_NOW, has_unread: false });
    if (path.endsWith("/web-accounting")) return adminJson({ ...webQuery, items: [options.overage ? overageItem : webItem], next_operation_id: null });
    if (path.endsWith("/web-quote-prepare")) return adminJson({ proposal: overageProposal() });
    if (path.endsWith("/web-quote-apply") || path.endsWith("/web-quote-status")) return adminJson({ proposal: overageProposal(true) });
    if (path.endsWith("/web-money-recover") || path.endsWith("/web-money-status"))
      return adminJson({ receipt: webReceipt(JSON.parse(init.body as string)) });
    throw new Error("Unexpected web accounting request");
  });
  vi.stubGlobal("fetch", fetcher);
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: window.location.origin }));
  sessions.push(account); await account.check();
  render(<InterfaceLanguageProvider initialLanguage={options.language ?? "en"}>
    <AdministrationProvider account={account}><Surface account={account} /></AdministrationProvider>
  </InterfaceLanguageProvider>);
  return { account, fetcher };
}
async function select(language: InterfaceLanguage = "en") {
  const copy = (s: string) => translateUi(s, language);
  fireEvent.click(await screen.findByRole("button", { name: copy("Read web source fees") }));
  expect(screen.getByRole("heading", { name: copy("Web source fees") })).toHaveFocus();
  fireEvent.click(await screen.findByRole("button", { name: copy("Review saved receipt") }));
  expect(screen.getByRole("heading", { name: copy("Web source fees") })).toHaveFocus();
}
it("keeps older schema access valid and hides unavailable recovery without querying it", async () => {
  expect(isAdministrationAccess({ capabilities: ["observe"], reauthenticated: false })).toBe(true);
  expect(isAdministrationAccess({ capabilities: ["observe"], reauthenticated: false, web_accounting_enabled: true })).toBe(true);
  expect(isAdministrationAccess({ capabilities: ["observe"], reauthenticated: false, web_accounting_enabled: "true" })).toBe(false);
  const { fetcher } = await setup({ enabled: false });
  await waitFor(() => expect(screen.queryByText("Management pending")).not.toBeInTheDocument());
  expect(screen.queryByText("Web source fees")).not.toBeInTheDocument();
  expect(fetcher.mock.calls.some(([path]) => /web-accounting|web-money/.test(path))).toBe(false);
});
it("reads only on request and keeps observe-only access from offering mutation", async () => {
  const { fetcher } = await setup({ manual: false });
  const open = await screen.findByRole("button", { name: "Read web source fees" });
  expect(fetcher.mock.calls.some(([path]) => path.endsWith("/web-accounting"))).toBe(false);
  fireEvent.click(open);
  await screen.findByText("Verified receipt saved; ledger posting pending");
  expect(screen.queryByRole("button", { name: "Review saved receipt" })).not.toBeInTheDocument();
  expect(fetcher.mock.calls.filter(([path]) => path.endsWith("/web-accounting"))).toHaveLength(1);
});
it.each(["en", "zh-CN", "zh-TW"] as const)("posts a selected receipt once, using saved bindings and exact translated copy: %s", async language => {
  const { fetcher } = await setup({ language });
  await select(language);
  const post = screen.getByRole("button", { name: translateUi("Post saved receipt", language) });
  fireEvent.click(post); fireEvent.click(post);
  await screen.findByText(translateUi("The verified receipt is posted and its audit record is saved.", language));
  await waitFor(() => expect(document.activeElement).toHaveTextContent(translateUi("The verified receipt is posted and its audit record is saved.", language)));
  const writes = fetcher.mock.calls.filter(([path]) => path.endsWith("/web-money-recover"));
  expect(writes).toHaveLength(1);
  const body = JSON.parse(writes[0][1].body as string);
  expect(Object.keys(body).sort()).toEqual(["operation_id", "owner_user_id", "receipt_sha256", "request_id"]);
  expect(body).toMatchObject({ owner_user_id: ADMIN_OWNER, operation_id: webItem.operation_id, receipt_sha256: webItem.receipt_sha256 });
  expect(writes[0][1].headers).toBeDefined();
  expect(fetcher.mock.calls.some(([path]) => /research-reports|reauthenticate|rotate/.test(path))).toBe(false);
});
it("does not treat a disconnected posting or a null status read as failure, and never retries the write", async () => {
  let reads = 0;
  const { fetcher } = await setup({ override(path, init) {
    if (path.endsWith("/web-money-recover")) return Promise.reject(new TypeError("Synthetic disconnect"));
    if (path.endsWith("/web-money-status")) return adminJson({ receipt: ++reads === 1 ? null : webReceipt(JSON.parse(init.body as string)) });
  } });
  await select();
  fireEvent.click(screen.getByRole("button", { name: "Post saved receipt" }));
  await screen.findByText("The accounting result is not confirmed. Read this request's saved result before taking further action; it will not be submitted again automatically.");
  fireEvent.click(screen.getByRole("button", { name: "Read saved posting result" }));
  await screen.findByText("No saved audit result was visible at this read. This does not prove that an in-flight request failed. Read again or refresh the accounting records; do not assume the cost is zero.");
  fireEvent.click(screen.getByRole("button", { name: "Read saved posting result" }));
  await screen.findByText("The verified receipt is posted and its audit record is saved.");
  const calls = fetcher.mock.calls.filter(([path]) => /web-money-/.test(path));
  expect(calls.map(([path]) => path.split("/").at(-1))).toEqual(["web-money-recover", "web-money-status", "web-money-status"]);
  expect(new Set(calls.map(([, init]) => init.body)).size).toBe(1);
});
it("blocks an expired management confirmation but keeps read-only records available", async () => {
  const { fetcher } = await setup({ fresh: false });
  await select();
  expect(screen.getByRole("button", { name: "Post saved receipt" })).toBeDisabled();
  expect(screen.getByText("Confirm your sign-in before posting a saved receipt.")).toBeInTheDocument();
  expect(fetcher.mock.calls.some(([path]) => path.endsWith("/web-money-recover"))).toBe(false);
});
it("checks expiry again at submit without dropping the focused control", async () => {
  const { fetcher } = await setup();
  await select();
  const post = screen.getByRole("button", { name: "Post saved receipt" });
  post.focus();
  vi.spyOn(Date, "now").mockReturnValue(Date.parse(ADMIN_NOW) + 301_000);
  await act(async () => fireEvent.click(post));
  expect(post).toBeDisabled();
  expect(post).toHaveFocus();
  expect(fetcher.mock.calls.some(([path]) => path.endsWith("/web-money-recover"))).toBe(false);
});
it("preserves a known refusal, with a read action rather than automatically reposting", async () => {
  const { fetcher } = await setup({ override: path => path.endsWith("/web-money-recover")
    ? adminJson(null, 409, "recovery_conflict") : undefined });
  await select();
  fireEvent.click(screen.getByRole("button", { name: "Post saved receipt" }));
  await screen.findByText("Receipt posting was refused. Existing cost and reservation protections remain. Read the saved result and refresh the records.");
  expect(screen.queryByRole("button", { name: "Post saved receipt" })).not.toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Read saved posting result" })).toBeEnabled();
  expect(fetcher.mock.calls.filter(([path]) => path.endsWith("/web-money-recover"))).toHaveLength(1);
});
it("refuses missing, contradictory and foreign accounting fields without interpreting them as zero", () => {
  expect(isWebAccountingItem(webItem)).toBe(true);
  for (const key of ["actual_usd_nano", "actual_credits", "verified_usd_nano", "receipt_sha256", "money_status",
    "assessed_usd_nano", "original_assessed_usd_nano", "budget_assessed_at"]) {
    const row: Record<string, unknown> = { ...webItem }; delete row[key];
    expect(isWebAccountingItem(row)).toBe(false);
  }
  for (const fields of [{ actual_usd_nano: 0 }, { held_usd_nano: 0 }, { source: { toString: null } },
    { money_status: "posted" }, { money_status: "unknown" }, { actual_credits: "-1" }, { quote_review_required: true }])
    expect(isWebAccountingItem({ ...webItem, ...fields })).toBe(false);
  const guard = webAccountingEnvelope(webQuery), wrap = (data: unknown) => ({ data, errors: [], warnings: [] });
  const page = { ...webQuery, items: [webItem], next_operation_id: null };
  expect(guard(wrap(page))).toBe(true);
  expect(guard(wrap({ ...page, owner_user_id: webItem.attempt_id }))).toBe(false);
  expect(guard(wrap({ ...page, items: [webItem, webItem] }))).toBe(false);
  expect(guard(wrap({ ...page, next_operation_id: webItem.operation_id }))).toBe(false);
});
it("keeps verified zero distinct from unknown and validates a returned posting against the selected receipt", () => {
  expect(isWebAccountingItem({ ...webItem, money_status: "posted", actual_usd_nano: 0, verified_usd_nano: 0, held_usd_nano: 0 })).toBe(true);
  expect(isWebAccountingItem({ ...webItem, money_status: "unknown", receipt_sha256: null, verified_usd_nano: null })).toBe(true);
  const request: WebMoneyRequest = { request_id: crypto.randomUUID(), owner_user_id: ADMIN_OWNER,
    operation_id: webItem.operation_id, receipt_sha256: webItem.receipt_sha256! };
  const guard = webMoneyEnvelope(request, webItem), wrap = (receipt: unknown) => ({ data: { receipt }, errors: [], warnings: [] });
  expect(guard(wrap(null))).toBe(true);
  expect(guard(wrap(webReceipt(request)))).toBe(true);
  for (const changed of [{ request_id: crypto.randomUUID() }, { actual_usd_nano: 0 }, { owner_user_id: webItem.attempt_id },
    { receipt_sha256: "f".repeat(64) }, { before_journal_sha256: "d".repeat(64) }])
    expect(guard(wrap({ ...webReceipt(request), ...changed }))).toBe(false);
  expect(guard(wrap({ ...webReceipt(request), actor_user_id: null }))).toBe(false);
});

function assessedItem(status: "budget_assessed" | "posting_pending" | "posted" = "budget_assessed", reserve = 8_000_000): WebAccountingItem {
  return { ...webItem, reserved_usd_nano: reserve, held_usd_nano: 0,
    actual_usd_nano: status === "posted" ? 0 : null,
    verified_usd_nano: status === "budget_assessed" ? null : 0,
    receipt_sha256: status === "budget_assessed" ? null : "a".repeat(64),
    money_status: status, assessed_usd_nano: status === "posted" ? 0 : reserve,
    original_assessed_usd_nano: reserve, budget_assessed_at: ADMIN_NOW };
}
it("separates assessed zero, pending actual receipts and posted actuals without losing the original assessment", () => {
  for (const status of ["budget_assessed", "posting_pending", "posted"] as const)
    for (const reserve of [0, 8_000_000]) expect(isWebAccountingItem(assessedItem(status, reserve))).toBe(true);
  const row = assessedItem();
  for (const altered of [
    { assessed_usd_nano: 0 }, { original_assessed_usd_nano: null }, { original_assessed_usd_nano: 1 },
    { budget_assessed_at: null }, { budget_assessed_at: "2000-01-01T00:00:00Z" },
    { budget_assessed_at: "2026-10-11T01:00:00" }, { held_usd_nano: 8_000_000 },
    { actual_usd_nano: 0 }, { actual_credits: null, held_credits: "1" },
    { actual_credits: "1.01" }, { state: "returned" }, { money_status: "unknown" },
    { money_status: "posting_pending" }
  ]) expect(isWebAccountingItem({ ...row, ...altered })).toBe(false);
  expect(isWebAccountingItem({ ...webItem, money_status: "budget_assessed" })).toBe(false);
  expect(isWebAccountingItem({ ...assessedItem("posted"), assessed_usd_nano: 8_000_000 })).toBe(false);
});
it.each(["en", "zh-CN", "zh-TW"] as const)("shows assessed budget as distinct from unknown actual cost, with no new write: %s", async language => {
  const copy = (text: string) => translateUi(text, language);
  const { fetcher } = await setup({ language, override: path => path.endsWith("/web-accounting")
    ? adminJson({ ...webQuery, items: [assessedItem()], next_operation_id: null }) : undefined });
  fireEvent.click(await screen.findByRole("button", { name: copy("Read web source fees") }));
  await screen.findByText(copy("Budget consumption recorded; actual cost unknown"));
  expect(screen.getByText(copy("Conservative budget consumption"))).toBeInTheDocument();
  fireEvent.click(screen.getByText(copy("Budget accounting basis")));
  expect(screen.getByText(copy("Original assessed reserve"))).toBeInTheDocument();
  expect(screen.getByText(copy("This amount no longer holds an active unknown-risk reservation. An attributable USD receipt is still required for actual-cost reconciliation; automatic completion is not promised."))).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: copy("Review saved receipt") })).not.toBeInTheDocument();
  expect(fetcher.mock.calls.some(([path]) => /web-money-|web-quote-/.test(path))).toBe(false);
});
it("preserves the posting action for a later receipt and explains replacement after actual posting", async () => {
  await setup({ override: path => path.endsWith("/web-accounting")
    ? adminJson({ ...webQuery, items: [assessedItem("posting_pending")], next_operation_id: null }) : undefined });
  await select();
  expect(screen.getByRole("button", { name: "Post saved receipt" })).toBeEnabled();
  cleanup();
  await setup({ override: path => path.endsWith("/web-accounting")
    ? adminJson({ ...webQuery, items: [assessedItem("posted")], next_operation_id: null }) : undefined });
  fireEvent.click(await screen.findByRole("button", { name: "Read web source fees" }));
  await screen.findByText("Verified source cost posted");
  fireEvent.click(screen.getByText("Budget accounting basis"));
  expect(screen.getByText("The posted actual amount replaced the conservative budget consumption. The original assessment remains in the audit history and is not charged twice.")).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Review saved receipt" })).not.toBeInTheDocument();
});

async function selectOverage(language: InterfaceLanguage = "en") {
  fireEvent.click(await screen.findByRole("button", { name: translateUi("Read web source fees", language) }));
  fireEvent.click(await screen.findByRole("button", { name: translateUi("Review recorded overage", language) }));
}
const reviewSaved = "The historical overage review is saved. Original costs and budgets are unchanged; this review applies only to its exact approved quote.";
it.each(["en", "zh-CN", "zh-TW"] as const)("reviews only the selected server proposal once: %s", async language => {
  const { fetcher } = await setup({ overage: true, language });
  await selectOverage(language);
  const post = await screen.findByRole("button", { name: translateUi("Confirm recorded overage review", language) });
  fireEvent.click(post); fireEvent.click(post);
  await screen.findByText(translateUi(reviewSaved, language));
  const writes = fetcher.mock.calls.filter(([path]) => path.endsWith("/web-quote-apply"));
  expect(writes).toHaveLength(1);
  expect(JSON.parse(writes[0][1].body as string)).toEqual({
    owner_user_id: ADMIN_OWNER, operation_id: overageItem.operation_id, receipt_sha256: overageItem.receipt_sha256,
    proposal_sha256: overageProposal().proposal_sha256
  });
});
it("finds the exact review after disconnect without treating an absent audit as restored admission", async () => {
  let reads = 0;
  const { fetcher } = await setup({ overage: true, override(path) {
    if (path.endsWith("/web-quote-apply")) return Promise.reject(new TypeError("Synthetic disconnect"));
    if (path.endsWith("/web-quote-status")) return adminJson({ proposal: ++reads === 1 ? null : overageProposal(true) });
  } });
  await selectOverage();
  fireEvent.click(await screen.findByRole("button", { name: "Confirm recorded overage review" }));
  await screen.findByText("The review result is not confirmed. Read its saved audit before taking further action; this review will not be submitted again automatically.");
  fireEvent.click(screen.getByRole("button", { name: "Read saved overage review" }));
  await screen.findByText("No matching saved review was visible. This does not prove that an in-flight review failed, or that admission is restored.");
  fireEvent.click(screen.getByRole("button", { name: "Read saved overage review" }));
  await screen.findByText(reviewSaved);
  const requests = fetcher.mock.calls.filter(([path]) => /web-quote-(apply|status)$/.test(path));
  expect(requests.map(([path]) => path.split("/").at(-1))).toEqual(["web-quote-apply", "web-quote-status", "web-quote-status"]);
  expect(new Set(requests.map(([, init]) => init.body)).size).toBe(1);
});
it("does not invent a price proposal when the adopted policy is unavailable", async () => {
  const { fetcher } = await setup({ overage: true, override: path => path.endsWith("/web-quote-prepare") ? adminJson({ proposal: null }) : undefined });
  await selectOverage();
  await screen.findByText("No applicable approved price correction is available. The existing hold remains; no price or budget was changed.");
  expect(screen.queryByRole("button", { name: "Confirm recorded overage review" })).not.toBeInTheDocument();
  expect(fetcher.mock.calls.some(([path]) => path.endsWith("/web-quote-apply"))).toBe(false);
});
it("retains focus and rechecks sensitive expiry before an overage review", async () => {
  const { fetcher } = await setup({ overage: true });
  await selectOverage();
  const post = await screen.findByRole("button", { name: "Confirm recorded overage review" });
  post.focus();
  vi.spyOn(Date, "now").mockReturnValue(Date.parse(ADMIN_NOW) + 301_000);
  await act(async () => fireEvent.click(post));
  expect(post).toBeDisabled(); expect(post).toHaveFocus();
  expect(fetcher.mock.calls.some(([path]) => path.endsWith("/web-quote-apply"))).toBe(false);
});
it("keeps a policy-change refusal explicit and never automatically retries", async () => {
  const { fetcher } = await setup({ overage: true, override: path => path.endsWith("/web-quote-apply") ? adminJson(null, 409, "recovery_conflict") : undefined });
  await selectOverage();
  fireEvent.click(await screen.findByRole("button", { name: "Confirm recorded overage review" }));
  await screen.findByText("The review was refused or its approved quote changed. Existing cost protections remain; read the saved result and refresh the records.");
  expect(fetcher.mock.calls.filter(([path]) => path.endsWith("/web-quote-apply"))).toHaveLength(1);
});
it("validates the proposal's owner, receipt, actual amount and risk bound", () => {
  const p = overageProposal(), wrap = (proposal: unknown) => ({ data: { proposal }, errors: [], warnings: [] });
  const guard = webQuoteEnvelope(p.request, overageItem, p.proposal_sha256);
  expect(guard(wrap(p))).toBe(true); expect(guard(wrap(null))).toBe(true);
  for (const altered of [
    { ...p, actual_usd_nano: 0 }, { ...p, reviewed_by: "00000000-0000-0000-0000-000000000000" },
    { ...p, proposal_sha256: "e".repeat(64) }, { ...p, request: { ...p.request, owner_user_id: webItem.attempt_id } },
    { ...p, request: { ...p.request, replacement_quote: { ...p.request.replacement_quote, reserve_usd_nano: 8_000_000 } } }
  ]) expect(guard(wrap(altered))).toBe(false);
});
