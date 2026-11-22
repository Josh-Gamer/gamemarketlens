/** Joint v1 is a separate fourteen-section contract; legacy guards stay closed. */
import type { AutomaticResearchReportExport, AutomaticReportProviderMetadata,
  AutomaticReportSectionStatus } from "./automaticResearchReport";
import { isPriceUrl, snapshot as priceSnapshot } from "./itadPriceSnapshot";
import { reportPresentationValid, type JointReportPresentation, type ReportLanguage } from "./reportLanguage";
import { canonicalScopeValid, canonicalStream, nativePriceSnapshot, nativeCriticSnapshot,
  type JointPrices, type JointCritics } from "./jointNativeEvidence";
import { isJointSelection, selectionSource, selectionId, type JointSelection,
  type SelectedJointResearchObject } from "./jointSelection";
import { snapshot as criticSnapshot, type CriticSelection,
  OPINION_PREFIX } from "./opencriticEvidence";
import { exact, integer, jointOutcomesSchema, jointSchema, jointSteamBindingSchema, object, same, stamp, text } from "./jointSchema";
import { supplementEvidenceValid, type SteamSupplementProvenance } from "./jointSteamSupplement";
import { baseFor, baseReferences, editionBaseOriginal, editionBaseProof, editionBaseScope,
  subjectIgdbId, type EditionBase } from "./editionBase";
import { purchaseEvidenceValid, type SteamPurchaseEvidence } from "./steamPurchase";
import { purchaseSelectionValid, type SteamPurchaseSelection } from "./steamPurchaseSelection";

export const JOINT_OPERATION = "research_report_joint_game_evidence_run" as const;
export const JOINT_STREAMS = ["igdb", "wikidata", "steam_store", "steam_reviews", "opencritic", "itad"] as const;
export type JointStream = typeof JOINT_STREAMS[number];
export const JOINT_SECTIONS = ["executive_summary", "game_profile", "product_positioning",
  "core_experience_and_differentiation", "strengths", "weaknesses_and_player_pain_points",
  "player_feedback_themes", "professional_critic_evaluation", "pricing_and_promotions",
  "competitor_comparison", "recent_developments", "opportunities_and_risks",
  "agent_summary_and_next_checks", "evidence_and_limitations"] as const;
export type JointSectionId = typeof JOINT_SECTIONS[number];
type ResearchObject = AutomaticResearchReportExport["research_object"];
export interface JointBinding {
  stream: JointStream; provider_id: string; selected_title?: string | null; method: string; evidence_references: string[];
  verified_title_aliases?: string[];
  game_type: string; edition: "base_game" | "selected_edition"; platform: string; region: string;
}
export const BINDING_EXCLUSION_REASONS = ["identity_conflict", "binding_unverified", "provider_permission",
  "provider_quota", "source_queue_busy", "source_wait_expired", "timeout", "upstream_unavailable", "invalid_upstream_response", "no_data",
  "transient_rate_limit", "not_configured"] as const;
export interface BindingExclusion { stream: JointStream; reason: typeof BINDING_EXCLUSION_REASONS[number] }
export interface SteamEdition {
  igdb_id: string; title: string; steam_app_id: number; evidence_references: string[];
}
export interface JointScope {
  purchase_selection?: SteamPurchaseSelection | null;
  binding_exclusions?: BindingExclusion[];
  steam_edition?: SteamEdition | null;
  edition_base?: EditionBase | null;
  research_object: ResearchObject; requested_streams: JointStream[]; bindings: JointBinding[];
  use_versions: { stream: JointStream; version: string; storage: boolean; model_text: boolean;
    model_metrics: boolean; display: boolean; export: boolean; retention_until: string | null }[];
  locale: "en" | "zh-CN" | "zh-TW"; country: "US"; currency: "USD"; price_platform: "Windows";
  shops: [61, 35]; review_strata: string; critic_policy: string; limits_version: string;
}
export interface JointOutcome {
  stream: JointStream; requested: boolean; disposition: "acquired" | "missing" | "excluded";
  coverage: "complete" | "partial" | null; reason: string; attempt_at: string | null;
  started_at: string | null; ended_at: string | null; supplier_observed_at: string | null;
  supplier_updated_at: string | null; attempt_count: number; authorized_dispatch_count: number;
  observed_response_count: number; supplier_internal_count: null; received_count: number | null;
  excluded_count: number | null; retained_count: number | null; binding_reference: string | null;
  use_grant_reference: string | null; limitations: string[];
}
export interface JointSource {
  source_id: string; stream: JointStream; provider_source_id: string; canonical_url: string;
  attribution: string; retrieved_at: string; language: string | null; platform: string | null;
  region: string | null; content_sha256: string; synthetic: boolean;
}
export interface JointFact {
  fact_id: string; source_id: string; stream: JointStream;
  kind: "metadata" | "metadata_text" | "store_text" | "player_text" | "critic_metric" | "critic_entry" | "offer" | "steam_offer";
  section_id: JointSectionId; locator: string; statement: string; language: string | null;
  polarity: "positive" | "negative" | null; model_eligible: boolean;
}
export interface JointClaim {
  claim_id: string; section_id: JointSectionId; statement: string; fact_ids: string[];
  classification: "observation" | "quotation" | "analysis_inference";
}
export interface JointSection {
  section_id: JointSectionId; title: string; status: AutomaticReportSectionStatus;
  summary: string | null; limitation: string | null; claim_ids: string[]; fact_ids: string[]; source_ids: string[];
}
export interface JointReport {
  schema_version: "automatic_joint_game_report_v1"; report_contract_version: "joint_game_report_v1";
  report_id: string; research_object: ResearchObject; source_records: JointSource[];
  structured_facts: JointFact[]; report_claims: JointClaim[]; sections: JointSection[];
  top_finding_claim_ids: string[]; provider_metadata: AutomaticReportProviderMetadata;
  generated_at: string; markdown: string;
}
export interface JointReportExport {
  schema_version: "selected_joint_game_evidence_v1"; family: "joint_game_evidence";
  descriptor: { descriptor_version: 1; operation: typeof JOINT_OPERATION; report_family: "joint_game_evidence";
    outer_schema: "selected_joint_game_evidence_v1"; scope: JointScope;
    report_language?: ReportLanguage | null;
    steam_supplement?: SteamSupplementProvenance };
  report: JointReport; outcomes: JointOutcome[]; coverage: "complete" | "partial" | "limited";
  critic_evidence: { projection: JointCritics; selection: CriticSelection } | null;
  pricing: JointPrices | null;
  steam_purchase?: SteamPurchaseEvidence | null;
  official_site_records?: { stream: "igdb" | "steam_store"; provider_source_id: string;
    source_id: string; values: { locator: string; url: string }[] }[];
  igdb_projection: Record<string, unknown> | null; wikidata_projection: Record<string, unknown> | null;
  edition_base_projection?: Record<string, unknown> | null;
  presentation?: JointReportPresentation | null;
  reader_language?: ReportLanguage | null;
  markdown: string;
}
export interface JointRunData {
  operation: typeof JOINT_OPERATION; rendered_markdown: string; json_export: JointReportExport;
  run_metadata: {
    schema_version: JointReport["schema_version"]; report_contract_version: JointReport["report_contract_version"];
    report_id: string; generated_at: string; provider: "mock" | "openai"; provider_mode: "offline" | "online";
    extractor_model: string; extractor_prompt_version: string; synthesizer_model: string;
    synthesizer_prompt_version: string; provider_call_count: number;
  };
}
export interface JointIdentity {
  purchase_selection?: SteamPurchaseSelection | null;
  operation: "joint_game_identity_manifest";
  selection: JointSelection;
  requested_streams: JointStream[]; verified_at: string; expires_at: string;
  fresh_source_requests: number; report_generated: false;
  bound_streams?: JointStream[] | null; binding_exclusions?: BindingExclusion[];
  trial_ends_at?: string | null;
  private_access?: boolean;
  steam_edition?: SteamEdition | null;
  edition_base?: EditionBase | null;
  steam_candidate?: { title: string; binding: JointBinding; source_url: string } | null;
}
export interface JointInsufficient {
  operation: typeof JOINT_OPERATION; status: "insufficient_evidence";
  outcomes: JointOutcome[]; provider_call_count: 0;
}
const unique = <T,>(rows: T[]) => new Set(rows).size === rows.length;
const canonicalStreams = (rows: JointStream[]) => same(rows, JOINT_STREAMS.filter((s) => rows.includes(s)));
const caps: Record<JointStream, number> = { igdb: 12, wikidata: 8, steam_store: 8, steam_reviews: 16, opencritic: 14, itad: 6 };
const requests: Record<JointStream, number> = { igdb: 4, wikidata: 2, steam_store: 1, steam_reviews: 4, opencritic: 3, itad: 3 };
const kinds: Record<JointStream, JointFact["kind"][]> = {
  igdb: ["metadata", "metadata_text"], wikidata: ["metadata", "metadata_text"], steam_store: ["store_text", "steam_offer"],
  steam_reviews: ["player_text"], opencritic: ["critic_metric", "critic_entry"], itad: ["offer"]
};
export function isJointIdentity(value: unknown): value is JointIdentity {
  const fields = ["operation", "selection", "requested_streams", "verified_at", "expires_at", "fresh_source_requests", "report_generated"];
  if (object(value) && Object.hasOwn(value, "steam_candidate")) fields.push("steam_candidate");
  if (object(value) && Object.hasOwn(value, "steam_edition")) fields.push("steam_edition");
  if (object(value) && Object.hasOwn(value, "edition_base")) fields.push("edition_base");
  if (object(value) && Object.hasOwn(value, "purchase_selection")) fields.push("purchase_selection");
  if (object(value) && Object.hasOwn(value, "bound_streams")) fields.push("bound_streams");
  if (object(value) && Object.hasOwn(value, "trial_ends_at")) fields.push("trial_ends_at");
  if (object(value) && Object.hasOwn(value, "private_access")) fields.push("private_access");
  if (object(value) && Object.hasOwn(value, "binding_exclusions")) fields.push("binding_exclusions");
  if (!exact(value, fields) ||
      value.operation !== "joint_game_identity_manifest" || !integer(value.fresh_source_requests, 0, 32) || value.report_generated !== false ||
      !isJointSelection(value.selection) || !Array.isArray(value.requested_streams) ||
      !value.requested_streams.length || !canonicalStreams(value.requested_streams) ||
      !stamp(value.verified_at) || !stamp(value.expires_at)) return false;
  const candidate = value.steam_candidate;
  const edition = value.steam_edition;
  const base = value.edition_base, boundStreams = value.bound_streams;
  const candidateRefs = object(candidate) && object(candidate.binding) ? candidate.binding.evidence_references : null;
  if (value.purchase_selection != null && (value.private_access !== true ||
      !object(candidate) || !object(candidate.binding) ||
      !value.requested_streams.includes("steam_store") ||
      !purchaseSelectionValid(value.purchase_selection, Number(candidate.binding.provider_id)))) return false;
  if (base != null && (
    value.private_access !== true || edition != null || selectionSource(value.selection) !== "IGDB" ||
    !editionBaseProof(base, selectionId(value.selection)) ||
    !Array.isArray(boundStreams) || !base.inherited_streams.every(stream => boundStreams.includes(stream)) ||
    base.inherited_streams.includes("steam_store") && (!object(candidate) || !object(candidate.binding) ||
      candidate.title !== base.title || candidate.binding.selected_title !== base.title ||
      !Array.isArray(candidateRefs) ||
      !baseReferences(base).every(ref => candidateRefs.includes(ref))))) return false;
  if (edition != null && (
    value.private_access !== true || !object(candidate) ||
    selectionSource(value.selection) !== "IGDB" || !editionProofValid(edition, selectionId(value.selection)) ||
    !object(candidate.binding) || candidate.binding.provider_id !== String(edition.steam_app_id) ||
    !same(candidate.binding.evidence_references, edition.evidence_references))) return false;
  if (value.binding_exclusions !== undefined) {
    const selectedStream = canonicalStream(selectionSource(value.selection));
    const requested = value.requested_streams;
    const bound = value.bound_streams;
    if (!Array.isArray(value.binding_exclusions) || value.binding_exclusions.length > 5 ||
        !value.binding_exclusions.every(e => exact(e, ["stream", "reason"]) &&
          e.stream !== selectedStream && requested.includes(e.stream) &&
          !(Array.isArray(bound) && bound.includes(e.stream)) &&
          BINDING_EXCLUSION_REASONS.some(reason => reason === e.reason)) ||
        !canonicalStreams(value.binding_exclusions.map(e => e.stream))) return false;
  }
  if (value.private_access !== undefined && typeof value.private_access !== "boolean") return false;
  if (value.private_access === true && (value.trial_ends_at != null || !Array.isArray(value.bound_streams))) return false;
  if (value.private_access !== true && value.trial_ends_at == null && value.fresh_source_requests !== 0) return false;
  if (value.trial_ends_at !== undefined && value.trial_ends_at !== null &&
      (!stamp(value.trial_ends_at) || value.trial_ends_at !== value.expires_at ||
       !Array.isArray(value.bound_streams) || !canonicalStreams(value.bound_streams))) return false;
  if (value.bound_streams !== undefined && value.bound_streams !== null &&
      (!Array.isArray(value.bound_streams) || !canonicalStreams(value.bound_streams))) return false;
  if (candidate !== undefined && candidate !== null && (
    !exact(candidate, ["title", "binding", "source_url"]) ||
    !jointSteamBindingSchema(candidate.binding) || !object(candidate.binding) ||
    !steamTitleAliasesValid(candidate.binding) || candidate.title !== (object(edition) ? edition.title : candidate.binding.selected_title ?? value.selection.selected_title) ||
    !isPriceUrl(candidate.source_url))) return false;
  if (selectionSource(value.selection) !== "IGDB" && (value.private_access !== true ||
      !value.requested_streams.includes(canonicalStream(selectionSource(value.selection))) ||
      !value.bound_streams?.includes(canonicalStream(selectionSource(value.selection))))) return false;
  const age = Date.parse(value.expires_at) - Date.parse(value.verified_at);
  return age > 0 && age <= 86400000;
}
function outcomesValid(rows: JointOutcome[]): boolean {
  return same(rows.map((o) => o.stream), JOINT_STREAMS) && rows.every((o) =>
    o.observed_response_count <= o.authorized_dispatch_count && o.authorized_dispatch_count <= o.attempt_count &&
    o.attempt_count <= requests[o.stream] && (o.disposition === "acquired") === (o.coverage !== null) &&
    (!["source_queue_busy", "source_wait_expired"].includes(o.reason) ||
      o.disposition === "excluded" && o.attempt_at === null && o.started_at === null &&
      o.attempt_count === 0 && o.authorized_dispatch_count === 0 && o.observed_response_count === 0) &&
    (o.disposition === "excluded" ? o.attempt_count === 0 ||
      ["identity_conflict", "binding_unverified"].includes(o.reason) && o.requested && o.attempt_at !== null :
      o.requested && o.attempt_at !== null) &&
    (!["identity_conflict", "binding_unverified"].includes(o.reason) ||
      o.requested && o.disposition === "excluded" && (o.retained_count === null || o.retained_count === 0)));
}
export function isJointInsufficient(value: unknown): value is JointInsufficient {
  if (!exact(value, ["operation", "status", "outcomes", "provider_call_count"]) ||
      value.operation !== JOINT_OPERATION || value.status !== "insufficient_evidence" ||
      value.provider_call_count !== 0 || !jointOutcomesSchema(value.outcomes)) return false;
  const rows = value.outcomes as JointOutcome[];
  return outcomesValid(rows) && rows.every((o) => o.disposition !== "acquired");
}

function wikidataCriticBinding(scope: JointScope): boolean {
  const wiki = scope.bindings.find(b => b.stream === "wikidata");
  const critic = scope.bindings.find(b => b.stream === "opencritic");
  if (!wiki || !critic || wiki.method !== "official_cross_id" || critic.method !== "official_cross_id") return false;
  const base = baseFor(scope, "opencritic"), id = subjectIgdbId(scope, "opencritic");
  const prefix = base ? baseReferences(base) : [];
  const edge = "wikidata:" + wiki.provider_id + "/igdb:" + id;
  const reverse = "igdb:" + id + "/wikidata:" + wiki.provider_id;
  return (!base || wiki.selected_title === base.title && critic.selected_title === base.title &&
    prefix.every(ref => wiki.evidence_references.includes(ref))) &&
    (wiki.evidence_references.includes(edge) || wiki.evidence_references.includes(reverse)) &&
    same(critic.evidence_references, [...prefix, edge, "wikidata:" + wiki.provider_id + "/opencritic:" + critic.provider_id]);
}
function bundleProofValid(id: string, steam: string, refs: string[], base?: string): boolean {
  const prefix = "igdb:" + id;
  base ??= refs[2]?.split("/base:")[1];
  if (!base || refs.length < 4 || refs.length > 7 ||
    refs[0] !== prefix || refs[1] !== prefix + "/steam:" + steam ||
    refs[2] !== prefix + "/base:" + base) return false;
  const addons = refs.slice(3).map(ref => ref.split("/addon:")[1]?.split("/parent:")[0] ?? "");
  const ids = [id, base, ...addons];
  return new Set(ids).size === ids.length && ids.every(key => /^[1-9][0-9]*$/.test(key) && Number.isSafeInteger(Number(key))) &&
    addons.every((key, i) => refs[i + 3] === prefix + "/addon:" + key + "/parent:" + base &&
      (i === 0 || Number(addons[i - 1]) < Number(key)));
}
function editionProofValid(value: unknown, base: string): value is SteamEdition {
  return exact(value, ["igdb_id", "title", "steam_app_id", "evidence_references"]) &&
    typeof value.igdb_id === "string" && text(value.title, 180) &&
    value.title === value.title.trim() && !/[\u0000-\u001f\u007f]/.test(value.title) &&
    integer(value.steam_app_id, 1, 4294967295) && Array.isArray(value.evidence_references) &&
    value.evidence_references.every(ref => typeof ref === "string") &&
    bundleProofValid(value.igdb_id, String(value.steam_app_id), value.evidence_references, base);
}
function singleGameBundleValid(scope: JointScope): boolean {
  const binding = scope.bindings.find(b => b.stream === "igdb");
  if (binding?.game_type !== "single_game_bundle") return true;
  const steam = scope.bindings.find(b => b.stream === "steam_store");
  return steam !== undefined && bundleProofValid(binding.provider_id, steam.provider_id, binding.evidence_references);
}

function steamTitleAliasesValid(binding: Record<string, unknown>): boolean {
  const aliases = binding.verified_title_aliases;
  if (aliases === undefined) return true;
  return Array.isArray(aliases) && aliases.length <= 12 && (aliases.length === 0 ||
    binding.stream === "steam_store" && binding.method === "official_cross_id" &&
    aliases.every(title => typeof title === "string" && title.trim().length > 0 &&
      !/[\u0000-\u001f]/u.test(title) && new TextEncoder().encode(title).length <= 720));
}

function steamEditionValid(scope: JointScope): boolean {
  const edition = scope.steam_edition;
  if (edition == null) return true;
  if (!editionProofValid(edition, scope.research_object.canonical_source_id)) return false;
  const rows = scope.bindings.filter(b => b.stream === "steam_store" || b.stream === "steam_reviews");
  return rows.length === 2 && rows.every(b => b.provider_id === String(edition.steam_app_id) &&
    same(b.evidence_references, edition.evidence_references));
}

export function isJointReport(value: unknown): value is JointReportExport {
  if (!jointSchema(value)) return false;
  const v = value as JointReportExport, r = v.report, scope = v.descriptor.scope;
  if (!supplementEvidenceValid(v) || !singleGameBundleValid(scope) || !steamEditionValid(scope) ||
      !editionBaseScope(scope) || !editionBaseOriginal(v) || !purchaseEvidenceValid(v)) return false;
  const facts = new Map(r.structured_facts.map((f) => [f.fact_id, f]));
  const sources = new Map(r.source_records.map((s) => [s.source_id, s]));
  const claims = new Map(r.report_claims.map((c) => [c.claim_id, c]));
  if (!same(scope.research_object, r.research_object) || !canonicalScopeValid(scope) ||
      !same(r.sections.map((s) => s.section_id), JOINT_SECTIONS) ||
      facts.size !== r.structured_facts.length || sources.size !== r.source_records.length ||
      claims.size !== r.report_claims.length || !outcomesValid(v.outcomes) ||
      !canonicalStreams(scope.requested_streams) || !canonicalStreams(scope.bindings.map((b) => b.stream)) ||
      !scope.bindings.every(binding => steamTitleAliasesValid({ ...binding })) ||
      !canonicalStreams(scope.use_versions.map((u) => u.stream)) ||
      !unique(r.source_records.map((s) => s.stream)) || v.markdown !== r.markdown) return false;
  const acquired = v.outcomes.filter((o) => o.disposition === "acquired").map((o) => o.stream);
  const exclusions = scope.binding_exclusions ?? [];
  if (!canonicalStreams(exclusions.map(e => e.stream)) || !exclusions.every(e =>
    scope.requested_streams.includes(e.stream) && !scope.bindings.some(b => b.stream === e.stream) &&
    v.outcomes.some(o => o.stream === e.stream && o.reason === e.reason && o.disposition !== "acquired"))) return false;
  const expected = acquired.length === 1 ? "limited" : same(acquired, scope.requested_streams) &&
    v.outcomes.filter((o) => o.requested).every((o) => o.coverage === "complete") ? "complete" : "partial";
  if (v.coverage !== expected || !same(acquired, r.source_records.map((s) => s.stream)) ||
      !v.outcomes.every((o) => o.requested === scope.requested_streams.includes(o.stream)) ||
      !JOINT_STREAMS.every((s) => r.structured_facts.filter((f) => f.stream === s).length <= caps[s]) ||
      !same(r.top_finding_claim_ids, r.report_claims.filter((c) => c.section_id === "executive_summary").map((c) => c.claim_id))) return false;
  if (!r.source_records.every((s) => {
    const use = scope.use_versions.find((u) => u.stream === s.stream);
    const binding = scope.bindings.find((b) => b.stream === s.stream);
    return isPriceUrl(s.canonical_url) && use?.storage && use.display && use.export &&
      binding?.provider_id === s.provider_source_id && r.structured_facts.some((f) => f.source_id === s.source_id);
  })) return false;
  if (!r.structured_facts.every((f) => {
    const use = scope.use_versions.find((u) => u.stream === f.stream);
    const allowed = ["metadata_text", "store_text", "player_text", "critic_entry"].includes(f.kind) ? use?.model_text : use?.model_metrics;
    return sources.get(f.source_id)?.stream === f.stream && kinds[f.stream].includes(f.kind) &&
      (!f.model_eligible || allowed) && (f.kind !== "player_text" ||
        ["english", "schinese"].includes(f.language ?? "") && f.polarity !== null);
  })) return false;
  if (!r.report_claims.every((c) => {
    if (!unique(c.fact_ids) || !c.fact_ids.every((id) => facts.has(id))) return false;
    const referenced = c.fact_ids.map((id) => facts.get(id)!);
    if (c.classification === "analysis_inference") {
      if (c.section_id !== "professional_critic_evaluation" || !v.critic_evidence ||
          c.statement !== OPINION_PREFIX + v.critic_evidence.selection.opinion ||
          !same(c.fact_ids, v.critic_evidence.selection.opinion_fact_ids)) return false;
    } else if (referenced.length !== 1 || c.statement !== referenced[0].statement ||
        c.classification !== (referenced[0].kind === "player_text" ? "quotation" : "observation")) return false;
    return (!["strengths", "weaknesses_and_player_pain_points", "player_feedback_themes"].includes(c.section_id) ||
      referenced.every((f) => f.kind === "player_text")) &&
      (c.section_id !== "professional_critic_evaluation" || referenced.every((f) => f.stream === "opencritic")) &&
      (c.section_id !== "pricing_and_promotions" || referenced.every((f) =>
        f.stream === "itad" || f.stream === "steam_store" && f.kind === "steam_offer"));
  })) return false;
  if (!r.sections.every((s) => {
    const owned = r.report_claims.filter((c) => c.section_id === s.section_id);
    const ids = [...new Set(owned.flatMap((c) => c.fact_ids))];
    return same(s.claim_ids, owned.map((c) => c.claim_id)) && same(s.fact_ids, ids) &&
      same(s.source_ids, [...new Set(ids.map((id) => facts.get(id)!.source_id))]) &&
      s.summary === (owned[0]?.statement ?? null) && s.title === s.section_id.replaceAll("_", " ").replace(/^./, (c) => c.toUpperCase()) &&
      (s.status === "available" ? owned.length > 0 : owned.length === 0 && !!s.limitation);
  })) return false;
  if (acquired.includes("opencritic") !== (v.critic_evidence !== null) ||
      acquired.includes("itad") !== (v.pricing !== null) ||
      acquired.includes("igdb") !== (v.igdb_projection !== null) ||
      acquired.includes("wikidata") !== (v.wikidata_projection !== null)) return false;
  if (v.pricing) {
    const p = v.pricing, offers = r.structured_facts.filter((f) => f.kind === "offer");
    const legacy = scope.research_object.canonical_source === "IGDB" &&
      scope.bindings.some(b => b.stream === "steam_store" || b.stream === "steam_reviews") &&
      scope.bindings.find(b => b.stream === "itad")?.method !== "author_confirmed_candidate";
    if ((legacy ? !priceSnapshot(p) || !("igdb_id" in p.binding) ||
        p.binding.igdb_id !== Number(scope.steam_edition?.igdb_id ?? subjectIgdbId(scope, "itad")) :
        !nativePriceSnapshot(p, scope)) || offers.length !== p.offers.length ||
        (scope.steam_edition != null && (p.title.toLocaleLowerCase() !== scope.steam_edition.title.toLocaleLowerCase() ||
          p.binding.steam_app_id !== scope.steam_edition.steam_app_id)) ||
        (baseFor(scope, "itad") !== null && p.title.toLocaleLowerCase() !== scope.edition_base!.title.toLocaleLowerCase()) ||
        p.binding.selection_revision !== scope.research_object.revision ||
        p.binding.itad_id !== scope.bindings.find((b) => b.stream === "itad")?.provider_id ||
        !offers.every((f, i) => {
          try { return f.locator === "/offers/" + i &&
            same(JSON.parse(f.statement), { country: scope.country, ...p.offers[i] }); }
          catch { return false; }
        })) return false;
  }
  if (v.critic_evidence) {
    const { projection, selection } = v.critic_evidence;
    const entries = r.structured_facts.filter((f) => f.kind === "critic_entry");
    const originals = projection.reviews.map((row, ordinal) => ({ row, ordinal }))
      .filter(({ row }) => row.snippet !== null);
    const opinions = r.report_claims.filter((c) => c.classification === "analysis_inference");
    const legacy = scope.research_object.canonical_source === "IGDB";
    if ((legacy ? !criticSnapshot(projection, true) || !("igdb_id" in projection.binding) ||
        projection.binding.igdb_id !== Number(subjectIgdbId(scope, "opencritic")) ||
        ((projection.binding.selection_method === "wikidata_cross_id") !== wikidataCriticBinding(scope)) :
        !nativeCriticSnapshot(projection, scope)) ||
        !unique([...selection.high, ...selection.low]) ||
        !unique(selection.opinion_fact_ids) ||
        (baseFor(scope, "opencritic") !== null && projection.title.toLocaleLowerCase() !== scope.edition_base!.title.toLocaleLowerCase()) ||
        projection.binding.selection_revision !== scope.research_object.revision ||
        (scope.steam_edition != null && projection.binding.steam_app_id !== null) ||
        String(projection.binding.opencritic_game_id) !== scope.bindings.find((b) => b.stream === "opencritic")?.provider_id ||
        entries.length !== originals.length || !entries.every((f, i) => {
          try { return f.locator === "/reviews/" + originals[i].ordinal &&
            same(JSON.parse(f.statement), originals[i].row); }
          catch { return false; }
        }) || !selection.opinion_fact_ids.every((id) => [...selection.high, ...selection.low].includes(id)) ||
        (selection.opinion === null) !== (selection.opinion_fact_ids.length === 0) ||
        opinions.length !== (selection.opinion === null ? 0 : 1)) return false;
    for (const band of ["high", "low"] as const) for (const id of selection[band]) {
      const fact = facts.get(id);
      if (!fact || fact.kind !== "critic_entry" || !fact.model_eligible) return false;
      const row = projection.reviews[Number(fact.locator.split("/")[2])];
      try {
        if (!row || row.band !== band || row.numeric !== true || row.snippet === null ||
            row.normalized_score === null || !same(JSON.parse(fact.statement), row)) return false;
      } catch { return false; }
    }
  }
  return reportPresentationValid(v);
}
export function isJointRun(value: unknown, selected?: SelectedJointResearchObject): value is JointRunData {
  if (!exact(value, ["operation", "rendered_markdown", "json_export", "run_metadata"]) ||
      value.operation !== JOINT_OPERATION || !isJointReport(value.json_export) ||
      value.rendered_markdown !== value.json_export.markdown) return false;
  const r = value.json_export.report, p = r.provider_metadata, m = value.run_metadata;
  return same(m, { schema_version: r.schema_version, report_contract_version: r.report_contract_version,
    report_id: r.report_id, generated_at: r.generated_at, provider: p.provider, provider_mode: p.mode,
    extractor_model: p.extractor_model, extractor_prompt_version: p.extractor_prompt_version,
    synthesizer_model: p.synthesizer_model, synthesizer_prompt_version: p.synthesizer_prompt_version,
    provider_call_count: p.provider_call_count }) && p.provider_call_count === 2 &&
    (!selected || r.research_object.canonical_source.toLowerCase() === selected.provider &&
      r.research_object.canonical_source_id === String(selected.sourceGameId) &&
      r.research_object.title === selected.title && r.research_object.revision === selected.selectionRevision);
}
