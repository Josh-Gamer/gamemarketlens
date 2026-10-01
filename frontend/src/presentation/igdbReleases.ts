import type { JointFact, JointReportExport } from "../jointReport";

type Row = [number | null, string | null, string | null, string | null, string | null];
type Copy = (text: string) => string;
const length = (text: string) => [...text].length;

/** Strict saved projection only; reproduce the canonical fact before displaying it. */
export function igdbReleases(value: JointReportExport, fact: JointFact, copy: Copy): string[] | null {
  if (fact.stream !== "igdb" || fact.kind !== "metadata" ||
      fact.locator !== "json:igdb_game_profile_source_v1#/release_dates" || !value.igdb_projection) return null;
  const raw = value.igdb_projection.release_dates;
  if (!Array.isArray(raw) || !raw.every((row): row is Row => Array.isArray(row) && row.length === 5 &&
      (row[0] === null || (Number.isSafeInteger(row[0]) && row[0] >= -62135596800 && row[0] <= 253402300799)) &&
      row.slice(1).every(text => text === null || typeof text === "string"))) return null;
  const rows = raw.slice(0, 2);
  if (!rows.length) return null;
  const budget = rows.length === 1 ? 640 : 320;
  const canonical: string[] = [];
  const readable: string[] = [];
  rows.forEach((row, index) => {
    const components: [string, string][] = [];
    if (row[0] !== null) {
      const date = new Date(row[0] * 1000).toISOString().slice(0, 10) + " UTC";
      components.push([`row ${index + 1} date ${date}`, date]);
    }
    const labels = ["label", "platform", "region", "status"];
    const displayLabels = ["Source date label", "Platform", "Region", "Release status"];
    row.slice(1).forEach((text, column) => {
      if (text === null) return;
      const scalars = [...String(text)];
      const shown = scalars.length <= 80 ? scalars.join("") : scalars.slice(0, 79).join("") + "…";
      components.push([`row ${index + 1} ${labels[column]} ${shown}`, `${copy(displayLabels[column])}: ${shown}`]);
    });
    if (!components.length) components.push([
      `row ${index + 1} has no populated bounded release fields`, copy("Release date and conditions were not retained.")
    ]);
    const represented: string[] = [];
    const display: string[] = [];
    for (const [original, shown] of components) {
      if (length([...represented, original].join("; ")) > budget) break;
      represented.push(original);
      display.push(shown);
    }
    canonical.push(...represented);
    readable.push(display.join(" · "));
  });
  return fact.statement === "IGDB reports release context: " + canonical.join("; ") + "." ? readable : null;
}
