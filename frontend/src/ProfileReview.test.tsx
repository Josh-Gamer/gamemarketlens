/** @vitest-environment-options {"url":"https://127.0.0.1:8443/account?quality-study=profile-review&igdb_id=704"} */
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { AccountSession } from "./accountSession";
import { BffTransport } from "./bffTransport";
import { InterfaceLanguageProvider } from "./i18n/InterfaceLanguage";
import ProfileReview from "./ProfileReview";

const csrf = "c1.test." + "z".repeat(43);
const sample = {
  action: "review_profile", igdb_id: 704, title: "Synthetic Oak", game_status: "Early Access", game_type: "DLC",
  windows_dates: [1609459200], has_past_windows_full_release_row: true,
  has_parent_or_version: true, truncated: true, requests: 4
};
const accounts: AccountSession[] = [];
afterEach(() => {
  cleanup();
  accounts.splice(0).forEach(account => account.dispose());
  vi.unstubAllGlobals();
});

function json(data: unknown) {
  return new Response(JSON.stringify({ data, warnings: [], errors: [] }),
    { headers: { "Content-Type": "application/json" } });
}

async function setup(reply: () => Response | Promise<Response> = () => json(sample)) {
  const paths: string[] = [];
  const calls: RequestInit[] = [];
  const date = (offset: number) => new Date(Date.now() + offset).toISOString();
  const session = { session_id: "00000000-0000-0000-0000-000000000002",
    created_at: date(-1000), last_seen_at: date(0), idle_expires_at: date(1800000), absolute_expires_at: date(14400000) };
  vi.stubGlobal("fetch", async (url: RequestInfo, init: RequestInit) => {
    paths.push(String(url));
    if (String(url) === "/api/v1/session") return json({ authenticated: true, csrf_token: csrf, session });
    calls.push(init);
    return reply();
  });
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: location.origin }));
  accounts.push(account);
  await account.check();
  return { account, paths, calls };
}

function fill(id = "704", title = sample.title) {
  const [name, number] = screen.getAllByRole("textbox");
  fireEvent.change(name, { target: { value: title } });
  fireEvent.change(number, { target: { value: id } });
  return screen.getByRole("button");
}

it("requires an explicit valid selection, posts once and locks the reviewed target across remounts", async () => {
  const { account, calls, paths } = await setup();
  const view = render(<ProfileReview account={account} />);
  for (const box of screen.getAllByRole("textbox")) expect(box).toHaveValue("");
  for (const invalid of ["0", "01", "2e2", "2147483648", "704 "]) expect(fill(invalid)).toBeDisabled();
  expect(fill("704", "  ")).toBeDisabled();
  const button = fill();
  expect(paths).toEqual(["/api/v1/session"]);
  fireEvent.click(button);
  fireEvent.click(button);
  expect(button).toBeDisabled();
  await screen.findByText("Profile received.");
  expect(screen.getByText("2021-01-01")).toBeInTheDocument();
  expect(screen.getByText("Early access")).toBeInTheDocument();
  expect(screen.getByText("DLC")).toBeInTheDocument();
  expect(screen.getByText(/first 12/)).toBeInTheDocument();
  expect(button).toBeDisabled();
  expect(calls[0]).toMatchObject({ method: "POST", redirect: "error", credentials: "same-origin", cache: "no-store" });
  expect(new Headers(calls[0].headers).get("X-GMI-CSRF")).toBe(csrf);
  expect(JSON.parse(String(calls[0].body))).toEqual({
    action: "review_profile", igdb_id: 704, selected_title: sample.title
  });
  fireEvent.click(screen.getByRole("button", { name: "Check another game" }));
  expect(screen.queryByText("2021-01-01")).toBeNull();
  expect(fill("704")).toBeDisabled();
  expect(fill("705")).toBeEnabled();
  view.unmount();
  render(<ProfileReview account={account} />);
  expect(fill("704", "Different title")).toBeDisabled();
  expect(fill("705")).toBeEnabled();
  expect(paths).toEqual(["/api/v1/session", "/api/v1/game-identities/trial/prepare"]);
});

const assessment = {
  version: "windows-release-v1", verdict: "supported", source: "igdb", kind: "Main Game", overall: null,
  checked: 32, retained: 32, windows_full: 1, conflicts: 0, coverage: "complete"
};
const reviewed = {
  ...sample, game_type: "Main Game", game_status: null, has_parent_or_version: false,
  windows_dates: Array.from({ length: 32 }, (_, i) => 1609459200 + i * 86400),
  release_assessment: assessment, truncated: false
};

it.each([
  ["en", "Supported by evidence", "Overall IGDB status · Not reported", "All received records retained."],
  ["zh-CN", "有证据支持", "IGDB 整体状态 · 未提供", "已保留全部收到的记录。"],
  ["zh-TW", "有證據支持", "IGDB 整體狀態 · 未提供", "已保留全部收到的紀錄。"]
] as const)("shows the Windows verdict independently of the overall status and retains all dates in %s",
  async (language, finding, overall, coverage) => {
    const { account, calls } = await setup(() => json(reviewed));
    render(<InterfaceLanguageProvider initialLanguage={language}><ProfileReview account={account} /></InterfaceLanguageProvider>);
    fireEvent.click(fill());
    const last = await screen.findByText(/2021-02-01/);
    expect(last.textContent?.split(", ")).toHaveLength(32);
    expect(last.closest("section")).toHaveTextContent(finding);
    expect(last.closest("section")).toHaveTextContent(overall);
    expect(last.closest("section")).toHaveTextContent(coverage);
    expect(calls).toHaveLength(1);
  });

it("keeps the conflict and the retention gap distinct from the date-only display", async () => {
  const { account } = await setup(() => json({
    ...reviewed, windows_dates: [1609459200], truncated: true,
    release_assessment: { ...assessment, verdict: "conflict", source: "none", conflicts: 1, retained: 15, coverage: "limited" }
  }));
  render(<ProfileReview account={account} />);
  fireEvent.click(fill());
  const section = (await screen.findByText("2021-01-01")).closest("section");
  expect(section).toHaveTextContent("Conflicting evidence");
  expect(section).toHaveTextContent("Some checked records were omitted.");
  expect(section).toHaveTextContent("Checked 32 · retained 15 · Windows Full Release 1 · conflicting Windows records 1");
  expect(section).toHaveTextContent("Only dated Windows entries are listed above.");
  expect(section).not.toHaveTextContent(/first 12|Supported by evidence/);
});

it.each([
  { release_assessment: null }, { has_parent_or_version: true }, { game_status: "Early Access" },
  { truncated: true }, { has_past_windows_full_release_row: false },
  { windows_dates: Array(33).fill(1) }, { windows_dates: [] }
])("rejects contradictory assessed profiles and prevents replay %#", async patch => {
  const { account, calls } = await setup(() => json({ ...reviewed, ...patch }));
  render(<ProfileReview account={account} />);
  const button = fill();
  fireEvent.click(button);
  await screen.findByText(/Do not resubmit/);
  expect(button).toBeDisabled();
  expect(screen.queryByText(/Supported by evidence/)).toBeNull();
  expect(calls).toHaveLength(1);
});

it.each([
  { title: "other" }, { igdb_id: 705 }, { requests: 5 }, { action: "review_source" },
  { unexpected: "RAW-DIAGNOSTIC" }, { windows_dates: [] }, { windows_dates: [-1] },
  { windows_dates: [1.5] }, { windows_dates: Array(13).fill(1) }, { game_status: 1 },
  { game_type: "X".repeat(181) }, { truncated: null }, { has_parent_or_version: "true" }
])("rejects mismatched or malformed evidence without retry %#", async patch => {
  const { account, calls } = await setup(() => json({ ...sample, ...patch }));
  render(<ProfileReview account={account} />);
  const button = fill();
  fireEvent.click(button);
  await screen.findByText(/Do not resubmit/);
  expect(button).toBeDisabled();
  fireEvent.click(button);
  expect(calls).toHaveLength(1);
  expect(screen.queryByText(/RAW-DIAGNOSTIC|2021-01-01/)).toBeNull();
});

it("locks the request after a lost response and never displays the raw error", async () => {
  const { account, calls } = await setup(() => { throw Error("RAW-ERROR"); });
  render(<ProfileReview account={account} />);
  const button = fill();
  fireEvent.click(button);
  await screen.findByText(/Do not resubmit/);
  fireEvent.click(button);
  expect(calls).toHaveLength(1);
  expect(screen.queryByText(/RAW-ERROR/)).toBeNull();
});

it("discards late replies when the account changes and clears the private form on logout", async () => {
  let finish!: (result: Response) => void;
  const pending = new Promise<Response>(resolve => { finish = resolve; });
  const first = await setup(() => pending);
  const view = render(<ProfileReview account={first.account} />);
  fireEvent.click(fill());
  await screen.findByText(/Checking IGDB/);
  expect(first.calls).toHaveLength(1);
  const second = await setup();
  view.rerender(<ProfileReview account={second.account} />);
  await act(async () => { finish(json(sample)); await pending; });
  expect(screen.queryByText("2021-01-01")).toBeNull();
  for (const box of screen.getAllByRole("textbox")) expect(box).toHaveValue("");
  expect(fill()).toBeEnabled();
  act(() => second.account.dispose());
  expect(screen.queryByRole("textbox")).toBeNull();
  expect(second.calls).toHaveLength(0);
});

it.each(["zh-CN", "zh-TW"] as const)("localizes the review and hides unrecognized source strings in %s", async language => {
  const { account } = await setup(() => json({ ...sample, game_status: "SYNTHETIC-UNKNOWN" }));
  render(<InterfaceLanguageProvider initialLanguage={language}><ProfileReview account={account} /></InterfaceLanguageProvider>);
  fireEvent.click(fill());
  await screen.findByText(language === "zh-CN" ? "已收到游戏资料。" : "已收到遊戲資料。");
  expect(screen.getByText("其他")).toBeInTheDocument();
  expect(screen.queryByText("SYNTHETIC-UNKNOWN")).toBeNull();
});
