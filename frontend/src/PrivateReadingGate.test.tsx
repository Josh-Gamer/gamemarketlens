/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { AccountControls, AccountSessionProvider, PrivateWorkspace } from "./AccountSessionBoundary";
import { AccountSession } from "./accountSession";
import { BffTransport } from "./bffTransport";

const active = { authenticated: true, csrf_token: "c1.test." + "a".repeat(43), session: {
  session_id: "00000000-0000-0000-0000-000000000001", created_at: "2026-09-11T00:00:00Z",
  last_seen_at: "2026-09-11T01:00:00Z", idle_expires_at: "2026-09-11T02:00:00Z", absolute_expires_at: "2026-09-12T00:00:00Z" } };
const reply = () => new Response(JSON.stringify({ data: active, errors: [], warnings: [] }),
  { headers: { "Content-Type": "application/json" } });
let account: AccountSession;
afterEach(() => act(() => account?.dispose()));
async function setup() {
  let finish!: (value: Response) => void;
  const pending = new Promise<Response>(resolve => { finish = resolve; });
  const fetcher = vi.fn().mockResolvedValueOnce(reply()).mockReturnValue(pending);
  vi.stubGlobal("fetch", fetcher);
  account = new AccountSession(new BffTransport({ kind: "protected", origin: window.location.origin }));
  const change = vi.fn(), action = vi.fn();
  render(<AccountSessionProvider account={account}><AccountControls statusOnly />
    <a href="#public">Public destination</a>
    <PrivateWorkspace preserveReading><h2 tabIndex={-1}>Saved research</h2>
      <form onSubmit={action}><input aria-label="Retained draft" onChange={change} />
        <button type="submit" onClick={action}>Generate</button>
        <button type="button" onClick={action}>Delete</button>
        <button type="button" onClick={action}>Download</button>
      </form><a href="#source" onClick={action}>Source link</a>
      <details><summary>Original source</summary><p>Exact saved wording</p></details>
    </PrivateWorkspace></AccountSessionProvider>);
  const heading = await screen.findByRole("heading", { name: "Saved research" });
  return { heading, fetcher, finish, action, change };
}

it("keeps saved reading accessible while denying form, click and keyboard actions until confirmed", async () => {
  const { heading, fetcher, finish, action, change } = await setup();
  const input = screen.getByLabelText("Retained draft"), link = screen.getByText("Source link");
  const lease = account.lease();
  let checking!: Promise<void>; act(() => { checking = account.check(); });
  expect(heading).toBeVisible();
  expect(screen.getByRole("region", { name: "Protected report workspace" })).toBeVisible();
  expect(input).toBeDisabled();
  for (const name of ["Generate", "Delete", "Download"]) {
    const button = screen.getByRole("button", { name }); expect(button).toBeDisabled(); fireEvent.click(button);
  }
  expect(fireEvent.click(link)).toBe(false);
  expect(fireEvent.keyDown(link, { key: "Enter" })).toBe(false);
  expect(fireEvent.keyDown(heading, { key: "PageDown" })).toBe(true);
  expect(fireEvent.keyDown(heading, { key: "c", ctrlKey: true })).toBe(true);
  expect(fireEvent.keyDown(link, { key: "Tab" })).toBe(true);
  fireEvent.change(input, { target: { value: "blocked" } });
  fireEvent.submit(input.closest("form")!);
  expect(action).not.toHaveBeenCalled(); expect(change).not.toHaveBeenCalled();
  expect(lease.current()).toBe(false); expect(() => account.lease()).toThrow();
  expect(fetcher).toHaveBeenCalledTimes(2);
  await act(async () => { finish(reply()); await checking; });
  expect(heading).toBeVisible(); expect(lease.current()).toBe(true);
  expect(screen.getByRole("button", { name: "Download" })).toBeEnabled();
  expect(fetcher).toHaveBeenCalledTimes(2);
});

it.each([false, true])("restores focus lost to native disabling only without a new user choice (%s)", async userChoice => {
  const { finish } = await setup();
  const input = screen.getByLabelText("Retained draft");
  input.focus();
  let checking!: Promise<void>; act(() => { checking = account.check(); });
  // jsdom does not blur disabled descendants as Chrome does; model that native focus event.
  input.blur();
  const publicLink = screen.getByRole("link", { name: "Public destination" });
  if (userChoice) publicLink.focus();
  await act(async () => { finish(reply()); await checking; });
  expect(userChoice ? publicLink : input).toHaveFocus();
});
