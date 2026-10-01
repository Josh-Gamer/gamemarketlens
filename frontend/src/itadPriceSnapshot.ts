import {
  isAutomaticResearchReportExport, isRunMetadata, runMetadataMatchesReport,
  type AutomaticResearchReportExport, type AutomaticResearchReportRunMetadata,
  type SelectedAutomaticReportResearchObject
} from "./automaticResearchReport";

export const ITAD_OPERATION = "research_report_igdb_itad_price_snapshot_run" as const;
export const ITAD_SCHEMA = "selected_igdb_itad_price_snapshot_v1" as const;
interface NamedId { id: number; name: string }
interface Money { amount: string; amountInt: number; currency: string }
export interface PriceOffer {
  shop: NamedId; price: Money; regular: Money; cut: number; voucher: null;
  platforms: NamedId[]; drm: NamedId[]; timestamp: string; expiry: string | null; url: string;
}
export interface PriceBinding {
  igdb_id: number; steam_app_id: number; itad_id: string; selection_revision: number;
  country: "US"; shops: [61, 35]; platform: "Windows"; vouchers: false; contract: typeof ITAD_SCHEMA;
}
export interface Snapshot<B = PriceBinding> {
  binding: B; title: string; canonical_url: string; retrieved_at: string;
  offers: PriceOffer[]; omissions: { shop_id: 61 | 35; reason: string }[]; coverage: "complete" | "partial";
}
interface PriceReference { research_object_id: string; report_id: string }
export interface PriceEvidence {
  schema_version: "itad_price_evidence_v1";
  source: PriceReference & {
    source_id: string; source_type: "multi_store_price_snapshot";
    attribution: "ITAD — third-party price aggregator"; projection_sha256: string; projection: Snapshot;
  };
  facts: (PriceReference & { fact_id: string; source_id: string;
    locator: { kind: "canonical_projection_json_pointer"; pointer: string; projection_sha256: string };
    observation: PriceOffer })[];
  claims: (PriceReference & { claim_id: string; fact_id: string; kind: "supplier_offer_observation" })[];
}
export interface ItadPriceSnapshotExport {
  schema_version: typeof ITAD_SCHEMA; report: AutomaticResearchReportExport;
  price_evidence: PriceEvidence; markdown: string;
}
export interface ItadPriceSnapshotRunData {
  operation: typeof ITAD_OPERATION; rendered_markdown: string;
  json_export: ItadPriceSnapshotExport; run_metadata: AutomaticResearchReportRunMetadata;
}
function keys(value: unknown, names: string[]): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value) &&
    Object.keys(value).length === names.length && names.every((key) => Object.hasOwn(value, key));
}
function text(value: unknown, max = 180): value is string {
  return typeof value === "string" && value.length > 0 && Array.from(value).length <= max &&
    !/[\u0000-\u001f\u007f-\u009f]/.test(value);
}
function integer(value: unknown, min: number, max: number): value is number {
  return typeof value === "number" && Number.isSafeInteger(value) && value >= min && value <= max;
}
export function timestamp(value: unknown): value is string {
  return typeof value === "string" && value.length <= 40 &&
    /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?(?:Z|[+-]\d\d:\d\d)$/.test(value) &&
    Number.isFinite(Date.parse(value));
}
export function isPriceUrl(value: unknown): value is string {
  if (typeof value !== "string" || value.length < 1 || value.length > 2048) return false;
  try {
    if (/[\u0000-\u0020\u007f-\u009f\\<>"]/.test(decodeURIComponent(value))) return false;
    const url = new URL(value);
    return value.startsWith("https://") && url.protocol === "https:" && !url.username && !url.password &&
      (!url.port || url.port === "443") && /^[A-Za-z0-9.-]{1,253}$/.test(url.hostname) && url.hostname.includes(".");
  } catch { return false; }
}
function named(value: unknown): value is NamedId {
  return keys(value, ["id", "name"]) && integer(value.id, 0, 2147483647) && text(value.name);
}
function money(value: unknown): value is Money {
  if (!keys(value, ["amount", "amountInt", "currency"]) || typeof value.amount !== "string" ||
      !/^(?:0|[1-9]\d{0,9})(?:\.\d{1,12})?$/.test(value.amount) ||
      !integer(value.amountInt, 0, Number.MAX_SAFE_INTEGER) ||
      typeof value.currency !== "string" || !/^[A-Z]{3}$/.test(value.currency)) return false;
  const [whole, fraction = ""] = value.amount.split(".");
  return BigInt(whole) < 1000000000n || (BigInt(whole) === 1000000000n && !/[1-9]/.test(fraction));
}
function offer(value: unknown, retrieved: string): value is PriceOffer {
  if (!keys(value, ["shop", "price", "regular", "cut", "voucher", "platforms", "drm", "timestamp", "expiry", "url"]) ||
      !named(value.shop) || ![61, 35].includes(value.shop.id) || !money(value.price) || !money(value.regular) ||
      value.price.currency !== value.regular.currency || !integer(value.cut, 0, 100) || value.voucher !== null ||
      !Array.isArray(value.platforms) || value.platforms.length > 16 || !value.platforms.every(named) ||
      !value.platforms.some((p) => p.id === 1 && p.name === "Windows") ||
      !Array.isArray(value.drm) || value.drm.length > 16 || !value.drm.every(named) ||
      !timestamp(value.timestamp) || !(value.expiry === null || timestamp(value.expiry)) || !isPriceUrl(value.url)) return false;
  const age = Date.parse(retrieved) - Date.parse(value.timestamp);
  return age >= -300000 && (value.expiry === null || Date.parse(value.expiry) > Date.parse(retrieved));
}
function binding(value: unknown): value is PriceBinding {
  return keys(value, ["igdb_id", "steam_app_id", "itad_id", "selection_revision", "country", "shops", "platform", "vouchers", "contract"]) &&
    integer(value.igdb_id, 1, Number.MAX_SAFE_INTEGER) && integer(value.steam_app_id, 1, 4294967295) &&
    integer(value.selection_revision, 1, 1000000) && typeof value.itad_id === "string" &&
    /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/.test(value.itad_id) &&
    value.country === "US" && JSON.stringify(value.shops) === "[61,35]" && value.platform === "Windows" &&
    value.vouchers === false && value.contract === ITAD_SCHEMA;
}
export function snapshot(value: unknown): value is Snapshot {
  return snapshotWithBinding(value, binding);
}
export function snapshotWithBinding<B>(value: unknown, validBinding: (value: unknown) => value is B): value is Snapshot<B> {
  if (!keys(value, ["binding", "title", "canonical_url", "retrieved_at", "offers", "omissions", "coverage"]) ||
      !validBinding(value.binding) || !text(value.title) || !isPriceUrl(value.canonical_url) ||
      !timestamp(value.retrieved_at) || !/(Z|\+00:00)$/.test(value.retrieved_at) ||
      !Array.isArray(value.offers) || value.offers.length < 1 || value.offers.length > 2 ||
      !value.offers.every((item) => offer(item, value.retrieved_at as string)) ||
      !Array.isArray(value.omissions) || value.omissions.length > 2 ||
      !value.omissions.every((item) => keys(item, ["shop_id", "reason"]) && (item.shop_id === 61 || item.shop_id === 35) &&
        typeof item.reason === "string" && ["voucher_condition", "windows_unconfirmed", "expired", "future_timestamp", "stale_timestamp"].includes(item.reason)) ||
      value.coverage !== (value.offers.length === 2 ? "complete" : "partial")) return false;
  const shops = [...value.offers.map((o) => o.shop.id), ...value.omissions.map((o) => o.shop_id)];
  return new Set(shops).size === shops.length && new Set(value.offers.map((o) => o.price.currency)).size === 1;
}
function same(left: unknown, right: unknown): boolean {
  if (left === right) return true;
  if (Array.isArray(left) && Array.isArray(right)) return left.length === right.length && left.every((v, i) => same(v, right[i]));
  if (typeof left !== "object" || left === null || typeof right !== "object" || right === null) return false;
  const a = left as Record<string, unknown>, b = right as Record<string, unknown>;
  return Object.keys(a).length === Object.keys(b).length && Object.keys(a).every((key) => Object.hasOwn(b, key) && same(a[key], b[key]));
}
export function isItadPriceSnapshotExport(value: unknown): value is ItadPriceSnapshotExport {
  if (!keys(value, ["schema_version", "report", "price_evidence", "markdown"]) || value.schema_version !== ITAD_SCHEMA ||
      !isAutomaticResearchReportExport(value.report) || typeof value.markdown !== "string" ||
      !value.markdown.startsWith(value.report.markdown) ||
      !keys(value.price_evidence, ["schema_version", "source", "facts", "claims"])) return false;
  const e = value.price_evidence, report = value.report;
  if (e.schema_version !== "itad_price_evidence_v1" ||
      !keys(e.source, ["source_id", "research_object_id", "report_id", "source_type", "attribution", "projection_sha256", "projection"]) ||
      typeof e.source.source_id !== "string" || !/^src-[0-9a-f]{12}$/.test(e.source.source_id) ||
      e.source.source_type !== "multi_store_price_snapshot" || e.source.attribution !== "ITAD — third-party price aggregator" ||
      typeof e.source.projection_sha256 !== "string" || !/^[0-9a-f]{64}$/.test(e.source.projection_sha256) ||
      !snapshot(e.source.projection) || !Array.isArray(e.facts) || !Array.isArray(e.claims)) return false;
  const source = e.source, projection = e.source.projection;
  const ref = (v: Record<string, unknown>) => v.report_id === report.report_id &&
    v.research_object_id === report.research_object.research_object_id;
  if (!ref(source) || projection.binding.selection_revision !== report.research_object.revision ||
      report.source_records.length !== 1 || report.source_records[0].source_type !== "igdb_game_profile" ||
      report.research_object.canonical_source !== "IGDB" ||
      report.research_object.canonical_source_id !== String(projection.binding.igdb_id) ||
      e.facts.length !== projection.offers.length || e.claims.length !== e.facts.length ||
      report.provider_metadata.provider !== "openai" || report.provider_metadata.mode !== "online" ||
      report.provider_metadata.provider_call_count !== 2) return false;
  const factIds = new Set<string>(), claimIds = new Set<string>();
  return e.facts.every((fact, i) => {
    const claim = (e.claims as unknown[])[i];
    if (!keys(fact, ["fact_id", "source_id", "research_object_id", "report_id", "locator", "observation"]) ||
        typeof fact.fact_id !== "string" || !/^price-fact-[0-9a-f]{12}$/.test(fact.fact_id) || factIds.has(fact.fact_id) ||
        fact.source_id !== source.source_id || !ref(fact) ||
        !keys(fact.locator, ["kind", "pointer", "projection_sha256"]) ||
        fact.locator.kind !== "canonical_projection_json_pointer" || fact.locator.pointer !== "/offers/" + i ||
        fact.locator.projection_sha256 !== source.projection_sha256 || !same(fact.observation, projection.offers[i]) ||
        !keys(claim, ["claim_id", "fact_id", "research_object_id", "report_id", "kind"]) ||
        typeof claim.claim_id !== "string" || !/^price-claim-[0-9a-f]{12}$/.test(claim.claim_id) ||
        claimIds.has(claim.claim_id) || claim.fact_id !== fact.fact_id || !ref(claim) || claim.kind !== "supplier_offer_observation") return false;
    factIds.add(fact.fact_id); claimIds.add(claim.claim_id); return true;
  });
}
export function isItadPriceSnapshotRunData(
  value: unknown, expected?: SelectedAutomaticReportResearchObject
): value is ItadPriceSnapshotRunData {
  if (!keys(value, ["operation", "rendered_markdown", "json_export", "run_metadata"]) ||
      value.operation !== ITAD_OPERATION || !isItadPriceSnapshotExport(value.json_export) ||
      value.rendered_markdown !== value.json_export.markdown || !isRunMetadata(value.run_metadata) ||
      !runMetadataMatchesReport(value.run_metadata, value.json_export.report)) return false;
  const b = value.json_export.price_evidence.source.projection.binding;
  return !expected || (b.igdb_id === expected.sourceGameId && b.selection_revision === expected.selectionRevision &&
    value.json_export.report.research_object.title === expected.title);
}
