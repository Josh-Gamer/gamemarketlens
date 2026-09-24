// Local UI acceptance only: real App and semantic guards, injected synthetic IO.
// The root/child JSON files are exact originals from the exclusive PG acceptance.
import { useSyncExternalStore } from "react";
import { createRoot } from "react-dom/client";
import App from "../src/App";
import { AccountSession } from "../src/accountSession";
import { AccountSessionProvider } from "../src/AccountSessionBoundary";
import { AppThemeProvider } from "../src/theme/AppThemeProvider";
import { BffTransport, requireCurrent, type ArtifactBinding, type BffOperation, type BffReply, type RequestPermit } from "../src/bffTransport";
import type { BffEnvelope, BffReportDetail, Guard } from "../src/bffWire";
import { jointDetail, jointFixture, jointRun } from "../src/test/jointFixture";
import { JOINT_OPERATION } from "../src/jointReport";
import rootRaw from "../src/test/joint-root.json?raw";
import childRaw from "../src/test/joint-child.json?raw";
import completeRaw from "../src/test/joint-complete.json?raw";
import limitedRaw from "../src/test/joint-limited.json?raw";
import "../src/styles/tokens.css";
import "../src/styles/global.css";
import "../src/styles.css";

const raw = { root: rootRaw, partial: childRaw, child: childRaw, complete: completeRaw, limited: limitedRaw };
const originals = new Map<string, Record<"json" | "markdown", Uint8Array>>();
const details = new Map<string, BffReportDetail>();
const saved = new Map<string, BffReportDetail>();
const logs: string[] = [];
const listeners = new Set<() => void>();
const notify = () => listeners.forEach((listener) => listener());
const sha = async (bytes: Uint8Array) => Array.from(new Uint8Array(
  await crypto.subtle.digest("SHA-256", Uint8Array.from(bytes).buffer)
), (b) => b.toString(16).padStart(2, "0")).join("");
let scenario: "root" | "partial" | "complete" | "limited" | "insufficient" = "root";
let failure: 401 | 503 | null = null;
let issued = Date.now();
let intentParent: BffReportDetail | undefined;
const session = () => ({ authenticated: true, csrf_token: "c1.test." + "a".repeat(43), session: {
  session_id: "00000000-0000-4000-8000-000000000001",
  created_at: new Date(issued).toISOString(), last_seen_at: new Date(issued).toISOString(),
  idle_expires_at: new Date(issued + 300000).toISOString(), absolute_expires_at: new Date(issued + 300000).toISOString()
} });
class FixtureTransport extends BffTransport {
  override async request<T>(operation: BffOperation, guard: Guard<BffEnvelope<T>>, permit: RequestPermit,
    options: { id?: string; body?: unknown; signal?: AbortSignal } = {}): Promise<BffReply<T>> {
    requireCurrent(permit, options.signal); logs.push(operation); notify();
    if (failure || Date.now() >= issued + 300000) return { ok: false, failure: {
      code: failure === 503 ? "service_unavailable" : "authentication_required",
      status: failure ?? 401, outcomeUncertain: false
    } };
    const selected = details.get(scenario === "insufficient" ? "partial" : scenario)!;
    const report = jointFixture(selected.json_export);
    let data: unknown = null;
    if (operation === "session") data = session();
    else if (operation === "capabilities") data = { public_signup: "disabled" };
    else if (operation === "reports") data = { reports: [...saved.values()].map((d) => d.summary)
      .sort((a, b) => b.saved_at.localeCompare(a.saved_at) || a.report_id.localeCompare(b.report_id)),
      retention: { policy: "per_user_five_explicit_delete", retention_limit: 5, secure_erase_guaranteed: false } };
    else if (operation === "search") data = { operation: "joint_game_identity_manifest",
      selection: { igdb_id: 1950, selected_title: report.report.research_object.title, research_object_revision: 1 },
      requested_streams: report.descriptor.scope.requested_streams, verified_at: new Date(issued).toISOString(),
      expires_at: new Date(issued + 86400000).toISOString(), fresh_source_requests: 0, report_generated: false };
    else if (operation === "detail") data = saved.get(options.id!);
    else if (operation === "createIntent") {
      intentParent = saved.get(options.id!);
      if (intentParent) data = { operation: "research_report_regeneration_intent_create",
        regeneration_intent_id: "A".repeat(43), parent_report_id: options.id,
        generation_operation: JOINT_OPERATION, report_family: "joint_game_evidence", execution_kind: "direct",
        expires_at: new Date(Date.now() + 60000).toISOString(),
        research_object: { research_object_id: intentParent.summary.research_object_id,
          title: intentParent.summary.research_object_title } };
    } else if (operation === "available" || operation === "runIntent") {
      if (scenario === "insufficient") data = { operation: JOINT_OPERATION, status: "insufficient_evidence",
        provider_call_count: 0, outcomes: report.outcomes.map((o) => ({ ...o, disposition: "missing",
          coverage: null, reason: "no_data", retained_count: 0 })) };
      else {
        const detail = structuredClone(operation === "runIntent" ? details.get("child")! : selected);
        if (operation === "runIntent" && intentParent) {
          const { parent_report_id: ignored, ...parent } = intentParent.summary; void ignored;
          detail.summary = { ...detail.summary, root_report_id: parent.root_report_id,
            parent_report_id: parent.report_id, generation_number: parent.generation_number + 1 };
          detail.parent_snapshot = { ...parent, scope_sha256: "a".repeat(64) };
          detail.refinement_kind = "rerun_same_scope";
        }
        saved.set(detail.summary.report_id, detail);
        data = { result: jointRun(jointFixture(detail.json_export)), history_capture: { status: "saved",
          report_id: detail.summary.report_id, detail_path: "/api/v1/reports/" + detail.summary.report_id } };
      }
    } else if (operation === "deleteReport") {
      saved.delete(options.id!); data = { outcome: "completed", operation: "delete", report_id: options.id };
    }
    const envelope = { data, warnings: [], errors: [] };
    if (!guard(envelope) || envelope.data === null) {
      logs.push("REJECTED:" + operation); notify();
      return { ok: false, failure: { code: "response_unavailable", status: 503, outcomeUncertain: false } };
    }
    return { ok: true, data: envelope.data, warnings: [] };
  }
  override async artifact(binding: ArtifactBinding, permit: RequestPermit, signal?: AbortSignal): Promise<BffReply<Uint8Array>> {
    requireCurrent(permit, signal);
    const bytes = originals.get(binding.reportId)?.[binding.kind];
    if (!bytes || bytes.length !== binding.byteCount || await sha(bytes) !== binding.sha256) {
      throw new Error("Synthetic original integrity mismatch.");
    }
    requireCurrent(permit, signal); logs.push("verified-original:" + binding.kind); notify();
    return { ok: true, data: bytes, warnings: [] };
  }
}
const account = new AccountSession(new FixtureTransport({ kind: "protected", origin: "https://synthetic.example.invalid" }));
function Controls() {
  useSyncExternalStore((listener) => { listeners.add(listener); return () => listeners.delete(listener); },
    () => logs.join(",") + scenario + failure);
  return <section aria-label="Synthetic acceptance controls">
    <h2>Joint report local synthetic acceptance</h2>
    <p>Actual React App, history, report, account and semantic guards. Injected transport; no TLS, Auth0 or new source/model request.
      Root/child originals came from the separate exclusive-PG acceptance.</p>
    <label>Next generated report <select value={scenario} onChange={(event) => {
      scenario = event.target.value as typeof scenario; notify();
    }}><option value="root">Complete, six acquired streams</option><option value="partial">Partial, Wikidata unavailable</option>
      <option value="complete">Complete, IGDB and offers</option>
      <option value="limited">Limited, offers only</option><option value="insufficient">Insufficient evidence</option></select></label>
    <button onClick={() => { failure = 503; notify(); void account.check(); }}>Observe synthetic 503</button>
    <button onClick={() => { failure = 401; notify(); void account.check(); }}>Observe synthetic 401</button>
    <button onClick={() => { failure = null; issued = Date.now(); notify(); void account.check(); }}>Explicit synthetic fresh session</button>
    <output aria-label="Synthetic request log">{logs.join(", ")}</output>
  </section>;
}
async function main() {
  for (const [name, text] of Object.entries(raw)) {
    const value = jointFixture(JSON.parse(text)), detail = jointDetail(value);
    const bytes = { json: new TextEncoder().encode(text), markdown: new TextEncoder().encode(value.markdown) };
    for (const kind of ["json", "markdown"] as const) {
      detail.artifacts[kind].byte_count = bytes[kind].length;
      detail.artifacts[kind].sha256 = await sha(bytes[kind]);
    }
    originals.set(value.report.report_id, bytes); details.set(name, detail);
  }
  createRoot(document.getElementById("fixture")!).render(<Controls />);
  createRoot(document.getElementById("root")!).render(<AppThemeProvider>
    <AccountSessionProvider account={account}><App /></AccountSessionProvider>
  </AppThemeProvider>);
}
void main();
