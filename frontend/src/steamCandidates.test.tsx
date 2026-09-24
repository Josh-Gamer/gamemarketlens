import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { SteamCandidates } from "./SteamCandidatePanel";
import { discoverSteamCandidates, steamAppIdFromInput, STEAM_CANDIDATE_BUDGET } from "./steamCandidates";
import { createGameIdentityMatchResolveData } from "./test/gameIdentityMatchFixture";

function data(ids = ["123456"]) {
  const result = createGameIdentityMatchResolveData();
  result.provider_records[1].external_identifiers = ids.map(uid => ({ source: "Steam", uid, name: null }));
  return result;
}
describe("grounded explicit Steam candidates", () => {
  it("deduplicates the same exact IGDB/Wikidata mapping into one reliable candidate", () => {
    const value = data();
    value.provider_records[0].external_identifiers = [{ source: "Steam", uid: "123456", name: null }];
    const found = discoverSteamCandidates(value.provider_records, value.matches[0]);
    expect(found.reliableUnique).toBe(true); expect(found.candidates).toHaveLength(1);
    expect(found.candidates[0]).toMatchObject({ appId: 123456, storeUrl: "https://store.steampowered.com/app/123456/" });
    expect(found.candidates[0].sources.map(row => row.url)).toEqual([
      "https://www.wikidata.org/wiki/Q101", "https://www.igdb.com/games/synthetic-lantern"
    ]);
    expect(STEAM_CANDIDATE_BUDGET).toEqual({ records: 10, externalIdsPerRecord: 24, requests: 0, modelCalls: 0 });
  });
  it("shows multiple IDs and ambiguity instead of treating a similar name as identity", () => {
    const value = data(["123456", "123457"]);
    value.matches[0].match_classification = "possible_match";
    const found = discoverSteamCandidates(value.provider_records, value.matches[0]);
    expect(found.candidates).toHaveLength(2); expect(found.reliableUnique).toBe(false);
    expect(found.issues.join(" ")).toContain("Similar names");
    expect(found.issues.join(" ")).toContain("ambiguous");
  });
  it("returns no invented candidate for missing IDs, source links or invalid IDs", () => {
    for (const ids of [[], ["0"], ["4294967296"], ["not-an-id"]]) {
      const value = data(ids);
      expect(discoverSteamCandidates(value.provider_records, value.matches[0]).candidates).toEqual([]);
    }
    const value = data(); value.provider_records[1].entity_url = null;
    expect(discoverSteamCandidates(value.provider_records, value.matches[0]).candidates).toEqual([]);
  });
  it("keeps hard identity conflicts visible and blocks confirmation", () => {
    const value = data();
    value.matches[0].hard_conflict_reason_codes = ["different_external_identifiers"];
    const confirm = vi.fn();
    render(<SteamCandidates records={value.provider_records} match={value.matches[0]} disabled={false} onConfirm={confirm} />);
    fireEvent.click(screen.getByRole("button", { name: "Find Steam candidates" }));
    expect(screen.getByRole("alert")).toHaveTextContent("Resolve the conflicting");
    expect(screen.getByRole("button", { name: "Confirm Steam candidate 123456" })).toBeDisabled();
    expect(confirm).not.toHaveBeenCalled();
  });
  it("requires separate discovery and confirmation, and exposes available edition metadata", () => {
    const value = data(), confirm = vi.fn();
    render(<SteamCandidates records={value.provider_records} match={value.matches[0]} disabled={false} onConfirm={confirm} />);
    expect(screen.queryByText(/Steam AppID:/)).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Find Steam candidates" }));
    expect(confirm).not.toHaveBeenCalled();
    expect(screen.getByText("main/base game")).toBeVisible();
    expect(screen.getByText("PC")).toBeVisible();
    expect(screen.getByRole("link", { name: "Open exact Steam store page" })).toHaveAttribute("href", "https://store.steampowered.com/app/123456/");
    fireEvent.click(screen.getByRole("button", { name: "Confirm Steam candidate 123456" }));
    expect(confirm).toHaveBeenCalledExactlyOnceWith(123456, "Synthetic Lantern");
  });
  it.each(["123456", " https://store.steampowered.com/app/123456/ ", "https://store.steampowered.com/app/123456/Synthetic/?l=english"])("accepts manual ID or store link: %s", input => {
    expect(steamAppIdFromInput(input)).toBe(123456);
  });
  it.each(["0", "4294967296", "https://evil.invalid/app/123456/", "https://user@store.steampowered.com/app/123456/", "https://store.steampowered.com:444/app/123456/", "https://store.steampowered.com/app/123456/#fragment"])("rejects an unsafe fallback: %s", input => {
    expect(steamAppIdFromInput(input)).toBeNull();
  });
});
