import { useEffect, useRef } from "react";
import { useLocation } from "react-router";

/** A PDF link selects a view only after the normal saved-report access gate. */
export function ReportEvidenceRoute({ reportId, enabled, view, select, tabId }: {
  reportId: string; enabled: boolean; view: string;
  select: (view: string) => void; tabId: string;
}) {
  const location = useLocation();
  const handled = useRef<string | null>(null), focusPending = useRef(false);
  const key = location.key;
  useEffect(() => {
    if (!enabled || location.pathname !== "/reports/" + reportId ||
      location.hash !== "#evidence" || handled.current === key) return;
    handled.current = key;
    focusPending.current = true;
    select("evidence");
  }, [enabled, key, location.pathname, location.hash, reportId, select]);
  useEffect(() => {
    if (enabled && view === "evidence" && focusPending.current) {
      const target = document.getElementById(tabId);
      if (target) { target.focus(); target.scrollIntoView({ block: "start" }); focusPending.current = false; }
    }
  }, [enabled, view, tabId]);
  return null;
}
