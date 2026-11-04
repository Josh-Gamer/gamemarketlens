/** C snapshots have their own custody hashes; original/B bindings stay unchanged. */
import { instant, keys, utc } from "./bffWire";
import { hash, key, list, one, text } from "./strategyWirePrimitives";
import type { StrategyEvidence } from "./strategyWire";

export interface ReaderSourceBinding {
  family: "steam_news" | "official_web" | "gamalytic";
  evidence_id: string; subject_id: string; source_id: string; source_url: string;
  locator: string; retrieved_at: string; original_sha256: string; content_sha256: string;
}
const binding = (v: unknown): v is ReaderSourceBinding => keys(v, ["family", "evidence_id", "subject_id",
  "source_id", "source_url", "locator", "retrieved_at", "original_sha256", "content_sha256"]) &&
  one(v.family, ["steam_news", "official_web", "gamalytic"]) && key(v.evidence_id) && key(v.subject_id) &&
  key(v.source_id) && text(v.source_url, 2000) && text(v.locator, 500) && utc(v.retrieved_at) &&
  hash(v.original_sha256) && hash(v.content_sha256);
function familyMatches(b: ReaderSourceBinding, e: StrategyEvidence): boolean {
  if (b.family === "steam_news") return /^e-news-[a-f0-9]{24}$/.test(e.evidence_id) &&
    /^s-news-[1-9][0-9]*$/.test(e.source_id) && e.locator === "/item/excerpt" &&
    e.section === "recent_developments" && e.nature === "testimony" && e.reading_extent === "bounded_excerpt";
  if (b.family === "official_web") return /^e-web-[a-f0-9]{24}$/.test(e.evidence_id) &&
    /^s-web-[a-f0-9]{24}$/.test(e.source_id) && /^\/pages\/[0-9]+\/excerpt$/.test(e.locator) &&
    e.section === "recent_developments" && e.nature === "testimony" && e.reading_extent === "bounded_excerpt";
  const app = /^s-gamalytic-([1-9][0-9]*)$/.exec(e.source_id)?.[1];
  return /^e-gamalytic-[a-f0-9]{24}$/.test(e.evidence_id) && !!app &&
    e.source_url === "https://api.gamalytic.com/game/" + app && e.locator.startsWith("/") &&
    (e.nature === "source_fact" && e.locator === "/description" && e.section === "product_positioning" &&
      e.reading_extent === "bounded_excerpt" || e.nature === "supplier_estimate" && e.reading_extent === "retained_fact" &&
      ["core_experience_and_differentiation", "opportunities_and_risks"].includes(e.section));
}
/** Returns only evidence still requiring the original/B relationship guard. */
export function baseReaderEvidence(bindings: unknown, evidence: StrategyEvidence[]): StrategyEvidence[] | null {
  if (!list(bindings, binding, 0, 192) || new Set(bindings.map(b => b.evidence_id)).size !== bindings.length) return null;
  const facts = new Map(evidence.map(e => [e.evidence_id, e]));
  if (!bindings.every(b => {
    const e = facts.get(b.evidence_id);
    return e && e.web_allowed && e.pdf_allowed && familyMatches(b, e) &&
      b.subject_id === e.subject_id && b.source_id === e.source_id && b.source_url === e.source_url &&
      b.locator === e.locator && b.original_sha256 === e.original_sha256 && b.content_sha256 === e.content_sha256 &&
      instant(b.retrieved_at) === instant(e.retrieved_at);
  })) return null;
  const supplemental = new Set(bindings.map(b => b.evidence_id));
  const base = evidence.filter(e => !supplemental.has(e.evidence_id));
  return base.some(e => /^e-(news|web|gamalytic)-/.test(e.evidence_id)) ? null : base;
}
