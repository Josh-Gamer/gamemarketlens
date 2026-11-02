import { instant, keys, record, reportId, utc, type Guard } from "./bffWire";
import { audienceSlot, type AudienceSlot } from "./audienceWire";
import { commercialCountries, type CommercialCountries } from "./commercialCountries";
import { decimal, hash, integer, key, list, one, text } from "./strategyWirePrimitives";

export type CommercialPhase = "commercial_target" | "commercial_comparisons";
export type CommercialField = "copiesSold" | "players" | "owners" | "avgPlaytime";
export interface CommercialSource {
  source_id: string; steam_app_id: number; name: string | null; snapshot_sha256: string;
  response_sha256: string; retrieved_at: string; provider_as_of: "not_supplied";
  platform: "Steam"; geographic_coverage: "not_supplied"; capture_extent: "bounded_projection_only";
}
export interface CommercialDescription {
  evidence_id: string; source_id: string; text: string; locator: "/description";
  section: "product_positioning"; extent: "short_description"; nature: "supplier_description";
}
export interface CommercialMetric {
  evidence_id: string; source_id: string;
  estimate: { field: CommercialField; value: string; basis: "supplier_estimate" };
  unit: "copies" | "players" | "owners" | "hours"; locator: string;
  section: "commercial_performance" | "playing_investment";
}
export interface CommercialGap {
  field: CommercialField | "revenue" | "totalRevenue" | "description" | "countryData";
  reason: "not_returned" | "null" | "invalid" | "currency_unverified" | "purpose_withheld";
}
export interface CommercialSubject {
  subject_id: string; state: "available" | "no_qualified_material" | "failed" | "not_collected" | "withheld";
  reason: string | null; source: CommercialSource | null; description: CommercialDescription | null;
  metrics: CommercialMetric[]; countries?: CommercialCountries; field_gaps: CommercialGap[];
}
export interface CommercialMaterial {
  version: "gamalytic-material-v1"; saved_sha256: string; phase: CommercialPhase;
  completed_at: string; discovery_unavailable: boolean; subjects: CommercialSubject[];
}
export interface CommercialSlot {
  phase: CommercialPhase; state: "saved" | "not_saved"; material: CommercialMaterial | null;
}
export interface CommercialPresentation {
  version: "commercial-report-reader-v1"; original_sha256: string; phases: CommercialSlot[];
  audience?: AudienceSlot;
}
export interface CommercialData {
  report_id: string; original_sha256: string; commercial: CommercialPresentation | null;
}
const fields = ["copiesSold", "players", "owners", "avgPlaytime"] as const;
const units = { copiesSold: "copies", players: "players", owners: "owners", avgPlaytime: "hours" } as const;
const source = (v: unknown): v is CommercialSource => keys(v, ["source_id", "steam_app_id", "name",
  "snapshot_sha256", "response_sha256", "retrieved_at", "provider_as_of", "platform", "geographic_coverage", "capture_extent"]) &&
  key(v.source_id) && integer(v.steam_app_id, 1, 4_294_967_295) && v.source_id === "s-gamalytic-" + v.steam_app_id &&
  (v.name === null || text(v.name, 300)) && hash(v.snapshot_sha256) && hash(v.response_sha256) &&
  utc(v.retrieved_at) && v.provider_as_of === "not_supplied" && v.platform === "Steam" &&
  v.geographic_coverage === "not_supplied" && v.capture_extent === "bounded_projection_only";
const description = (v: unknown): v is CommercialDescription => keys(v, ["evidence_id", "source_id", "text",
  "locator", "section", "extent", "nature"]) && key(v.evidence_id) && key(v.source_id) && text(v.text, 1024) &&
  v.locator === "/description" && v.section === "product_positioning" && v.extent === "short_description" &&
  v.nature === "supplier_description";
function metric(v: unknown): v is CommercialMetric {
  if (!keys(v, ["evidence_id", "source_id", "estimate", "unit", "locator", "section"]) ||
      !key(v.evidence_id) || !key(v.source_id) || !keys(v.estimate, ["field", "value", "basis"]) ||
      !one(v.estimate.field, fields) || !decimal(v.estimate.value, 16) ||
      Number(v.estimate.value) < 0 || Number(v.estimate.value) > 1e15 ||
      v.estimate.basis !== "supplier_estimate") return false;
  const field = v.estimate.field as CommercialField;
  return v.unit === units[field] && v.locator === "/" + field &&
    v.section === (field === "avgPlaytime" ? "playing_investment" : "commercial_performance");
}
const gap = (v: unknown): v is CommercialGap => keys(v, ["field", "reason"]) &&
  one(v.field, [...fields, "description", "revenue", "totalRevenue", "countryData"]) &&
  one(v.reason, ["not_returned", "null", "invalid", "currency_unverified", "purpose_withheld"]);
function subject(v: unknown): v is CommercialSubject {
  if (!record(v) || !keys(v, ["subject_id", "state", "reason", "source", "description", "metrics", "field_gaps",
    ...(Object.hasOwn(v, "countries") ? ["countries"] : [])]) ||
      !key(v.subject_id) || !one(v.state, ["available", "no_qualified_material", "failed", "not_collected", "withheld"]) ||
      !(v.reason === null || text(v.reason, 80)) || !(v.source === null || source(v.source)) ||
      !(v.description === null || description(v.description)) || !list(v.metrics, metric, 0, 4) ||
      !list(v.field_gaps, gap, 0, 8) || !(v.countries === undefined || commercialCountries(v.countries))) return false;
  if (v.state !== "available" && v.state !== "no_qualified_material")
    return v.reason !== null && v.source === null && v.description === null && !v.metrics.length &&
      !v.field_gaps.length && v.countries === undefined;
  if (v.source === null || v.reason !== null ||
      (v.state === "available") !== (v.description !== null || v.metrics.length > 0 ||
        !!v.countries?.outcome.rows.length)) return false;
  const retainedSource = v.source;
  if (v.metrics.some(m => m.source_id !== retainedSource.source_id) ||
      v.description !== null && v.description.source_id !== retainedSource.source_id ||
      v.countries !== undefined && v.countries.source_id !== retainedSource.source_id) return false;
  const covered = [...v.metrics.map(m => m.estimate.field), ...v.field_gaps.map(g => g.field),
    ...(v.description === null ? [] : ["description"]), ...(v.countries ? ["countryData"] : [])];
  const expected = covered.includes("countryData") ? 8 : 7;
  return covered.length === expected && new Set(covered).size === expected;
}
function material(v: unknown): v is CommercialMaterial {
  if (!keys(v, ["version", "saved_sha256", "phase", "completed_at", "discovery_unavailable", "subjects"]) ||
      v.version !== "gamalytic-material-v1" || !hash(v.saved_sha256) || !utc(v.completed_at) ||
      !one(v.phase, ["commercial_target", "commercial_comparisons"]) || typeof v.discovery_unavailable !== "boolean" ||
      !list(v.subjects, subject, 0, 5) || new Set(v.subjects.map(s => s.subject_id)).size !== v.subjects.length) return false;
  if (v.phase === "commercial_target" && (v.subjects.length !== 1 ||
      v.subjects[0].subject_id !== "subject-0" || v.discovery_unavailable)) return false;
  const completed = instant(v.completed_at)!;
  return v.subjects.every(s => (v.phase !== "commercial_comparisons" || /^igdb-[1-9][0-9]*$/.test(s.subject_id)) &&
    (s.source === null || instant(s.source.retrieved_at)! <= completed));
}
const slot = (v: unknown): v is CommercialSlot => keys(v, ["phase", "state", "material"]) &&
  one(v.phase, ["commercial_target", "commercial_comparisons"]) &&
  (v.state === "not_saved" ? v.material === null : v.state === "saved" && material(v.material) && v.material.phase === v.phase);
export function commercialGuard(id: string, original?: string): Guard<CommercialData> {
  return (v: unknown): v is CommercialData => {
    if (!keys(v, ["report_id", "original_sha256", "commercial"]) || !reportId(v.report_id) || v.report_id !== id ||
        !hash(v.original_sha256) || original !== undefined && original !== v.original_sha256) return false;
    if (v.commercial === null) return true;
    const c = v.commercial;
    if (!record(c) || !keys(c, ["version", "original_sha256", "phases",
        ...(Object.hasOwn(c, "audience") ? ["audience"] : [])]) ||
        c.version !== "commercial-report-reader-v1" ||
        !(c.audience === undefined || audienceSlot(c.audience)) ||
        c.original_sha256 !== v.original_sha256 || !list(c.phases, slot, 1, 2) ||
        c.phases[0].phase !== "commercial_target" ||
        c.phases.length === 2 && c.phases[1].phase !== "commercial_comparisons") return false;
    const evidence = c.phases.flatMap(p => p.material?.subjects.flatMap(s =>
      [...s.metrics.map(m => m.evidence_id), ...(s.description ? [s.description.evidence_id] : []),
        ...(s.countries ? [s.countries.evidence_id] : [])]) ?? []);
    return new Set(evidence).size === evidence.length;
  };
}