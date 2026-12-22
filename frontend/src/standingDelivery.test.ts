import { createHash, webcrypto } from "node:crypto";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { nameReceipt, profileReceipt } from "./standingDelivery";
import { createGameIdentityMatchResolveData } from "./test/gameIdentityMatchFixture";

const challenge = "a".repeat(64);
const request = { game_name: "Synthetic Lantern", language: "en-US" };
const rejection = "Unverified product receipt.";
const expected = (wire: string) => createHash("sha256").update(wire, "utf8").digest("hex");

beforeEach(() => { vi.stubGlobal("crypto", webcrypto); });
afterEach(() => { vi.unstubAllGlobals(); });

function ranked() {
  const data = createGameIdentityMatchResolveData();
  const igdb = data.provider_records[1];
  if (igdb.provider !== "igdb") throw new Error("Invalid fixture.");
  data.provider_statuses[1].record_count = 2;
  data.provider_records.push({
    ...igdb, record_id: "pir-a1bfa815b161", source_candidate_id: "idc-000000000102",
    provider_record_id: 102, provider_order: 1, external_identifiers: []
  });
  const first = data.matches[0];
  data.matches.unshift({
    ...first, match_id: "gim-111111111111", match_classification: "single_source",
    member_record_ids: ["pir-a1bfa815b161"], match_reason_codes: [], match_explanations: [],
    capabilities: {
      ...first.capabilities, source_coverage_available: ["igdb"],
      runtime_report_reason_code: "current_igdb_profile_report_on_primary_route",
      runtime_report_explanation:
        "The exact-ID IGDB profile report is available after explicit IGDB-only selection on the primary Research a game route."
    }
  });
  return data;
}

const profile = {
  action: "review_profile", igdb_id: 101, title: "\u706f\u5854 \ud83c\udfae",
  game_type: "Main Game", game_status: null, windows_dates: [1609459200, 1609545600],
  has_past_windows_full_release_row: true, has_parent_or_version: false, truncated: false, requests: 4,
  release_assessment: {
    version: "windows-release-v1", verdict: "supported", source: "igdb", kind: "Main Game", overall: null,
    checked: 2, retained: 2, windows_full: 1, conflicts: 0, coverage: "complete"
  }
};

describe("standing name delivery", () => {
  it("matches the ordered wire vector independently of ranking, display and query text", async () => {
    const data = ranked();
    const wire = '["gml-client-name-v1","' + challenge + '",[[101,"idc-000000000101"],[102,"idc-000000000102"]]]';
    expect(await nameReceipt(challenge, data, request)).toBe(expected(wire));
    data.matches.reverse();
    data.provider_records[0].description = "Synthetic descriptor";
    data.requested_name = "Private test query";
    const changed = { ...request, game_name: data.requested_name };
    expect(await nameReceipt(challenge, data, changed)).toBe(expected(wire));
    data.provider_records[2].source_candidate_id = "idc-000000000103";
    expect(await nameReceipt(challenge, data, changed)).not.toBe(expected(wire));
  });

  it("distinguishes explicit empty from unavailable IGDB", async () => {
    const data = createGameIdentityMatchResolveData();
    data.provider_records = [];
    data.matches = [];
    for (const status of data.provider_statuses) {
      Object.assign(status, { status: "empty", record_count: 0, message: null });
    }
    expect(await nameReceipt(challenge, data, request)).toBe(expected('["gml-client-name-v1","' + challenge + '",[]]'));
    Object.assign(data.provider_statuses[1], { status: "unavailable", error_category: "identity_timeout" });
    await expect(nameReceipt(challenge, data, request)).rejects.toThrow(rejection);
  });

  it("rejects another request, a gap in either provider, mixed rows and duplicate candidates", async () => {
    await expect(nameReceipt(challenge, ranked(), { ...request, language: "zh-CN" })).rejects.toThrow(rejection);
    await expect(nameReceipt(challenge, ranked(), { ...request, game_name: "Other" })).rejects.toThrow(rejection);
    for (const index of [0, 1, 2]) {
      const data = ranked();
      data.provider_records[index].provider_order += 1;
      await expect(nameReceipt(challenge, data, request)).rejects.toThrow(rejection);
    }
    const mixed = ranked();
    mixed.provider_records.reverse();
    await expect(nameReceipt(challenge, mixed, request)).rejects.toThrow(rejection);
    const repeated = ranked();
    repeated.provider_records[2].source_candidate_id = repeated.provider_records[1].source_candidate_id;
    await expect(nameReceipt(challenge, repeated, request)).rejects.toThrow(rejection);
  });
});

describe("standing profile delivery", () => {
  it("matches the sorted ASCII vector, including supplementary UTF-16 pairs", async () => {
    const wire = '["gml-client-profile-v1","' + challenge + '",{"action":"review_profile","game_status":null,' +
      '"game_type":"Main Game","has_parent_or_version":false,"has_past_windows_full_release_row":true,' +
      '"igdb_id":101,"release_assessment":{"checked":2,"conflicts":0,"coverage":"complete","kind":"Main Game",' +
      '"overall":null,"retained":2,"source":"igdb","verdict":"supported","version":"windows-release-v1","windows_full":1},' +
      '"requests":4,"title":"\\u706f\\u5854 \\ud83c\\udfae","truncated":false,"windows_dates":[1609459200,1609545600]}]';
    const reordered = Object.fromEntries(Object.entries(profile).reverse());
    for (const data of [profile, reordered]) {
      expect(await profileReceipt(challenge, data, 101, profile.title)).toBe(expected(wire));
    }
    const reversed = { ...profile, windows_dates: [...profile.windows_dates].reverse() };
    expect(await profileReceipt(challenge, reversed, 101, profile.title)).not.toBe(expected(wire));
  });

  it("binds the displayed assessment even when the retained rows do not change", async () => {
    const original = {
      ...profile, has_past_windows_full_release_row: false,
      release_assessment: { ...profile.release_assessment, windows_full: 0, verdict: "insufficient", source: "none" }
    };
    const supplemented = {
      ...original, release_assessment: { ...original.release_assessment, verdict: "supported", source: "official" }
    };
    const before = await profileReceipt(challenge, original, 101, profile.title);
    expect(await profileReceipt(challenge, supplemented, 101, profile.title)).not.toBe(before);
  });

  it("refuses another target, legacy evidence, unsafe text and invalid dates", async () => {
    await expect(profileReceipt(challenge, profile, 102, profile.title)).rejects.toThrow(rejection);
    await expect(profileReceipt(challenge, profile, 101, "Other")).rejects.toThrow(rejection);
    const legacy = { ...profile };
    Reflect.deleteProperty(legacy, "release_assessment");
    await expect(profileReceipt(challenge, legacy, 101, profile.title)).rejects.toThrow(rejection);
    for (const title of ["a\udc00", "\ud800b", "a\u202eb", "a\nb"]) {
      await expect(profileReceipt(challenge, { ...profile, title }, 101, title)).rejects.toThrow(rejection);
    }
    for (const date of [NaN, Infinity, 1.5, 2 ** 53]) {
      const invalid = { ...profile, windows_dates: [date] };
      await expect(profileReceipt(challenge, invalid, 101, profile.title)).rejects.toThrow(rejection);
    }
  });
});

it("binds both receipts to a nonzero lowercase hex challenge without sending or logging data", async () => {
  const fetcher = vi.fn();
  vi.stubGlobal("fetch", fetcher);
  const logged = vi.spyOn(console, "log").mockImplementation(() => {});
  try {
    const data = ranked();
    for (const bad of ["", "0".repeat(64), "A".repeat(64), "g".repeat(64), challenge.slice(1), challenge + "a"]) {
      await expect(nameReceipt(bad, data, request)).rejects.toThrow(rejection);
      await expect(profileReceipt(bad, profile, 101, profile.title)).rejects.toThrow(rejection);
    }
    const other = "b".repeat(64);
    expect(await nameReceipt(other, data, request)).not.toBe(await nameReceipt(challenge, data, request));
    expect(await profileReceipt(other, profile, 101, profile.title)).not.toBe(
      await profileReceipt(challenge, profile, 101, profile.title)
    );
    await expect(profileReceipt(challenge, { ...profile, private_data: "synthetic-only" }, 101, profile.title))
      .rejects.toMatchObject({ message: rejection });
    expect(fetcher).not.toHaveBeenCalled();
    expect(logged).not.toHaveBeenCalled();
  } finally {
    logged.mockRestore();
  }
});
