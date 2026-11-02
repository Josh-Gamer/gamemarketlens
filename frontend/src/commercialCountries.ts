import { keys } from "./bffWire";
import { integer, key, list, one } from "./strategyWirePrimitives";

export interface CommercialCountryOutcome {
  version: "gamalytic-countries-v1"; field: "countryData"; unit: "percent";
  basis: "supplier_estimate"; population: "supplier_player_estimate";
  sample_denominator: "not_supplied"; measurement_period: "not_supplied";
  code_standard: "supplier_declared_iso3166_alpha2"; list_extent: "bounded_supplier_list";
  state: "available" | "partial" | "unavailable";
  rows: { source_index: number; source_code: string; percentage: string }[];
  omissions: { source_index: number; reason: "invalid_code" | "invalid_percentage" }[];
  reason: "not_returned" | "null" | "empty" | "invalid_shape" | "too_many_countries" |
    "duplicate_country" | "inconsistent_total" | "no_valid_countries" | null;
  returned_count: number | null;
}
export interface CommercialCountries {
  evidence_id: string; source_id: string; locator: "/countryData"; outcome: CommercialCountryOutcome;
}
const scale = 10n ** 18n;
// Exact bounded arithmetic: floating-point sums must not hide a total above 100.
function percentage(v: unknown): bigint | null {
  if (typeof v !== "string" || v.length > 64) return null;
  const p = /^(-?)(\d{1,24})(?:\.(\d{1,24}))?(?:E([+-]?\d{1,2}))?$/.exec(v);
  if (!p) return null;
  const exponent = Number(p[4] ?? 0);
  if (exponent < -24 || exponent > 24) return null;
  const digits = BigInt(p[2] + (p[3] ?? "")), shift = 18 + exponent - (p[3]?.length ?? 0);
  if (shift < 0 && digits % (10n ** BigInt(-shift)) !== 0n) return null;
  const value = shift >= 0 ? digits * (10n ** BigInt(shift)) : digits / (10n ** BigInt(-shift));
  return (p[1] && value !== 0n) || value > 100n * scale ? null : value;
}
export function countryOutcome(v: unknown): v is CommercialCountryOutcome {
  if (!keys(v, ["version", "field", "unit", "basis", "population", "sample_denominator",
    "measurement_period", "code_standard", "list_extent", "state", "rows", "omissions", "reason", "returned_count"]) ||
    v.version !== "gamalytic-countries-v1" || v.field !== "countryData" || v.unit !== "percent" ||
    v.basis !== "supplier_estimate" || v.population !== "supplier_player_estimate" ||
    v.sample_denominator !== "not_supplied" || v.measurement_period !== "not_supplied" ||
    v.code_standard !== "supplier_declared_iso3166_alpha2" || v.list_extent !== "bounded_supplier_list" ||
    !one(v.state, ["available", "partial", "unavailable"]) ||
    !(v.returned_count === null || integer(v.returned_count, 0, 10)) ||
    !list<CommercialCountryOutcome["rows"][number]>(v.rows, (r): r is CommercialCountryOutcome["rows"][number] =>
      keys(r, ["source_index", "source_code", "percentage"]) && integer(r.source_index, 0, 9) &&
      typeof r.source_code === "string" && /^[a-zA-Z]{2}$/.test(r.source_code) && percentage(r.percentage) !== null, 0, 10) ||
    !list<CommercialCountryOutcome["omissions"][number]>(v.omissions, (r): r is CommercialCountryOutcome["omissions"][number] =>
      keys(r, ["source_index", "reason"]) && integer(r.source_index, 0, 9) &&
      one(r.reason, ["invalid_code", "invalid_percentage"]), 0, 10)) return false;
  const indices = [...v.rows, ...v.omissions].map(r => r.source_index).sort((a, b) => a - b);
  if (new Set(v.rows.map(r => r.source_code.toLowerCase())).size !== v.rows.length ||
    v.rows.reduce((sum, r) => sum + percentage(r.percentage)!, 0n) > 100n * scale ||
    indices.length && (indices.length !== v.returned_count || indices.some((n, i) => n !== i))) return false;
  if (v.state !== "unavailable") return v.rows.length > 0 && v.reason === null &&
    v.returned_count === v.rows.length + v.omissions.length && (v.state === "partial") === (v.omissions.length > 0);
  if (v.rows.length || !one(v.reason, ["not_returned", "null", "empty", "invalid_shape",
    "too_many_countries", "duplicate_country", "inconsistent_total", "no_valid_countries"])) return false;
  if (v.reason === "no_valid_countries") return v.omissions.length > 0 && v.returned_count === v.omissions.length;
  if (v.omissions.length) return false;
  if (one(v.reason, ["not_returned", "null", "invalid_shape", "too_many_countries"])) return v.returned_count === null;
  return v.reason === "empty" ? v.returned_count === 0 : v.returned_count !== null && Number(v.returned_count) > 0;
}
export const commercialCountries = (v: unknown): v is CommercialCountries =>
  keys(v, ["evidence_id", "source_id", "locator", "outcome"]) && key(v.evidence_id) && key(v.source_id) &&
  v.locator === "/countryData" && countryOutcome(v.outcome);
