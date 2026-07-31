export const WIKIDATA_INFORMATION_URL = "https://www.wikidata.org/" as const;
export const WIKIDATA_LICENSE = "CC0" as const;
export const WIKIDATA_MAX_FINAL_CANDIDATES = 5;
export const WIKIDATA_MAX_RESPONSE_BYTES = 192 * 1024;

export interface WikidataIdentityRequest {
  game_name: string;
  language?: string;
}

export interface WikidataIdentityProvenance {
  provider: "wikidata";
  wikidata_id: string;
  entity_url: string;
}

export interface WikidataIdentityCandidate {
  candidate_id: string;
  source: "wikidata";
  wikidata_id: string;
  display_title: string;
  description: string | null;
  identity_provenance: WikidataIdentityProvenance;
  requires_confirmation: true;
}

export interface WikidataIdentityResolveData {
  operation: "wikidata_identity_resolve";
  provider: "wikidata";
  request_mode: "name";
  requested_language: string;
  candidates: WikidataIdentityCandidate[];
  attribution: {
    source: "Wikidata";
    information_url: typeof WIKIDATA_INFORMATION_URL;
    license: typeof WIKIDATA_LICENSE;
  };
}

export interface WikidataIdentityValidationResult {
  request: WikidataIdentityRequest | null;
  errors: Partial<Record<"gameName" | "language", string>>;
}

const CANDIDATE_KEYS = [
  "candidate_id",
  "source",
  "wikidata_id",
  "display_title",
  "description",
  "identity_provenance",
  "requires_confirmation"
] as const;
const QID_PATTERN = /^Q[1-9]\d*$/;
const LANGUAGE_PATTERN = /^[A-Za-z]{2,8}(?:-[A-Za-z0-9]{1,8})*$/;

const isRecord = (value: unknown): value is Record<string, unknown> =>
  typeof value === "object" && value !== null && !Array.isArray(value);

function hasExactKeys(
  value: unknown,
  keys: readonly string[]
): value is Record<string, unknown> {
  return isRecord(value) && Object.keys(value).length === keys.length &&
    keys.every((key) => Object.prototype.hasOwnProperty.call(value, key));
}

function hasUnsafeCodeUnit(value: string): boolean {
  for (let index = 0; index < value.length; index += 1) {
    const unit = value.charCodeAt(index);
    if (unit <= 0x1f || unit === 0x7f) return true;
    if (unit >= 0xd800 && unit <= 0xdbff) {
      const next = value.charCodeAt(index + 1);
      if (!(next >= 0xdc00 && next <= 0xdfff)) return true;
      index += 1;
    } else if (unit >= 0xdc00 && unit <= 0xdfff) return true;
  }
  return false;
}

function normalizeText(
  value: string,
  minimumScalars: number,
  maximumScalars: number,
  maximumBytes: number
): string | null {
  if (hasUnsafeCodeUnit(value)) return null;
  const normalized = value.normalize("NFC").trim();
  if (hasUnsafeCodeUnit(normalized)) return null;
  const scalarLength = Array.from(normalized).length;
  if (scalarLength < minimumScalars || scalarLength > maximumScalars) return null;
  if (new TextEncoder().encode(normalized).byteLength > maximumBytes) return null;
  return normalized;
}

function normalizeLanguage(value: string): string | null {
  const normalized = normalizeText(value, 2, 35, 35);
  if (!normalized || !normalized.match(LANGUAGE_PATTERN)) return null;
  return normalized.split("-").map((part, index) => {
    if (index === 0) return part.toLowerCase();
    if (/^[A-Za-z]{4}$/.test(part)) {
      return part[0]!.toUpperCase() + part.slice(1).toLowerCase();
    }
    if (/^[A-Za-z]{2}$/.test(part) || /^\d{3}$/.test(part)) {
      return part.toUpperCase();
    }
    return part.toLowerCase();
  }).join("-");
}

export function validateWikidataIdentityInput(
  gameName: string,
  language: string
): WikidataIdentityValidationResult {
  const errors: WikidataIdentityValidationResult["errors"] = {};
  const normalizedName = normalizeText(gameName, 1, 120, 480);
  const normalizedLanguage = language.trim() ? normalizeLanguage(language) : "en";
  if (!normalizedName) {
    errors.gameName = "Enter 1–120 safe Unicode characters (480 UTF-8 bytes maximum).";
  }
  if (!normalizedLanguage) {
    errors.language = "Enter a valid 2–35 character language tag.";
  }
  if (!normalizedName || !normalizedLanguage) return { request: null, errors };
  return {
    request: {
      game_name: normalizedName,
      ...(language.trim() ? { language: normalizedLanguage } : {})
    },
    errors
  };
}

function isSafeText(
  value: unknown,
  maximumScalars: number,
  maximumBytes: number
): value is string {
  return typeof value === "string" &&
    normalizeText(value, 1, maximumScalars, maximumBytes) === value;
}


export function isWikidataQid(value: unknown): value is string {
  return typeof value === "string" && QID_PATTERN.test(value);
}

export function wikidataEntityUrl(qid: string): string | null {
  return isWikidataQid(qid) ? `https://www.wikidata.org/wiki/${qid}` : null;
}

function isProvenance(value: unknown, qid: string): value is WikidataIdentityProvenance {
  return hasExactKeys(value, ["provider", "wikidata_id", "entity_url"]) &&
    value.provider === "wikidata" && value.wikidata_id === qid &&
    value.entity_url === wikidataEntityUrl(qid);
}


function isCandidate(value: unknown): value is WikidataIdentityCandidate {
  if (!hasExactKeys(value, CANDIDATE_KEYS) ||
      typeof value.candidate_id !== "string" ||
      !/^wdc-[0-9a-f]{12}$/.test(value.candidate_id) ||
      value.source !== "wikidata" || !isWikidataQid(value.wikidata_id) ||
      !isSafeText(value.display_title, 300, 1200) ||
      !(value.description === null || isSafeText(value.description, 500, 2000)) ||
      !isProvenance(value.identity_provenance, value.wikidata_id) ||
      value.requires_confirmation !== true) return false;
  return true;
}

export function isWikidataIdentityResolveData(
  value: unknown,
  request?: WikidataIdentityRequest
): value is WikidataIdentityResolveData {
  if (!hasExactKeys(value, [
    "operation",
    "provider",
    "request_mode",
    "requested_language",
    "candidates",
    "attribution"
  ]) || value.operation !== "wikidata_identity_resolve" ||
      value.provider !== "wikidata" || value.request_mode !== "name" ||
      typeof value.requested_language !== "string" ||
      normalizeLanguage(value.requested_language) !== value.requested_language ||
      !Array.isArray(value.candidates) ||
      value.candidates.length > WIKIDATA_MAX_FINAL_CANDIDATES ||
      !value.candidates.every(isCandidate) ||
      !hasExactKeys(value.attribution, ["source", "information_url", "license"]) ||
      value.attribution.source !== "Wikidata" ||
      value.attribution.information_url !== WIKIDATA_INFORMATION_URL ||
      value.attribution.license !== WIKIDATA_LICENSE) return false;
  if (request) {
    const expectedLanguage = request.language ?? "en";
    if (value.requested_language !== expectedLanguage) return false;
  }
  const qids = value.candidates.map((candidate) => candidate.wikidata_id);
  const candidateIds = value.candidates.map((candidate) => candidate.candidate_id);
  if (new Set(qids).size !== qids.length ||
      new Set(candidateIds).size !== candidateIds.length) return false;
  return new TextEncoder().encode(JSON.stringify(value)).byteLength <=
    WIKIDATA_MAX_RESPONSE_BYTES;
}
