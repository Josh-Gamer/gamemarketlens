import type { BffReportDetail } from "../bffWire";
import { isJointReport, JOINT_OPERATION, type JointReportExport } from "../jointReport";
import root from "./joint-root.json";

// Actual protected BFF/PG output, using six invented MockTransport sources.
export function jointFixture(value: unknown = root): JointReportExport {
  const copy: unknown = structuredClone(value);
  if (!isJointReport(copy)) throw new Error("Synthetic joint fixture failed public decoding");
  return copy;
}
export function jointRun(value: JointReportExport) {
  const r = value.report, p = r.provider_metadata;
  return { operation: JOINT_OPERATION, rendered_markdown: value.markdown, json_export: value,
    run_metadata: { schema_version: r.schema_version, report_contract_version: r.report_contract_version,
      report_id: r.report_id, generated_at: r.generated_at, provider: p.provider, provider_mode: p.mode,
      extractor_model: p.extractor_model, extractor_prompt_version: p.extractor_prompt_version,
      synthesizer_model: p.synthesizer_model, synthesizer_prompt_version: p.synthesizer_prompt_version,
      provider_call_count: p.provider_call_count } };
}
export function jointDetail(value: JointReportExport): BffReportDetail {
  const r = value.report, id = r.report_id;
  return {
    summary: { report_id: id, operation: JOINT_OPERATION, report_family: "joint_game_evidence",
      saved_at: r.generated_at, generated_at: r.generated_at, root_report_id: id,
      parent_report_id: null, generation_number: 0, research_object_id: r.research_object.research_object_id,
      research_object_title: r.research_object.title },
    metadata_version: 2, lineage_version: 2, refinement_kind: "initial", refinement_note: null,
    parent_snapshot: null, markdown: value.markdown, json_export: value,
    artifacts: {
      markdown: { byte_count: new TextEncoder().encode(value.markdown).length, sha256: "a".repeat(64),
        download_path: "/api/v1/reports/" + id + "/artifacts/markdown" },
      json: { byte_count: new TextEncoder().encode(JSON.stringify(value)).length, sha256: "b".repeat(64),
        download_path: "/api/v1/reports/" + id + "/artifacts/json" }
    }
  };
}
