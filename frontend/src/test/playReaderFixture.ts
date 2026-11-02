import { audienceReaderFixture } from "./audienceReaderFixture";
import { commercialGuard } from "../commercialWire";
import { playFlags, playCounts, type PlayFeatures, type PlayCoverage } from "../playWire";

export function playReaderFixture() {
  const data = audienceReaderFixture(), material = data.commercial!.audience!.material!;
  const subject = material.subjects[0];
  const features = Object.fromEntries([...playFlags, ...playCounts].map(k => [k, null])) as PlayFeatures;
  const play: PlayCoverage = {
    version: "igdb-multiplayer-modes-v1", igdb_id: subject.source!.igdb_id,
    retrieved_at: subject.source!.retrieved_at, scope: "exact_igdb_game_record",
    completeness: "bounded_supplier_list", absence: "unknown_not_unsupported",
    zero_ceiling: "retained_not_a_known_player_limit", state: "available", omissions: [],
    returned_count: 2, reason: null, rows: [
      { source_index: 0, id: 71, game: subject.source!.igdb_id, platform: { id: 6, name: "PC" },
        features: { ...features, offlinecoop: true, offlinecoopmax: 2, offlinemax: 4,
          onlinecoop: true, onlinecoopmax: 8, onlinemax: 16, splitscreen: false, dropin: true } },
      { source_index: 1, id: 72, game: subject.source!.igdb_id, platform: { id: 48, name: "PlayStation 4" },
        features: { ...features, offlinecoop: false, offlinecoopmax: 0, offlinemax: 0 } }
    ]
  };
  material.version = "audience-language-reader-v2";
  subject.multiplayer = play;
  if (!commercialGuard(data.report_id, data.original_sha256)(data)) throw Error("Invalid play fixture");
  return data;
}