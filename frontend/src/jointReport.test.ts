import { describe, expect, it } from "vitest";
import { isJointReport, isJointRun, JOINT_OPERATION, JOINT_SECTIONS, type JointReportExport } from "./jointReport";
import { bffReportDetailGuard, type BffReportDetail } from "./bffWire";
import { isPublishedAutomaticReportJson } from "./automaticResearchReport";
import { jointSchema } from "./jointSchema";
import root from "./test/joint-root.json";
import child from "./test/joint-child.json";

import { jointDetail, jointFixture, jointRun } from "./test/jointFixture";
describe("closed fourteen-section joint publication", () => {
  it.each([root, child])("accepts actual full and partial saved originals %#", (value) => {
    expect(jointSchema(value)).toBe(true);
    expect(isJointReport(value)).toBe(true);
    const decoded = jointFixture(value), result = jointRun(decoded), saved = jointDetail(decoded);
    expect(decoded.report.sections.map((s) => s.section_id)).toEqual(JOINT_SECTIONS);
    expect(isJointRun(result)).toBe(true);
    expect(bffReportDetailGuard(saved.summary.report_id)(saved)).toBe(true);
    expect(isPublishedAutomaticReportJson(decoded, "bff")).toBe(false);
    expect(isJointRun({ ...result, run_metadata: { ...result.run_metadata, provider_call_count: 1 } })).toBe(false);
    expect(bffReportDetailGuard(saved.summary.report_id)({ ...saved, metadata_version: 1 })).toBe(false);
  });
  it.each([
    "english_schinese_positive_negative_first20_keep4_v1",
    "english_schinese_positive_negative_first20_keep4_web_api_v1",
  ])("reads the explicitly bound review protocol %s", (protocol) => {
    const value = structuredClone(root);
    value.descriptor.scope.review_strata = protocol;
    if (protocol.endsWith("_web_api_v1")) {
      const app = value.descriptor.scope.bindings.find(b => b.stream === "steam_reviews")!;
      for (const source of value.report.source_records.filter(s => s.stream === "steam_reviews")) {
        source.canonical_url = `https://api.steampowered.com/IUserReviewsService/GetAppReviews/v1/?appid=${app.provider_id}`;
      }
    }
    expect(jointSchema(value)).toBe(true);
    expect(isJointReport(value)).toBe(true);
    expect(isJointReport(JSON.parse(JSON.stringify(value)))).toBe(true);
    value.descriptor.scope.review_strata = "unbounded_or_unknown";
    expect(jointSchema(value)).toBe(false);
    expect(isJointReport(value)).toBe(false);
  });
  it("retains verified Steam aliases while rejecting unrelated alias authority", () => {
    const value = structuredClone(root);
    const steam = value.descriptor.scope.bindings.find(b => b.stream === "steam_store")!;
    Object.assign(steam, { verified_title_aliases: ["CLOCKWORK ORCHARD Δ"] });
    expect(isJointReport(value)).toBe(true);
    steam.method = "author_confirmed_candidate";
    expect(isJointReport(value)).toBe(false);
    const foreign = structuredClone(root);
    Object.assign(foreign.descriptor.scope.bindings[0], { verified_title_aliases: ["Other"] });
    expect(isJointReport(foreign)).toBe(false);
  });
  it.each([[""], ["x".repeat(181)], Array(13).fill("Alias"), ["bad\nname"]])(
    "rejects invalid alias bounds %#", (...aliases) => {
      const value = structuredClone(root);
      Object.assign(value.descriptor.scope.bindings.find(b => b.stream === "steam_store")!,
        { verified_title_aliases: aliases });
      expect(isJointReport(value)).toBe(false);
    }
  );
  it.each(["", "x".repeat(201), 42, { title: "Invented" }])(
    "rejects malformed optional source titles %#", (title) => {
      const value = structuredClone(root);
      Object.assign(value.descriptor.scope.bindings[0], { selected_title: title });
      expect(jointSchema(value)).toBe(false);
    }
  );
  it.each([
    ["unknown outer field", (v: any) => { v.owner = "invented"; }],
    ["unknown nested field", (v: any) => { v.report.sections[0].extra = true; }],
    ["wrong family", (v: any) => { v.family = "igdb_game"; }],
    ["legacy section count", (v: any) => { v.report.sections.pop(); }],
    ["section order", (v: any) => { v.report.sections.reverse(); }],
    ["missing fact reference", (v: any) => { v.report.report_claims[0].fact_ids = ["fact-missing"]; }],
    ["invented observation", (v: any) => { v.report.report_claims[0].statement = "Invented sales success"; }],
    ["altered scope", (v: any) => { v.descriptor.scope.research_object.title = "Other game"; }],
    ["invalid permissions", (v: any) => { v.descriptor.scope.use_versions[0].storage = false; }],
    ["unknown dispatch count", (v: any) => { v.outcomes[0].observed_response_count = 99; }],
    ["fake complete coverage", (v: any) => { v.coverage = "limited"; }],
    ["altered price original", (v: any) => { v.pricing.offers[0].price.amount = "0.01"; }],
    ["unselected corrupted critic row", (v: any) => {
      v.report.structured_facts.find((f: any) => f.kind === "critic_entry").statement = "{}";
    }],
    ["unsafe source URL", (v: any) => { v.report.source_records[0].canonical_url = "javascript:alert(1)"; }]
  ])("rejects %s", (_name, mutate) => {
    const value = structuredClone(root);
    (mutate as (v: unknown) => void)(value);
    expect(isJointReport(value)).toBe(false);
  });
});
