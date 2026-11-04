import { useCallback, useEffect, useRef, useState } from "react";
import { useReportWorkflow } from "./reportWorkflow";
import { useSavedResultRefresh } from "./useSavedResultRevision";
import type { CommercialData } from "./commercialWire";

export function useSavedCommercial(reportId: string, enabled: boolean, originalSha256?: string) {
  const workflow = useReportWorkflow();
  const [data, setData] = useState<CommercialData | null>(null);
  const [busy, setBusy] = useState(false), [unconfirmed, setUnconfirmed] = useState(false);
  const pending = useRef<AbortController | null>(null);
  const refresh = useCallback(async () => {
    if (!enabled || pending.current || workflow.kind !== "protected" || !workflow.current()) return;
    const controller = new AbortController(); pending.current = controller; setBusy(true);
    try {
      const reply = await workflow.readCommercial(reportId, originalSha256, controller.signal);
      if (pending.current === controller && !controller.signal.aborted && workflow.inFlight()) {
        if (reply.data) { setData(reply.data); setUnconfirmed(false); }
        else setUnconfirmed(true);
      }
    } catch {
      if (pending.current === controller && !controller.signal.aborted && workflow.inFlight()) setUnconfirmed(true);
    } finally {
      if (pending.current === controller) { pending.current = null; setBusy(false); }
    }
  }, [enabled, reportId, originalSha256, workflow]);
  useEffect(() => {
    const clear = () => {
      pending.current?.abort(); pending.current = null;
      setData(null); setBusy(false); setUnconfirmed(false);
    };
    const unregister = workflow.onInvalidation(clear);
    if (enabled && workflow.kind === "protected") void refresh(); else clear();
    return () => { clear(); unregister(); };
  }, [enabled, workflow, refresh]);
  useSavedResultRefresh(reportId, enabled && !busy && workflow.current(), refresh);
  return { data: enabled && workflow.inFlight() && data?.report_id === reportId &&
      (originalSha256 === undefined || data.original_sha256 === originalSha256) ? data : null,
    busy, unconfirmed: enabled && unconfirmed, refresh, canRead: enabled && workflow.current() };
}
