/** Finite validator for the generated JointReportExport schema, never remote refs. */
import contract from "./jointReport.schema.json";
import { isPriceUrl, timestamp as priceTimestamp } from "./itadPriceSnapshot";

type Schema = {
  $ref?: string; type?: string; const?: unknown; enum?: unknown[];
  properties?: Record<string, Schema>; additionalProperties?: boolean | Schema;
  required?: string[]; anyOf?: Schema[]; items?: Schema; prefixItems?: Schema[];
  minimum?: number; maximum?: number; exclusiveMinimum?: number;
  minItems?: number; maxItems?: number; minLength?: number; maxLength?: number;
  pattern?: string; format?: string;
};
export const object = (v: unknown): v is Record<string, unknown> =>
  typeof v === "object" && v !== null && !Array.isArray(v);
export const exact = (v: unknown, names: string[]): v is Record<string, unknown> =>
  object(v) && Object.keys(v).length === names.length && names.every((key) => Object.hasOwn(v, key));
export const integer = (v: unknown, min = 0, max = Number.MAX_SAFE_INTEGER): v is number =>
  typeof v === "number" && Number.isSafeInteger(v) && v >= min && v <= max;
export const text = (v: unknown, max = 4000): v is string =>
  typeof v === "string" && Array.from(v).length > 0 && Array.from(v).length <= max;
export const stamp = (v: unknown): v is string =>
  typeof v === "string" && /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?(?:Z|\+00:00)$/.test(v) &&
  Number.isFinite(Date.parse(v));
export function same(a: unknown, b: unknown): boolean {
  if (a === b) return true;
  if (Array.isArray(a) && Array.isArray(b)) return a.length === b.length && a.every((v, i) => same(v, b[i]));
  return object(a) && object(b) && Object.keys(a).length === Object.keys(b).length &&
    Object.keys(a).every((key) => Object.hasOwn(b, key) && same(a[key], b[key]));
}
const definitions = contract.$defs as Record<string, Schema>;
// Supplier quote times retain their offsets; all other joint times remain UTC.
const supplierTimes = new Set([
  definitions.ItadOffer.properties?.timestamp,
  ...(definitions.ItadOffer.properties?.expiry.anyOf ?? [])
]);
function validate(value: unknown, schema: Schema, depth: number): boolean {
  if (depth > 48) return false;
  if (schema.$ref) {
    const name = schema.$ref.slice("#/$defs/".length);
    return schema.$ref.startsWith("#/$defs/") && Object.hasOwn(definitions, name) &&
      validate(value, definitions[name], depth + 1);
  }
  if (Object.hasOwn(schema, "const") && value !== schema.const) return false;
  if (schema.enum && !schema.enum.includes(value)) return false;
  if (schema.anyOf) return schema.anyOf.some((part) => validate(value, part, depth + 1));
  switch (schema.type) {
    case "null": return value === null;
    case "boolean": return typeof value === "boolean";
    case "integer":
    case "number":
      return typeof value === "number" && Number.isFinite(value) &&
        (schema.type !== "integer" || Number.isSafeInteger(value)) &&
        (schema.minimum === undefined || value >= schema.minimum) &&
        (schema.maximum === undefined || value <= schema.maximum) &&
        (schema.exclusiveMinimum === undefined || value > schema.exclusiveMinimum);
    case "string": {
      if (typeof value !== "string") return false;
      const length = Array.from(value).length;
      if ((schema.minLength !== undefined && length < schema.minLength) ||
          (schema.maxLength !== undefined && length > schema.maxLength) ||
          (schema.pattern && !new RegExp(schema.pattern).test(value))) return false;
      if (!schema.format) return true;
      if (schema.format === "date-time") return supplierTimes.has(schema) ? priceTimestamp(value) : stamp(value);
      if (schema.format === "uri") return isPriceUrl(value);
      if (schema.format === "uuid") return /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/.test(value);
      if (schema.format === "date") return /^\d{4}-\d\d-\d\d$/.test(value) &&
        Number.isFinite(Date.parse(value)) && new Date(value).toISOString().slice(0, 10) === value;
      return false;
    }
    case "array":
      return Array.isArray(value) &&
        (schema.minItems === undefined || value.length >= schema.minItems) &&
        (schema.maxItems === undefined || value.length <= schema.maxItems) &&
        value.every((item, i) => {
          const itemSchema = schema.prefixItems?.[i] ?? schema.items;
          return itemSchema !== undefined && validate(item, itemSchema, depth + 1);
        });
    case "object": {
      if (!object(value)) return false;
      if (schema.properties) {
        // Optional additions preserve previously saved canonical artifact bytes.
        const properties = Object.entries(schema.properties).filter(([key]) =>
          !(!Object.hasOwn(value, key) && (schema === definitions.JointDescriptor && ["steam_supplement", "report_language"].includes(key) ||
            schema === definitions.JointScope && ["binding_exclusions", "steam_edition", "edition_base", "purchase_selection"].includes(key) ||
            schema === contract && ["edition_base_projection", "presentation", "reader_language", "steam_purchase", "official_site_records"].includes(key) ||
            schema === definitions.JointBinding && ["selected_title", "verified_title_aliases"].includes(key) ||
            schema === definitions.EditionBase && key === "bundle_members" ||
            schema === definitions.WikidataGameProfileProjectionV1 && key === "statement_contexts")));
        return exact(value, properties.map(([key]) => key)) &&
          properties.every(([key, part]) => value[key] !== undefined && validate(value[key], part, depth + 1));
      }
      return object(schema.additionalProperties) && Object.values(value).every((item) =>
        validate(item, schema.additionalProperties as Schema, depth + 1));
    }
    default: return false;
  }
}
export function jointSteamBindingSchema(value: unknown): boolean {
  return validate(value, definitions.JointBinding, 0) && object(value) &&
    value.stream === "steam_store" && ["official_cross_id", "canonical_steam", "author_confirmed_candidate"].includes(String(value.method)) &&
    typeof value.provider_id === "string" && /^[1-9][0-9]{0,9}$/.test(value.provider_id) &&
    integer(Number(value.provider_id), 1, 4_294_967_295);
}

export function steamPurchaseSchema(value: unknown, kind: "SteamPurchaseCatalog" | "SteamPurchaseSelection"): boolean {
  return validate(value, definitions[kind], 0);
}

export function jointOutcomesSchema(value: unknown): boolean {
  return Array.isArray(value) && value.length === 6 &&
    value.every((row) => validate(row, definitions.SourceOutcome, 0));
}

export function jointSchema(value: unknown): boolean {
  try {
    return new TextEncoder().encode(JSON.stringify(value)).length <= 1_048_576 &&
      validate(value, contract as Schema, 0);
  } catch { return false; }
}
