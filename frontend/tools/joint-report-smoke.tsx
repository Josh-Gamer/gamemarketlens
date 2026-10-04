// Local UI acceptance only: real App and semantic guards, injected synthetic IO.
// The root/child JSON files are exact originals from the exclusive PG acceptance.
import { useSyncExternalStore } from "react";
import { createRoot } from "react-dom/client";
import App from "../src/App";
import { AccountSession } from "../src/accountSession";
import { AccountSessionProvider } from "../src/AccountSessionBoundary";
import { AppearanceProvider } from "../src/appearance/Appearance";
import { BffTransport, requireCurrent, type ArtifactBinding, type BffOperation, type BffReply, type RequestPermit } from "../src/bffTransport";
import type { BffEnvelope, BffReportDetail, Guard } from "../src/bffWire";
import { jointDetail, jointFixture, jointRun } from "../src/test/jointFixture";
import { JOINT_OPERATION } from "../src/jointReport";
import rootRaw from "../src/test/joint-root.json?raw";
import guidanceRaw from "../src/test/joint-guidance.json?raw";
import childRaw from "../src/test/joint-child.json?raw";
import completeRaw from "../src/test/joint-complete.json?raw";
import limitedRaw from "../src/test/joint-limited.json?raw";
import c17RootRaw from "../src/test/c17-root.json?raw";
import c17SupplementRaw from "../src/test/c17-supplement.json?raw";
import "../src/styles/game-market-lens.css";
import "../src/styles/workspaces.css";
import "../src/styles/interface-language.css";
import "../src/styles/appearance.css";

const raw = { root: rootRaw, partial: childRaw, child: childRaw, complete: completeRaw, limited: limitedRaw,
  c17: c17RootRaw, supplement: c17SupplementRaw, guidance: guidanceRaw };
const originals = new Map<string, Record<"json" | "markdown", Uint8Array>>();
const details = new Map<string, BffReportDetail>();
const saved = new Map<string, BffReportDetail>();
const logs: string[] = [];
const listeners = new Set<() => void>();
const notify = () => listeners.forEach((listener) => listener());
window.addEventListener("message", event => {
  if (event.source === window && event.origin === window.location.origin &&
      event.data?.type === "gmi.steam-page-handoff.received.v1") {
    logs.push("received-ACK"); notify();
  }
});
const sha = async (bytes: Uint8Array) => Array.from(new Uint8Array(
  await crypto.subtle.digest("SHA-256", Uint8Array.from(bytes).buffer)
), (b) => b.toString(16).padStart(2, "0")).join("");
let scenario: "root" | "partial" | "complete" | "limited" | "insufficient" | "c17" | "bridge" | "guidance" = "root";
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
    const selected = details.get(scenario === "insufficient" ? "partial" : scenario === "bridge" ? "c17" : scenario)!;
    const report = jointFixture(selected.json_export);
    const handoff = (options.body as { steam_supplement?: { handoff: Record<string, unknown> } })?.steam_supplement?.handoff;
    let data: unknown = null;
    if (operation === "session") data = session();
    else if (operation === "capabilities") data = { public_signup: "disabled" };
    else if (operation === "reports") data = { reports: [...saved.values()].map((d) => d.summary)
      .sort((a, b) => b.saved_at.localeCompare(a.saved_at) || a.report_id.localeCompare(b.report_id)),
      active_count: saved.size, next_cursor: null, retention: { policy: "per_user_five_explicit_delete", retention_limit: 5, secure_erase_guaranteed: false } };
    else if (operation === "search") data = { operation: "joint_game_identity_manifest",
      selection: { igdb_id: 1950, selected_title: scenario === "bridge" ? "Synthetic Quest" : report.report.research_object.title, research_object_revision: 1 },
      requested_streams: report.descriptor.scope.requested_streams, verified_at: new Date(issued).toISOString(),
      expires_at: new Date(issued + 86400000).toISOString(), fresh_source_requests: 0, report_generated: false,
      steam_candidate: { title: scenario === "bridge" ? "Synthetic Quest" : report.report.research_object.title,
        source_url: "https://www.igdb.com/games/clockwork-orchard",
        binding: { ...report.descriptor.scope.bindings.find(b => b.stream === "steam_store"),
          ...(scenario === "bridge" ? { provider_id: "1145360" } : {}) } } };
    else if (operation === "detail") data = saved.get(options.id!);
    else if (operation === "createIntent") {
      intentParent = saved.get(options.id!);
      if (intentParent) data = { operation: "research_report_regeneration_intent_create",
        regeneration_intent_id: "A".repeat(43), parent_report_id: options.id,
        generation_operation: JOINT_OPERATION, report_family: "joint_game_evidence", execution_kind: "direct",
        expires_at: new Date(Date.now() + 60000).toISOString(),
        research_object: { research_object_id: intentParent.summary.research_object_id,
          title: intentParent.summary.research_object_title } };
    } else if (operation === "available" && handoff?.handoff_stage === "begin") {
      data = { operation: "joint_steam_supplement_pairing", pairing_id: "A".repeat(22),
        pairing_token: "T".repeat(43), bridge_nonce: "B".repeat(22),
        capture_protocol: "steam_store_browser_parser_capsule_v1",
        expires_at: new Date(Math.min(Date.now() + 600000, issued + 300000)).toISOString(), research_object: handoff };
    } else if (operation === "available" && handoff?.handoff_stage === "cancel") {
      data = { operation: "joint_steam_supplement_cancelled", cancelled: true };
    } else if (operation === "available" || operation === "runIntent") {
      if (scenario === "insufficient") data = { status: "insufficient_evidence", operation: JOINT_OPERATION,
        provider_call_count: 0, outcomes: report.outcomes.map((o) => ({ ...o, disposition: "missing",
          coverage: null, reason: "no_data", retained_count: 0 })) };
      else {
        const detail = structuredClone(handoff?.handoff_stage === "submit" ? details.get("supplement")! :
          operation === "runIntent" ? details.get("child")! : selected);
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
      <option value="guidance">Saved evidence guidance, six streams</option>
      <option value="complete">Complete, IGDB and offers</option>
      <option value="limited">Limited, offers only</option><option value="insufficient">Insufficient evidence</option>
      <option value="c17">C17 original and supplemented report</option>
      <option value="bridge">Extension receipt only, synthetic AppID 1145360</option></select></label>
    <button onClick={() => {
      if (scenario !== "c17") return;
      const marker = document.getElementById("gmi-steam-page-handoff-marker");
      if (!marker) return;
      window.postMessage({ type: "gmi.steam-page-handoff.capture.v1",
        handoff_protocol: "gmi_steam_page_handoff_v1", capture_protocol: "steam_store_browser_parser_capsule_v1",
        pairing_id: marker.dataset.pairingId, bridge_nonce: marker.dataset.bridgeNonce,
        steam_app_id: Number(marker.dataset.steamAppId), research_object_revision: 1,
        page_url: "https://store.steampowered.com/app/123456/",
        page_html: '<html lang="en"><head></head><body>Synthetic UI receipt only</body></html>' }, window.location.origin);
    }}>Inject synthetic C17 page receipt (UI only)</button>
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
  createRoot(document.getElementById("root")!).render(<AppearanceProvider>
    <AccountSessionProvider account={account}><App /></AccountSessionProvider>
  </AppearanceProvider>);
}
void main();
