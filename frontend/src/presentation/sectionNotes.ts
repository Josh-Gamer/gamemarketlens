import type { JointReportExport, JointSection } from "../jointReport";
import { baseFor } from "../editionBase";
import { purchaseText } from "./steamPurchase";
import { utcTimeLabel } from "./format";
import { steamDescriptionGap } from "./sourceFailure";

export type ReaderNote = { text: string; values?: Record<string, string | number> };
export function sectionStatus(section: JointSection): string {
  if (section.status === "available") return "Evidence available";
  return section.status === "insufficient_evidence" &&
    ["agent_summary_and_next_checks", "evidence_and_limitations"].includes(section.section_id)
    ? "Insufficient evidence for game/market conclusions · See saved note"
    : section.status.replaceAll("_", " ");
}

/** Only the exact application-owned fallback describes an empty base section. */
export function hasBaseObservationGap(section: JointSection): boolean {
  return section.status === "insufficient_evidence" && !section.claim_ids.length && section.limitation ===
    "No qualifying evidence supports this section. No outside facts or cross-source substitution were used.";
}

/** Scope notices stay visible even when detailed evidence is collapsed. */
export function chapterScopeNotes(value: JointReportExport, section: JointSection): ReaderNote[] {
  const edition = editionNote(value, section);
  const notes = edition ? [edition] : [];
  if (section.section_id === "product_positioning") {
    const gap = steamDescriptionGap(value.outcomes.find(o => o.stream === "steam_store"));
    if (gap) notes.push({ text: gap });
  }
  return notes;
}

function editionNote(value: JointReportExport, section: JointSection): ReaderNote | null {
  const scope = value.descriptor.scope, base = scope.edition_base;
  if (base) {
    if (section.section_id === "pricing_and_promotions" && baseFor(scope, "itad") && value.pricing) return {
      text: value.steam_purchase
        ? purchaseText("edition_price_scope", value.reader_language ?? value.presentation?.language ?? "en")
        : "Prices below are for the base game {base}. No verified price for {edition} is available.",
      values: { base: base.title, edition: value.report.research_object.title },
    };
    if (section.section_id === "executive_summary" || value.report.structured_facts.some(fact =>
      section.fact_ids.includes(fact.fact_id) && (baseFor(scope, fact.stream) ||
        fact.stream === "igdb" && fact.locator.startsWith("/edition_base/")))) return {
      text: "Selected edition: {edition}. Verified base game: {base}. This chapter includes base-game evidence; it does not establish edition-exclusive features or prices.",
      values: { base: base.title, edition: value.report.research_object.title },
    };
  }
  const edition = scope.steam_edition;
  if (!edition || !["executive_summary", "product_positioning", "core_experience_and_differentiation",
    "strengths", "weaknesses_and_player_pain_points", "player_feedback_themes", "pricing_and_promotions"].includes(section.section_id)) return null;
  return {
    text: "Research subject: {game}. Steam edition: {edition}. Store information, player reviews and prices describe this edition; available media reviews describe the selected game.",
    values: { game: value.report.research_object.title, edition: edition.title },
  };
}

/** Counts come from validated saved owners. Free-text notes are never parsed. */
export function sectionNotes(value: JointReportExport, section: JointSection): ReaderNote[] {
  if (!section.limitation) return [];
  if (section.section_id === "player_feedback_themes") {
    const facts = value.report.structured_facts.filter(fact => fact.kind === "player_text" && fact.stream === "steam_reviews");
    if (!facts.length) return [];
    const cited = new Set(value.report.report_claims.flatMap(claim => claim.fact_ids));
    return [
      { text: "This is a small, selected Steam review sample, not an overall approval rate or a representative player survey." },
      ...(["english", "schinese"] as const).flatMap(language => (["positive", "negative"] as const).map(polarity => {
        const rows = facts.filter(fact => fact.language === language && fact.polarity === polarity);
        const text = language === "english"
          ? polarity === "positive" ? "English positive: {retained} retained, {cited} cited" : "English negative: {retained} retained, {cited} cited"
          : polarity === "positive" ? "Simplified Chinese positive: {retained} retained, {cited} cited" : "Simplified Chinese negative: {retained} retained, {cited} cited";
        return { text, values: { retained: rows.length, cited: rows.filter(fact => cited.has(fact.fact_id)).length } };
      })),
      { text: "Only the first page of each language and rating group is considered: up to 20 reviews received and 4 retained per group. Missing groups do not mean that no players hold that view." },
      { text: "Review language does not establish a player's nationality or market. Selected quotations may omit other retained views." },
    ];
  }
  if (section.section_id === "professional_critic_evaluation" && value.critic_evidence) {
    const p = value.critic_evidence.projection;
    return [
      { text: "Media review sample: {received} received, {excluded} excluded, {retained} retained",
        values: { received: p.returned_review_count, excluded: p.excluded_review_count, retained: p.reviews.length } },
      { text: "The first 10 rows of each score-ordered page are inspected. Up to 5 reviews per score group and 10 outlets are retained; up to 3 excerpts per group are selected." },
      { text: "Higher and lower groups describe score order, not positive and negative sentiment. Media reviews across platforms do not establish player satisfaction or sales." },
      { text: "Average scores use a 100-point scale; recommendations use a percentage. Their denominators are unknown, and the listed review count cannot substitute for them." },
      p.provider_updated_at ? { text: "Source update: {updated}", values: { updated: utcTimeLabel(p.provider_updated_at) } } : { text: "Source update: unknown" },
    ];
  }
  return [];
}
