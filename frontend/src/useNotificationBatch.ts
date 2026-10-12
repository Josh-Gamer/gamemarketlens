import { useEffect, useRef, useState } from "react";
import type { AccountSession } from "./accountSession";
import type { BffFailure } from "./bffTransport";
import { administrationRequest } from "./administrationRequests";
import { batchApplyEnvelope, batchStatusEnvelope, type NotificationBatchRequest,
  type NotificationBatchStatus } from "./administrationNotificationBatchWire";
import type { ObservedNotification } from "./administrationNotificationWire";

type Intent = { selection: NotificationBatchRequest; applyId: string };
type View = { intent: Intent | null; pending: boolean; result: NotificationBatchStatus | null;
  failure: BffFailure | null; uncertain: boolean };
type Retained = { epoch: number; observation: number; view: View };
// Tab memory only, scoped to this verified session observation; no storage or background retry.
const retained = new WeakMap<AccountSession, Retained>();
const empty = (): View => ({ intent: null, pending: false, result: null, failure: null, uncertain: false });
export function useNotificationBatch(account: AccountSession, denied: () => void, applied: () => void) {
  const session = account.snapshot();
  const existing = retained.get(account);
  const [view, setView] = useState<View>(() => existing?.epoch === session.epoch &&
    existing.observation === session.observation ? { ...existing.view, pending: false } : empty());
  const state = useRef(view);
  const pending = useRef<AbortController | null>(null);
  const completed = useRef<string | null>(null);
  function publish(next: View) {
    state.current = next; setView(next);
    retained.set(account, { epoch: session.epoch, observation: session.observation, view: next });
  }
  useEffect(() => () => pending.current?.abort(), []);
  async function run(kind: "prepare" | "status" | "apply", intent: Intent) {
    if (pending.current) return;
    const abort = new AbortController();
    pending.current = abort;
    publish({ ...state.current, intent, pending: true, failure: null,
      uncertain: state.current.uncertain || kind === "apply" });
    try {
      const operation = kind === "prepare" ? "administrationNotificationPrepare"
        : kind === "status" ? "administrationNotificationStatus" : "administrationNotificationApply";
      const body = kind === "prepare" ? intent.selection : kind === "status"
        ? { snapshot_id: intent.selection.request_id }
        : { snapshot_id: intent.selection.request_id, request_id: intent.applyId };
      const reply = await administrationRequest(account, operation, kind === "apply"
        ? batchApplyEnvelope(intent.selection, intent.applyId) : batchStatusEnvelope(intent.selection, intent.applyId),
        { signal: abort.signal, forbidden: denied, body });
      if (abort.signal.aborted) return;
      if (!reply.ok) {
        publish({ ...state.current, pending: false, failure: reply.failure,
          uncertain: state.current.uncertain || reply.failure.outcomeUncertain });
        return;
      }
      publish({ intent, result: reply.data, pending: false, failure: null, uncertain: false });
      if (reply.data.state === "applied" && completed.current !== intent.selection.request_id) {
        completed.current = intent.selection.request_id; applied();
      }
    } catch (error) {
      if (!abort.signal.aborted && !(error instanceof DOMException && error.name === "AbortError"))
        publish({ ...state.current, pending: false, uncertain: true,
          failure: { code: "response_unavailable", status: null, outcomeUncertain: kind !== "status" } });
    } finally { if (pending.current === abort) pending.current = null; }
  }
  function prepare(scope: "page" | "all", items: ObservedNotification[]) {
    if (pending.current || state.current.intent && !["applied", "expired"].includes(state.current.result?.state ?? "")) return;
    const intent = { selection: { request_id: crypto.randomUUID(), scope, items }, applyId: crypto.randomUUID() };
    publish({ ...empty(), intent });
    void run("prepare", intent);
  }
  return { view, prepare,
    locked: view.pending || view.intent !== null && !["applied", "expired"].includes(view.result?.state ?? ""),
    check: () => { if (state.current.intent) void run("status", state.current.intent); },
    retryPrepare: () => { if (state.current.intent && !state.current.result) void run("prepare", state.current.intent); },
    apply: () => { if (state.current.intent && state.current.result?.state === "ready" &&
      !state.current.uncertain && !state.current.failure) void run("apply", state.current.intent); },
    dismiss: () => { if (!pending.current && !state.current.uncertain) publish(empty()); }
  };
}
