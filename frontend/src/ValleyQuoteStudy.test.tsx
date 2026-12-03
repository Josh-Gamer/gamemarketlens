/** @vitest-environment-options {"url":"https://127.0.0.1:8443/"} */
import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { AccountSession } from "./accountSession";
import { BffTransport } from "./bffTransport";
import QualityStudy from "./QualityStudy";
import QuoteStudyResult from "./QuoteStudyResult";
import { readQuotePassages, valleyQuoteOutcome } from "./valleyQuoteOutcome";

const ids = ["claim-35988096fc7f", "claim-1f2a1539b4fa", "claim-6b3a0a6f44b9"];
const passages = Object.fromEntries(ids.map(id => [id, { en: "A reader passage", "zh-CN": "一段简体", "zh-TW": "一段繁體" }]));
const operation = "8dff91fd-dec7-55c9-8d74-d62968101e88";
const sha = "a".repeat(64);
const accounts: AccountSession[] = [];
afterEach(() => {
  act(() => accounts.splice(0).forEach(account => account.dispose()));
  vi.unstubAllGlobals();
});

it("checks the three comments without a reservation and reserves only the chosen study stage", async () => {
  const requests: Record<string, unknown>[] = [];
  function reply(data: unknown) {
    return new Response(JSON.stringify({ data, warnings: [], errors: [] }), { headers: { "Content-Type": "application/json" } });
  }
  vi.stubGlobal("fetch", async (url: string, init: RequestInit) => {
    if (url === "/api/v1/session") {
      const at = (offset: number) => new Date(Date.now() + offset).toISOString();
      return reply({ authenticated: true, csrf_token: "c1.test." + "a".repeat(43), session: {
        session_id: operation, created_at: at(-1000), last_seen_at: at(0), idle_expires_at: at(1800000),
        absolute_expires_at: at(14400000),
      } });
    }
    expect(url).toBe("/api/v1/quality-study/valley-quotes");
    const request = JSON.parse(String(init.body));
    requests.push(request);
    if (request.ordinal === "0") return reply({ state: "preview", ordinal: 0, next_ordinal: 100,
      request_sha256: sha, material_sha256: "807052ce4fa44e875954b171c66e9d7613ba11c13eb576d32e25d80c42f37b6e" });
    return reply({ state: "reserved", ordinal: 100, operation, request_sha256: sha });
  });
  const account = new AccountSession(new BffTransport({ kind: "protected", origin: location.origin }));
  accounts.push(account);
  await account.check();
  render(<QualityStudy account={account} valleyQuotes />);
  const edit = screen.getByLabelText(/Three saved reviews/);
  const preview = screen.getByRole("button", { name: "Check the three reviews" });
  expect(preview).toBeDisabled();
  expect(screen.getByRole("option", { name: /100 · Content review/ })).toBeDisabled();
  fireEvent.change(edit, { target: { value: JSON.stringify(passages) } });
  fireEvent.click(preview);
  expect(await screen.findByText("Saved report, reviews and wording in all three languages verified.")).toBeInTheDocument();
  fireEvent.change(screen.getByRole("combobox"), { target: { value: "100" } });
  fireEvent.click(screen.getByRole("button", { name: "Reserve or retrieve this case" }));
  expect(await screen.findByLabelText("Reservation confirmation")).toBeInTheDocument();
  fireEvent.change(edit, { target: { value: "{}" } });
  expect(screen.queryByLabelText("Reservation confirmation")).not.toBeInTheDocument();
  expect(screen.getByRole("combobox")).toHaveValue("0");
  expect(requests).toEqual(["0", "100"].map(ordinal => ({ ordinal, experiment: "valley_quotes", passages })));
});

it("rejects unrelated inputs and an otherwise valid decision pointing to a neighboring comment", () => {
  expect(readQuotePassages(JSON.stringify({ ...passages, other: passages[ids[0]] }))).toBeNull();
  const accepted = { claim_id: ids[0], fact_id: "fact-fea8b2847c84", language: "en",
    section: "weaknesses_and_player_pain_points", reason: "Supported with attribution", status: "returned",
    source_credit: "Single Steam reviewer", reading: "Attributed observation", source_fallback: null };
  const result = { state: "settled", ordinal: 100, operation, provider_status: "completed", verdict: "usable",
    actual_nano_usd: 350000, request_sha256: sha, parsed_sha256: sha, response_sha256: sha,
    next_ordinal: 101, decisions: [accepted], passages: [] };
  expect(valleyQuoteOutcome(result)).toBe(true);
  expect(valleyQuoteOutcome({ ...result, next_ordinal: 103 })).toBe(false);
  expect(valleyQuoteOutcome({ ...result, actual_nano_usd: 236_644_001 })).toBe(false);
  expect(valleyQuoteOutcome({ ...result, decisions: [{ ...accepted, fact_id: "fact-044f2767b11b" }] })).toBe(false);
  expect(valleyQuoteOutcome({ ...result, decisions: [accepted, accepted] })).toEqual(false);
});

it("distinguishes original wording, verified revisions and an excluded translation with a source", () => {
  const facts = ["fact-fea8b2847c84", "fact-044f2767b11b", "fact-7d5cefc86a47"];
  const rows = ids.flatMap((id, i) => ["en", "zh-CN", "zh-TW"].map(language => ({
    claim_id: id, fact_id: facts[i], section: "weaknesses_and_player_pain_points", language,
    reason: "The source describes one player's experience.",
    status: i === 0 ? "retained_original" : i === 1 ? "retained_revision" : "excluded",
    reading: i === 2 ? null : "A supported reading", source_credit: i === 2 ? null : "One Steam reviewer",
    source_fallback: { language: "en", text: "First-hand account", source_locator: "Steam review",
      source_url: `https://steamcommunity.com/id/example-${i}/recommended/413150` },
  })));
  const completed = { state: "settled", ordinal: 105, operation: "26b6f578-476e-5a0b-b199-d0105d33e909",
    provider_status: "completed", verdict: "usable", actual_nano_usd: 350000, request_sha256: sha,
    parsed_sha256: sha, response_sha256: sha, next_ordinal: null, decisions: [], passages: rows };
  expect(valleyQuoteOutcome(completed)).toBe(true);
  const feed = "https://api.steampowered.com/IUserReviewsService/GetAppReviews/v1/?appid=413150";
  const withFeed = (source_url: string) => ({ ...completed, passages: rows.map(row => ({
    ...row, source_fallback: { ...row.source_fallback, source_url },
  })) });
  for (const other of [feed.replace("413150", "427520"), feed + "&language=en", feed.replace("GetAppReviews", "GetNewsForApp")]) {
    expect(valleyQuoteOutcome(withFeed(other))).toBe(false);
  }
  const saved = withFeed(feed);
  expect(valleyQuoteOutcome(saved)).toBe(true);
  render(<QuoteStudyResult result={JSON.stringify(saved)} />);
  expect(screen.getAllByText("Original wording accepted at first review")).toHaveLength(3);
  expect(screen.getAllByText("Revised and independently checked")).toHaveLength(3);
  expect(screen.getAllByText("Translation excluded")).toHaveLength(3);
  const originals = screen.getAllByText("Original Steam review");
  expect(originals).toHaveLength(9);
  for (const entry of originals.slice(0, 3)) {
    fireEvent.click(entry);
    const article = entry.closest("article");
    expect(entry.closest("details")).toHaveAttribute("open");
    expect(article?.querySelector("blockquote")).toHaveTextContent("First-hand account");
    expect(article?.querySelector("a")).toHaveAttribute("href", feed);
  }
});
