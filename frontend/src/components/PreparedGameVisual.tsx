import { useCallback, useEffect, useRef, useState, useSyncExternalStore } from "react";
import { useAccountSession } from "../AccountSessionBoundary";
import { ActivityStatus } from "./ActivityStatus";
import { requireCurrent } from "../bffTransport";
import type { JointIdentity } from "../jointReport";
import { selectionId, selectionSource } from "../jointSelection";
import { canRequestPresentation, notePresentationAttempt } from "../presentationAttempts";
import { GameVisual } from "./GameVisual";
import { UiElement, UiText } from "../i18n/InterfaceLanguage";

type Resource = { url: string; kind: "artwork" | "cover" | "screenshot"; synthetic: boolean };
const noSession = () => null;
const noSubscription = () => () => undefined;

/** Prepared identity artwork cannot use a saved report's grant or identifier. */
export function PreparedGameVisual({ identity }: { identity: JointIdentity }) {
  const account = useAccountSession();
  const session = useSyncExternalStore(account?.subscribe ?? noSubscription, account?.snapshot ?? noSession);
  const selection = identity.selection;
  const key = ["preparation", selectionSource(selection), selectionId(selection),
    selection.research_object_revision, identity.verified_at].join(":");
  const enabled = identity.private_access === true && identity.bound_streams?.includes("igdb") === true &&
    !identity.binding_exclusions?.some(item => item.stream === "igdb");
  const [resource, setResource] = useState<Resource | null>(null);
  const [busy, setBusy] = useState(false);
  const [unavailable, setUnavailable] = useState(false);
  const objectUrl = useRef<string | null>(null);
  const pending = useRef<AbortController | null>(null);
  const expiry = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    const clear = () => {
      pending.current?.abort(); pending.current = null;
      if (expiry.current) clearTimeout(expiry.current);
      expiry.current = null;
      if (objectUrl.current) URL.revokeObjectURL(objectUrl.current);
      objectUrl.current = null; setResource(null); setBusy(false); setUnavailable(false);
    };
    const unregister = account?.cleanupOnInvalidation(clear);
    if (!enabled) clear();
    return () => { clear(); unregister?.(); };
  }, [account, key, enabled]);

  const load = useCallback(async () => {
    if (!account || !enabled || pending.current || objectUrl.current) return;
    const controller = new AbortController();
    pending.current = controller; setBusy(true); setUnavailable(false);
    notePresentationAttempt(account, key, "pending");
    try {
      const permit = account.lease();
      const result = await account.transport.preparationPresentation(selection, permit, controller.signal);
      requireCurrent(permit, controller.signal);
      if (pending.current !== controller) return;
      if (!result.ok || result.data.expiresMonotonic <= performance.now()) {
        notePresentationAttempt(account, key, "failed"); setUnavailable(true); return;
      }
      const { bytes, kind, synthetic, expiresMonotonic } = result.data;
      const url = URL.createObjectURL(new Blob([Uint8Array.from(bytes).buffer], { type: "image/jpeg" }));
      objectUrl.current = url; setResource({ url, kind, synthetic });
      notePresentationAttempt(account, key, "ready");
      expiry.current = setTimeout(() => {
        if (objectUrl.current !== url) return;
        URL.revokeObjectURL(url); objectUrl.current = null; setResource(null);
        notePresentationAttempt(account, key, "failed"); setUnavailable(true);
      }, Math.max(0, expiresMonotonic - performance.now()));
    } catch {
      if (!controller.signal.aborted && pending.current === controller) setUnavailable(true);
    } finally {
      if (pending.current === controller) { pending.current = null; setBusy(false); }
    }
  }, [account, enabled, key, selection]);

  useEffect(() => {
    let current = true;
    // StrictMode's probe must finish before the single automatic dispatch.
    void Promise.resolve().then(() => {
      if (!current || !enabled || !account || pending.current || objectUrl.current ||
          account.snapshot().status !== "authenticated") return;
      if (canRequestPresentation(account, key)) void load();
      else setUnavailable(true);
    });
    return () => { current = false; };
  }, [account, enabled, key, load, session?.status, session?.epoch]);

  return <div className="gml-preparation-visual">
    <UiElement as={GameVisual} textProps={["credit"]} title={selection.selected_title}
      src={enabled ? resource?.url : undefined} kind={resource?.kind} synthetic={resource?.synthetic}
      credit="IGDB presentation image · research coverage unchanged" compact />
    {busy && <ActivityStatus compact><UiText text="Loading permitted artwork…" /></ActivityStatus>}
    {unavailable && <p role="status"><UiText text="Artwork is unavailable. You can still generate your report." /></p>}
  </div>;
}
