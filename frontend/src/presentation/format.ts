/** Display projections only. Canonical decimals, prices and cost ledgers are never mutated. */
export function decimalLabel(value: string | null | undefined, places = 1): string {
  if (value == null || value.length > 128 || !Number.isInteger(places) || places < 0 || places > 4) return "Unknown";
  const parts = /^(-?)(\d+)(?:\.(\d+))?$/.exec(value);
  if (!parts) return "Unknown";
  const fraction = parts[3] ?? "";
  const digits = fraction.padEnd(places + 1, "0");
  let scaled = BigInt(parts[2] + digits.slice(0, places));
  if (digits[places] >= "5") scaled += 1n;
  const all = scaled.toString().padStart(places + 1, "0");
  const sign = parts[1] && scaled !== 0n ? "-" : "";
  return sign + (places ? all.slice(0, -places) + "." + all.slice(-places) : all);
}
/** Apply only known supplier verdict slots; never derive a scale from score_base. */
export function originalScoreLabel(
  value: string | null | undefined, format: string | null | undefined,
  unknownScore = "Unknown", unknownScale = "Scale unknown"
): string {
  const scale = format || unknownScale;
  const slot = /^x(?:\.(?:x+|5))?\s*(\/\s*\d+(?:\.\d+)?(?:\s+stars)?|%)$/.exec(scale);
  if (value != null && slot) return value + (slot[1] === "%" ? "" : " ") + slot[1];
  return (value ?? unknownScore) + " " + scale;
}
export function scoreLabel(value: string | null | undefined, places = 1): string {
  const label = decimalLabel(value, places);
  return label === "Unknown" ? label : label + " / 100";
}
export function percentLabel(value: string | number | null | undefined, places = 1): string {
  if (value == null) return "Unknown";
  const label = decimalLabel(String(value), places);
  return label === "Unknown" ? label : label + "%";
}
export function moneyLabel(amount: string | null | undefined, currency: string | null | undefined): string {
  if (!currency || !/^[A-Z]{3}$/.test(currency)) return "Unknown";
  const label = decimalLabel(amount, 2);
  return label === "Unknown" ? label : currency + " " + label;
}
/** Library display follows the device zone; canonical timestamps and UTC quota days stay unchanged. */
export function libraryTimeLabel(value: string, language: string, detailed = false, timeZone?: string): string {
  const date = new Date(value);
  if (!Number.isFinite(date.getTime())) return value;
  return new Intl.DateTimeFormat(language, {
    year: "numeric", month: "short", day: "numeric", hour: "2-digit", minute: "2-digit",
    ...(detailed ? { second: "2-digit" as const } : {}),
    hourCycle: "h23", timeZone, timeZoneName: "shortOffset"
  }).format(date);
}
/** Report/source instants stay UTC. Date-only or unknown-zone source values stay literal. */
export function utcTimeLabel(value: string): string {
  if (!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$/.test(value)) return value;
  const date = new Date(value);
  if (!Number.isFinite(date.getTime())) return value;
  return date.toISOString().slice(0, 19).replace("T", " ") + " UTC";
}
/** Apply only to an owned display note, never canonical evidence or quoted source text. */
export function utcNoteTimestamps(value: string): string {
  return value.replace(/(?<![\w/])\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})(?![\w/])/g, utcTimeLabel);
}
export function dateLabel(value: string | null | undefined): string {
  if (!value) return "Unknown";
  const date = new Date(value);
  if (!Number.isFinite(date.getTime())) return "Unknown";
  return new Intl.DateTimeFormat("en", { dateStyle: "medium", timeZone: "UTC" }).format(date) + " UTC";
}
