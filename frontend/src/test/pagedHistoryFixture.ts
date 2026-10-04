import type { BffReportDetail, BffReportList, BffReportRetention } from "../bffWire";
import { AUTOMATIC_REPORT_OPERATION_FAMILY, publishedAutomaticReportInner } from "../automaticReportHistory";
import { createSelectedIgdbResearchReportRunData } from "./automaticResearchReportFixture";

export const ordinaryRetention: BffReportRetention = {
  policy: "per_user_five_explicit_delete", retention_limit: 5, secure_erase_guaranteed: false
};
export const testRetention: BffReportRetention = {
  policy: "designated_test_account_explicit_delete", retention_limit: null, secure_erase_guaranteed: false
};
export const pageTime = "2026-09-11T00:00:00.000001+00:00";
export function reportCursor(id: string): string {
  return btoa("1|" + pageTime + "|" + id).replaceAll("+", "-").replaceAll("/", "_").replace(/=+$/, "");
}
export function pagedDetail(index: number): BffReportDetail {
  const result = createSelectedIgdbResearchReportRunData(), inner = publishedAutomaticReportInner(result.json_export);
  const id = "report-" + index.toString(16).padStart(12, "0");
  result.run_metadata.report_id = id; inner.report_id = id;
  inner.research_object.title = "Synthetic report " + index;
  return {
    summary: { report_id: id, operation: result.operation, report_family: AUTOMATIC_REPORT_OPERATION_FAMILY[result.operation],
      saved_at: pageTime, generated_at: inner.generated_at, root_report_id: id, parent_report_id: null,
      generation_number: 0, research_object_id: inner.research_object.research_object_id, research_object_title: inner.research_object.title },
    metadata_version: 2, lineage_version: 2, refinement_kind: "initial", refinement_note: null, parent_snapshot: null,
    markdown: result.rendered_markdown, json_export: result.json_export, artifacts: {
      markdown: { byte_count: new TextEncoder().encode(result.rendered_markdown).length, sha256: "a".repeat(64),
        download_path: "/api/v1/reports/" + id + "/artifacts/markdown" },
      json: { byte_count: 123, sha256: "b".repeat(64), download_path: "/api/v1/reports/" + id + "/artifacts/json" }
    }
  };
}
export function historyPage(details: BffReportDetail[], start = 0, retention = testRetention): BffReportList {
  const reports = details.slice(start, start + 5).map(item => item.summary);
  return { reports, active_count: details.length, retention,
    next_cursor: details.length > start + 5 ? reportCursor(reports[4].report_id) : null };
}
