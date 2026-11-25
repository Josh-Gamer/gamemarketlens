/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { AccountSession } from "./accountSession";
import { BffTransport } from "./bffTransport";
import QualityStudy from "./QualityStudy";

const accounts: AccountSession[] = [];
afterEach(() => {
  act(() => accounts.splice(0).forEach(a => a.dispose()));
  vi.unstubAllGlobals();
});

it.each([false, true])("reserves, submits once and retrieves under the selected protocol (paired %s)", async paired => {
  const calls: unknown[] = [];
  const csrf = "c1.test." + "a".repeat(43);
  const id = "00000000-0000-0000-0000-000000000001";
  const confirm = "00000000-0000-0000-0000-00000000000f";
  function json(data: unknown) {
    return new Response(JSON.stringify({ data, warnings: [], errors: [] }), { headers: { "Content-Type": "application/json" } });
  }
  vi.stubGlobal("fetch", (input: RequestInfo, init: RequestInit) => {
    if (String(input) === "/api/v1/session") {
      const date = (offset: number) => new Date(Date.now() + offset).toISOString();
      return Promise.resolve(json({ authenticated: true, csrf_token: csrf, session: { session_id: id,
        created_at: date(-1000), last_seen_at: date(0), idle_expires_at: date(1800000), absolute_expires_at: date(14400000) } }));
    }
    expect(String(input)).toBe("/api/v1/quality-study");
    expect(new Headers(init.headers).get("X-GMI-CSRF")).toBe(csrf);
    calls.push(JSON.parse(String(init.body)));
    const data = { ordinal: paired ? 19 : 1, operation: id, ...(paired ? { request_sha256: "a".repeat(64) } : {}) };
    if (calls.length === 1) return Promise.resolve(json({ ...data, state: "reserved" }));
    if (calls.length === 2) return Promise.resolve(json({ ...data, state: "bound", provider_status: "queued" }));
    if (paired) return Promise.resolve(json({ ...data, state: "settled", provider_status: "completed",
      verdict: "usable", actual_nano_usd: 19550, parsed_sha256: "c".repeat(64), response_sha256: "b".repeat(64), next_ordinal: 20 }));
    return Promise.resolve(json({ ...data, state: "settled", review_status: "validated", provider_status: "completed",
      actual_nano_usd: 19550, edition_sha256: "a".repeat(64), response_sha256: "b".repeat(64),
      decisions: [{ unit_id: "u1", action: "revise" }] }));
  });
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: location.origin }));
  accounts.push(account);
  await account.check();
  render(<QualityStudy account={account} paired={paired} />);
  if (paired) fireEvent.change(screen.getByRole("combobox"), { target: { value: "19" } });
  expect(calls).toEqual([]);
  const check = screen.getByRole("button", { name: "Reserve or retrieve this case" });
  fireEvent.click(check);
  const submit = await screen.findByRole("button", { name: "Submit confirmed case" });
  expect(submit).toBeDisabled();
  fireEvent.change(screen.getByLabelText("Reservation confirmation"), { target: { value: confirm } });
  fireEvent.click(submit);
  expect(await screen.findByText(/The provider received this case/)).toBeInTheDocument();
  expect(screen.queryByDisplayValue(confirm)).not.toBeInTheDocument();
  fireEvent.click(check);
  expect(await screen.findByText("Receipt settled")).toBeInTheDocument();
  expect(screen.getByText(paired ? /"next_ordinal": 20/ : /"unit_id": "u1"/)).toBeInTheDocument();
  const body = paired ? { ordinal: "19", experiment: "paired" } : { ordinal: "1" };
  expect(calls).toEqual([body, { ...body, confirmation: confirm }, body]);
});
