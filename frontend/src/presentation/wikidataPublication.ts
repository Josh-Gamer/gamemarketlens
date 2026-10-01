import type { JointFact, JointReportExport } from "../jointReport";

// Called only with a strict jointSchema-validated saved export.
type TimeValue = { display: string; precision: number; calendarmodel: string; before: number; after: number; timezone: number };
type ItemValue = { qid: string; label: string | null };
type Snak = { property_id: string; snaktype: "value" | "somevalue" | "novalue"; value: TimeValue | ItemValue | { text: string; language: string } | string | null };
type Context = { mainsnak: Snak; qualifiers: Snak[]; references: { snaks: Snak[] }[]; rank: "normal" | "preferred" };
type Projection = { publication_dates: TimeValue[]; statement_contexts?: Context[] | null };

const labels: Readonly<Record<string, string>> = {
  P17: "country", P291: "publication place", P400: "platform", P3831: "role",
  P407: "language", P437: "format", P518: "applies to", P155: "follows", P156: "followed by",
  P248: "stated in", P143: "imported from", P580: "start", P582: "end", P585: "point in time",
  P813: "retrieved", P854: "reference URL", P4656: "import URL", P1545: "series ordinal",
  P1733: "Steam AppID", P9043: "IGDB numeric ID",
};
const precisions: Readonly<Record<number, string>> = { 9: "year", 10: "month", 11: "day", 12: "hour", 13: "minute", 14: "second" };

/** Reproduce the existing deterministic owner exactly; never parse arbitrary prose. */
function canonicalValue(snak: Snak): string {
  if (snak.snaktype === "somevalue") return "unknown value (somevalue)";
  if (snak.snaktype === "novalue") return "explicit no value (novalue)";
  const v = snak.value;
  if (typeof v === "object" && v !== null) {
    if ("qid" in v) return v.label ? `${v.label} (${v.qid})` : v.qid;
    if ("display" in v) return `${v.display} (precision ${v.precision})`;
    return `${v.text} (${v.language})`;
  }
  return v === null ? "None" : v;
}
function canonicalSnak(snak: Snak): string {
  return `${labels[snak.property_id] ?? snak.property_id} [${snak.property_id}]: ${canonicalValue(snak)}`;
}
function expectedStatement(projection: Projection, rows: Context[]): string {
  const original = "Wikidata publication date values are " + projection.publication_dates.map(row => row.display).join(", ") + ".";
  if (!rows.length) return original;
  const parts = [original, "Wikidata statement context (references were not independently fetched):"];
  for (const [index, row] of rows.entries()) {
    const qualifiers = row.qualifiers.map(canonicalSnak).join("; ");
    const references = row.references.map((ref, i) => `Reference ${i + 1}: ` + ref.snaks.map(canonicalSnak).join("; ")).join(" | ");
    const rendered = `${row.mainsnak.property_id} = ${canonicalValue(row.mainsnak)} [${row.rank}]; conditions: ${qualifiers || "none retained"}; ${references || "no reference retained"}.`;
    // Python's bound counts Unicode code points, not UTF-16 code units.
    if ([...[...parts, rendered].join(" ")].length > 3700) {
      parts.push(`${rows.length - index} further statement contexts are retained in the source projection; this fact display is bounded.`);
      break;
    }
    parts.push(rendered);
  }
  return parts.join(" ");
}

type Copy = (text: string, values?: Readonly<Record<string, string | number>>) => string;
function dateText(value: TimeValue, copy: Copy): string {
  const precision = precisions[value.precision];
  let result = copy("{date} ({precision} precision)", { date: value.display,
    precision: precision ? copy(precision) : copy("source precision {value}", { value: value.precision }) });
  if (value.calendarmodel !== "http://www.wikidata.org/entity/Q1985727")
    result += "; " + copy("Source calendar: {value}", { value: value.calendarmodel });
  if (value.before || value.after || value.timezone)
    result += "; " + copy("Source uncertainty before/after: {before}/{after}; source timezone: {timezone}",
      { before: value.before, after: value.after, timezone: value.timezone });
  return result;
}
function readableValue(snak: Snak, copy: Copy): string {
  if (snak.snaktype === "somevalue") return copy("Unknown value");
  if (snak.snaktype === "novalue") return copy("Explicitly no value");
  const v = snak.value;
  if (typeof v === "object" && v !== null) {
    if ("qid" in v) return v.label || copy("Unresolved item {id}", { id: v.qid });
    if ("display" in v) return dateText(v, copy);
    return `${v.text} (${v.language})`;
  }
  return v ?? copy("Unknown value");
}

export function wikidataPublication(value: JointReportExport, fact: JointFact, copy: Copy): string[] | null {
  if (fact.stream !== "wikidata" || fact.kind !== "metadata" || !value.wikidata_projection) return null;
  const projection = value.wikidata_projection as unknown as Projection;
  if (!projection.publication_dates.length) return null;
  const rows = (projection.statement_contexts ?? []).filter(row => row.mainsnak.property_id === "P577");
  const locator = "json:wikidata_game_profile_source_v1#" + (rows.length ? "/statement_contexts" : "/publication_dates");
  if (fact.locator !== locator || fact.statement !== expectedStatement(projection, rows)) return null;
  if (!rows.length) return projection.publication_dates.map(row =>
    dateText(row, copy) + "; " + copy("Date-specific platforms, places and references were not retained."));
  return rows.map(row => [
    readableValue(row.mainsnak, copy),
    ...row.qualifiers.map(snak => copy(labels[snak.property_id] ?? snak.property_id) + ": " + readableValue(snak, copy)),
    ...(!row.qualifiers.length ? [copy("Conditions not retained")] : []),
    ...(row.rank === "preferred" ? [copy("Preferred statement")] : []),
    row.references.length ? copy("{count} listed reference(s)", { count: row.references.length }) : copy("No reference retained"),
  ].join("; "));
}
