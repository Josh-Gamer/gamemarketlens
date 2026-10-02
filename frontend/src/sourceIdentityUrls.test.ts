import { describe, expect, it } from "vitest";
import { isSelectedIgdbAutomaticResearchReportRunData } from "./automaticResearchReport";
import { isNativeRecord } from "./nativeSourceReview";
import { snapshot as isCriticSnapshot } from "./opencriticEvidence";
import { steamAppIdFromInput } from "./steamCandidates";
import { createSelectedIgdbResearchReportRunData, selectedIgdbResearchObject } from "./test/automaticResearchReportFixture";
import criticFixture from "./test/opencritic_root_synthetic.json";

describe("supported source URL forms", () => {
  it.each(["quest--1", "quest---remastered", "7", "quest--1/"])("accepts IGDB report URL %s", suffix => {
    const run = createSelectedIgdbResearchReportRunData();
    const url = "https://www.igdb.com/games/" + suffix;
    run.json_export.research_object.canonical_url = url;
    run.json_export.source_records[0].canonical_url = url;
    expect(isSelectedIgdbAutomaticResearchReportRunData(run, selectedIgdbResearchObject)).toBe(true);
  });

  it.each(["opencritic.com", "www.opencritic.com"])("accepts equivalent critic paths on %s", host => {
    const projection = structuredClone(criticFixture.json_export.critic_evidence.source.projection);
    const id = projection.binding.opencritic_game_id;
    for (const tail of ["", "/", "/quest--1", "/quest--1/"]) {
      const url = `https://${host}/game/${id}${tail}`;
      projection.canonical_url = url;
      expect(isCriticSnapshot(projection), url).toBe(true);
      expect(isNativeRecord({ provider: "opencritic", provider_id: String(id),
        title: "Synthetic Quest", source_url: url, steam_app_id: null, game_type: "base_game" })).toBe(true);
    }
  });

  it.each(["//", "/quest//", "/quest/reviews/", "/quest/?x=1", "/quest/#fragment", "/quest%2fother"])(
    "still rejects critic path extension %s", tail => {
      const projection = structuredClone(criticFixture.json_export.critic_evidence.source.projection);
      projection.canonical_url = `https://opencritic.com/game/${projection.binding.opencritic_game_id}${tail}`;
      expect(isCriticSnapshot(projection)).toBe(false);
    }
  );

  it.each(["/app/42", "/app/42/", "/app/42/Quest_Name", "/app/42/Quest_Name/",
    "/app/42/Quest_Name/?l=tchinese", "/app/42/Quest_Name/?utm_source=test&l=english"])(
    "extracts exact Steam identity from user link %s", path => {
      expect(steamAppIdFromInput("https://store.steampowered.com" + path)).toBe(42);
    }
  );

  it.each(["isthereanydeal.com", "www.isthereanydeal.com"])("accepts ITAD native links on %s", host => {
    for (const path of ["/game/quest--1/info", "/game/quest--1/info/"]) {
      expect(isNativeRecord({ provider: "itad", provider_id: "11111111-1111-1111-1111-111111111111",
        title: "Synthetic Quest", source_url: "https://" + host + path,
        steam_app_id: null, game_type: "base_game" })).toBe(true);
    }
  });
});
