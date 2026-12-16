import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { useLocation, useNavigate } from "react-router";
import { libraryVisitState } from "./libraryNavigation";
import type { JointReportExport } from "./jointReport";
import type { createReportLanguageStore } from "./reportLanguageStore";
import { languageFromSearch, languageQuery } from "./reportLanguageSelection";

/** Keep saved-report deep links on a finite language/revision without browser storage. */
export function ReportLanguageRoute({ original, store, enabled }: {
  original: JointReportExport; store: ReturnType<typeof createReportLanguageStore>; enabled: boolean;
}) {
  const location = useLocation(), navigate = useNavigate();
  const snapshot = useSyncExternalStore(store.subscribe, store.snapshot);
  const handled = useRef<string | null>(null), restoring = useRef(false);
  const [settled, setSettled] = useState(0);
  const path = "/reports/" + original.report.report_id;
  const key = location.pathname + location.search;
  useEffect(() => {
    if (!enabled || location.pathname !== path || handled.current === key) return;
    handled.current = key;
    const selection = languageFromSearch(location.search);
    if (!selection) { restoring.current = false; return; }
    let active = true;
    restoring.current = true;
    store.select(original, selection.language, selection.revision);
    const matches = () => {
      const entry = store.get(original, selection.language);
      return !!entry?.data && !entry.busy &&
        (!selection.revision || entry.data.selected_revision === selection.revision);
    };
    void (async () => {
      if (!matches()) {
        await store.read(original, selection);
        // Navigation can arrive while an earlier read of this language is pending.
        if (active && !matches() && !store.get(original, selection.language)?.failure) {
          await store.read(original, selection);
        }
      }
      if (active) { restoring.current = false; setSettled(value => value + 1); }
    })();
    return () => {
      active = false;
      if (restoring.current) { restoring.current = false; handled.current = null; }
    };
  }, [enabled, key, location.pathname, location.search, original, path, store]);
  useEffect(() => {
    if (!enabled || location.pathname !== path || restoring.current) return;
    const entry = store.get(original), data = entry?.data;
    if (!data || entry.busy || entry.failure) return;
    const search = languageQuery({ language: store.language(original),
      ...(data.selected_revision ? { revision: data.selected_revision } : {}) });
    if (search === location.search) return;
    handled.current = path + search;
    void navigate({ pathname: path, search, hash: location.hash }, {
      replace: true, state: libraryVisitState(location.state)
    });
  }, [enabled, location.pathname, location.search, location.hash, location.state, navigate, original, path, settled, snapshot, store]);
  return null;
}
