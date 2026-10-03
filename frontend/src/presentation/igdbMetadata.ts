import type { JointFact, JointReportExport } from "../jointReport";

type Copy = (text: string, values?: Readonly<Record<string, string | number>>) => string;
const labels: Readonly<Record<string, string>> = {
  platforms: "Platforms", themes: "Themes", game_modes: "Game modes",
  player_perspectives: "Player perspectives", genres: "Genres",
  game_type: "Game type", game_status: "Release status"
};
const listFields = ["platforms", "themes", "game_modes", "player_perspectives"];
const component = (text: string) => [...text].length <= 80 ? text : [...text].slice(0, 79).join("") + "…";
function listed(values: string[], budget = 600): string {
  const rows: string[] = [];
  for (const value of values.slice(0, 8)) {
    const shown = component(value);
    if ([...[...rows, shown].join(", ")].length > budget) break;
    rows.push(shown);
  }
  return rows.join(", ");
}

/** Only exact saved owner templates qualify; never replace words in free prose. */
export function igdbMetadata(value: JointReportExport, fact: JointFact, copy: Copy): string[] | null {
  if (fact.stream !== "igdb" || fact.kind !== "metadata") return null;
  const base = fact.locator.startsWith("/edition_base/");
  const projection = base ? value.edition_base_projection : value.igdb_projection;
  if (!projection || typeof projection.canonical_title !== "string") return null;
  const prefix = base ? `Base game — ${projection.canonical_title}: ` : "";
  const locator = base ? fact.locator.slice("/edition_base/".length) : fact.locator;
  const originals: string[] = [], rows: string[] = [];
  const add = (key: string, shown: string, verb: string) => {
    originals.push(`IGDB ${verb} ${key}: ${shown}.`);
    rows.push(copy(labels[key]) + ": " + shown);
  };
  const strings = (raw: unknown): raw is string[] =>
    Array.isArray(raw) && raw.every(item => typeof item === "string");
  if (locator === "json:igdb_game_profile_source_v1#/genres" &&
      strings(projection.genres) && projection.genres.length) {
    add("genres", listed(projection.genres, 260), "lists");
    for (const key of ["game_type", "game_status"]) {
      const item = projection[key];
      if (item !== null && typeof item !== "string") return null;
      if (typeof item === "string") add(key, component(item), "reports");
    }
  } else {
    for (const key of listFields) {
      const items = projection[key];
      if (locator === `json:igdb_game_profile_source_v1#/${key}` && strings(items) && items.length) {
        add(key, listed(items), "lists");
        break;
      }
    }
  }
  if (!originals.length || fact.statement !== prefix + originals.join(" ")) return null;
  return base ? [copy("Base-game metadata: {title}", { title: projection.canonical_title }), ...rows] : rows;
}
