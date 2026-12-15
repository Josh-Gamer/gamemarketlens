/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { AccountSession } from "./accountSession";
import { BffTransport } from "./bffTransport";
import LookupCommand from "./LookupCommand";

const seal = "d".repeat(64);
const csrf = "c1.test." + "z".repeat(43);
const accounts: AccountSession[] = [];
afterEach(() => act(() => accounts.splice(0).forEach(account => account.dispose())));

async function setup(result: string) {
  const calls: RequestInit[] = [];
  const json = (data: unknown) => new Response(JSON.stringify({ data, warnings: [], errors: [] }),
    { headers: { "Content-Type": "application/json" } });
  vi.stubGlobal("fetch", async (url: RequestInfo, init: RequestInit) => {
    if (String(url) === "/api/v1/session") {
      const date = (offset: number) => new Date(Date.now() + offset).toISOString();
      return json({ authenticated: true, csrf_token: csrf, session: { session_id: "00000000-0000-0000-0000-000000000002",
        created_at: date(-1000), last_seen_at: date(0), idle_expires_at: date(1800000), absolute_expires_at: date(14400000) } });
    }
    expect(String(url)).toBe("/api/v1/quality-study/exact-lookup");
    calls.push(init);
    return json({ status: "closed", clearance: result });
  });
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: location.origin }));
  accounts.push(account);
  await account.check();
  render(<LookupCommand account={account} />);
  const input = screen.getByLabelText(/Reviewed plan/);
  const button = screen.getByRole("button");
  const sample = JSON.stringify({ title: "Synthetic Meadow", manifest: {
    order: { subject: 27, clearance: seal }, turn: "bound", assignment: {}, clearance: {}
  }, review: {} });
  const raw = new TextEncoder().encode(sample);
  const name = Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256", raw)),
    n => n.toString(16).padStart(2, "0")).join("") + ".lookup.json";
  const select = (name: string) => fireEvent.change(input, { target: {
    files: [{ name, size: raw.length, arrayBuffer: async () => raw.buffer }]
  } });
  select("a".repeat(64) + ".lookup.json");
  await screen.findByText("Plan or digest mismatch.");
  expect(button).toBeDisabled();
  select(name);
  await waitFor(() => expect(button).toBeEnabled());
  expect(calls).toHaveLength(0);
  fireEvent.click(button);
  fireEvent.click(button);
  return { calls, button, input, sample };
}

it.each([true, false])("only confirms matching clearance and never replays (%s)", async matched => {
  const { calls, input, button, sample } = await setup(matched ? seal : "e".repeat(64));
  await screen.findByText(matched ? /Match confirmed/ : /Do not resubmit/);
  expect(button).toBeDisabled();
  expect(input).toBeDisabled();
  expect(calls).toHaveLength(1);
  expect(calls[0]).toMatchObject({ method: "POST", credentials: "same-origin", cache: "no-store", body: sample });
  expect(new Headers(calls[0].headers).get("X-GMI-CSRF")).toBe(csrf);
});
