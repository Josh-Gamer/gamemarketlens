import { useCallback, useEffect, useRef, useState, useSyncExternalStore } from "react";
import { useAccountSession } from "../AccountSessionBoundary";
import { requireCurrent } from "../bffTransport";
import { TRANSPORT_MESSAGES } from "../transportDiagnostics";
import { RequestReference } from "./RequestReference";
import { canRequestPresentation, notePresentationAttempt } from "../presentationAttempts";
import { GameVisual } from "./GameVisual";
import Button from "./ui/button";
import { UiText, UiElement } from "../i18n/InterfaceLanguage";

type ImageResource = { url: string; kind: "artwork" | "cover" | "screenshot"; synthetic: boolean };
const noSession = () => null;
const noSubscription = () => () => undefined;
/** Bytes enter only through the bounded authenticated transport; never an arbitrary URL. */
export function PrivateGameVisual({ title, reportId, enabled, compact = false }: { title: string; reportId?: string; enabled: boolean; compact?: boolean }) {
  const account = useAccountSession();
  const attemptKey = compact ? `thumbnail:${reportId}` : reportId;
  const session = useSyncExternalStore(account?.subscribe ?? noSubscription, account?.snapshot ?? noSession);
  const [resource, setResource] = useState<ImageResource | null>(null);
  const [busy, setBusy] = useState(false);
  const [attempted, setAttempted] = useState(false);
  const expiry = useRef<ReturnType<typeof setTimeout> | null>(null);
  const [note, setNote] = useState("");
  const [requestId, setRequestId] = useState<string>();
  const pending = useRef<AbortController | null>(null);
  const objectUrl = useRef<string | null>(null);
  useEffect(() => {
    const clear = () => {
      pending.current?.abort(); pending.current = null;
      if (expiry.current) clearTimeout(expiry.current);
      expiry.current = null; setAttempted(false);
      if (objectUrl.current) URL.revokeObjectURL(objectUrl.current);
      objectUrl.current = null; setResource(null); setBusy(false); setNote(""); setRequestId(undefined);
    };
    const unregister = account?.cleanupOnInvalidation(clear);
    if (!enabled) clear();
    return () => { clear(); unregister?.(); };
  }, [account, reportId, enabled, compact, session?.epoch]);
  const load = useCallback(async () => {
    if (!account || !reportId || !attemptKey || !enabled || pending.current || objectUrl.current) return;
    const controller = new AbortController();
    const epoch = account.snapshot().epoch;
    pending.current = controller; setBusy(true); setAttempted(true); setNote(""); setRequestId(undefined);
    notePresentationAttempt(account, attemptKey, "pending");
    try {
      const permit = account.lease();
      const result = await account.transport.presentation(reportId, permit, controller.signal, compact ? "thumbnail" : "hero");
      requireCurrent(permit, controller.signal);
      if (pending.current !== controller) return;
      if (!result.ok) {
        notePresentationAttempt(account, attemptKey, "failed");
        setRequestId(result.failure.diagnostic?.requestId);
        setNote(TRANSPORT_MESSAGES[result.failure.code] ?? (result.failure.status === null || result.failure.status >= 500
          ? "Artwork availability could not be confirmed. You can retry manually."
          : "No permitted artwork is available. You can request permission again."));
        return;
      }
      const { bytes, kind, synthetic, expiresMonotonic } = result.data;
      if (expiresMonotonic <= performance.now()) {
        notePresentationAttempt(account, attemptKey, "failed");
        setNote("Artwork permission has expired. You can request permission again.");
        return;
      }
      const url = URL.createObjectURL(new Blob([Uint8Array.from(bytes).buffer], { type: "image/jpeg" }));
      objectUrl.current = url;
      notePresentationAttempt(account, attemptKey, "ready");
      setResource({ url, kind, synthetic });
      expiry.current = setTimeout(() => {
        if (objectUrl.current === url) {
          URL.revokeObjectURL(url); objectUrl.current = null; setResource(null);
          notePresentationAttempt(account, attemptKey, "failed");
          setNote("Artwork permission has expired. You can request permission again.");
        }
      }, Math.max(0, expiresMonotonic - performance.now()));
    } catch {
      // Never recreate private attempt state after a hard account invalidation.
      if (!controller.signal.aborted && account.snapshot().epoch === epoch &&
          account.snapshot().status === "authenticated")
        notePresentationAttempt(account, attemptKey, "failed");
      if (!controller.signal.aborted && pending.current === controller) setNote("Artwork availability could not be confirmed. You can retry manually.");
    } finally {
      if (pending.current === controller) { pending.current = null; setBusy(false); }
    }
  }, [account, reportId, enabled, compact, attemptKey]);
  useEffect(() => {
    let current = true;
    // The microtask lets StrictMode dispose its probe before any network side effect.
    void Promise.resolve().then(() => {
      if (!current || !enabled || !account || !reportId || !attemptKey || pending.current ||
          objectUrl.current || account.snapshot().status !== "authenticated") return;
      if (canRequestPresentation(account, attemptKey)) void load();
      else { setAttempted(true); setNote("Artwork availability could not be confirmed. You can retry manually."); }
    });
    return () => { current = false; };
  }, [account, reportId, attemptKey, enabled, load, session?.status, session?.epoch]);
  return <div className={compact ? "gml-private-visual gml-private-visual-compact" : "gml-private-visual"} aria-busy={busy || undefined}>
    <UiElement as={GameVisual} textProps={["credit"]} title={title} compact={compact} thumbnail={compact} src={enabled ? resource?.url : undefined} kind={resource?.kind} synthetic={resource?.synthetic} credit="IGDB presentation image · research coverage unchanged" />
    {!compact && account && reportId && !resource && <Button variant="ghost" size="small" disabled={!enabled || busy} onClick={() => void load()}>{busy ? <UiText text={"Loading permitted artwork…"} /> : <UiText text={attempted ? "Retry artwork permission" : "Request artwork permission"} />}</Button>}
    {!compact && note && <p role="status"><UiText text={note} /><RequestReference id={requestId} /></p>}
  </div>;
}
