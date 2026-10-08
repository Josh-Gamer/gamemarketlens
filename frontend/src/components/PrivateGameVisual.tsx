import { useCallback, useEffect, useRef, useState, useSyncExternalStore } from "react";
import { useAccountSession } from "../AccountSessionBoundary";
import { requireCurrent } from "../bffTransport";
import { TRANSPORT_MESSAGES } from "../transportDiagnostics";
import { RequestReference } from "./RequestReference";
import { canRequestPresentation, notePresentationAttempt, presentationOutcome } from "../presentationAttempts";
import { GameVisual } from "./GameVisual";
import { ActivityIndicator } from "./ActivityStatus";
import { acquirePresentationTurn } from "../presentationScheduling";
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
  const [unavailable, setUnavailable] = useState(false);
  const expiry = useRef<ReturnType<typeof setTimeout> | null>(null);
  const [note, setNote] = useState("");
  const [requestId, setRequestId] = useState<string>();
  const pending = useRef<AbortController | null>(null);
  const objectUrl = useRef<string | null>(null);
  useEffect(() => {
    const clear = () => {
      pending.current?.abort(); pending.current = null;
      if (expiry.current) clearTimeout(expiry.current);
      expiry.current = null; setUnavailable(false);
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
    pending.current = controller; setBusy(true); setUnavailable(false); setNote(""); setRequestId(undefined);
    let release: (() => void) | undefined;
    let dispatched = false;
    try {
      release = await acquirePresentationTurn(account, controller.signal, compact ? "thumbnail" : "hero", reportId);
      const permit = account.lease();
      requireCurrent(permit, controller.signal);
      if (account.snapshot().epoch !== epoch || pending.current !== controller) return;
      // An unsent queue item is not an unknown server attempt.
      notePresentationAttempt(account, attemptKey, "pending");
      dispatched = true;
      const result = await account.transport.presentation(reportId, permit, controller.signal, compact ? "thumbnail" : "hero");
      requireCurrent(permit, controller.signal);
      if (pending.current !== controller) return;
      if (!result.ok) {
        const absent = result.failure.status === 404 && result.failure.code === "report_not_found";
        notePresentationAttempt(account, attemptKey, absent ? "unavailable" : "failed");
        setUnavailable(absent);
        setRequestId(result.failure.diagnostic?.requestId);
        setNote(absent ? "No permitted artwork is available. The complete report remains readable."
          : TRANSPORT_MESSAGES[result.failure.code] ?? "Artwork availability could not be confirmed. You can retry manually.");
        return;
      }
      const { bytes, kind, synthetic, expiresMonotonic } = result.data;
      if (expiresMonotonic <= performance.now()) {
        notePresentationAttempt(account, attemptKey, "failed");
        setNote("This image display has expired. You can check whether artwork is still available.");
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
          setNote("This image display has expired. You can check whether artwork is still available.");
        }
      }, Math.max(0, expiresMonotonic - performance.now()));
    } catch {
      // Never recreate private attempt state after a hard account invalidation.
      if (dispatched && !controller.signal.aborted && account.snapshot().epoch === epoch &&
          account.snapshot().status === "authenticated")
        notePresentationAttempt(account, attemptKey, "failed");
      if (!controller.signal.aborted && pending.current === controller) setNote("Artwork availability could not be confirmed. You can retry manually.");
    } finally {
      if (pending.current === controller) { pending.current = null; setBusy(false); }
      release?.();
    }
  }, [account, reportId, enabled, compact, attemptKey]);
  useEffect(() => {
    let current = true;
    // The microtask lets StrictMode dispose its probe before any network side effect.
    void Promise.resolve().then(() => {
      if (!current || !enabled || !account || !reportId || !attemptKey || pending.current ||
          objectUrl.current || account.snapshot().status !== "authenticated") return;
      if (canRequestPresentation(account, attemptKey)) void load();
      else {
        const absent = presentationOutcome(account, attemptKey) === "unavailable";
        setUnavailable(absent);
        setNote(absent ? "No permitted artwork is available. The complete report remains readable."
          : "Artwork availability could not be confirmed. You can retry manually.");
      }
    });
    return () => { current = false; };
  }, [account, reportId, attemptKey, enabled, load, session?.status, session?.epoch]);
  return <div className={compact ? "gml-private-visual gml-private-visual-compact" : "gml-private-visual"} aria-busy={busy || undefined}>
    <UiElement as={GameVisual} textProps={["credit"]} title={title} compact={compact} thumbnail={compact} src={enabled ? resource?.url : undefined} kind={resource?.kind} synthetic={resource?.synthetic} credit="IGDB presentation image · research coverage unchanged" />
    {!compact && account && reportId && !resource && !unavailable && <Button variant="ghost" size="small" disabled={!enabled || busy} focusableWhenDisabled={enabled && busy} onClick={() => void load()}>{busy ? <><ActivityIndicator /><UiText text={"Loading permitted artwork…"} /></> : <UiText text="Check artwork availability" />}</Button>}
    {!compact && note && <p role="status"><UiText text={note} /><RequestReference id={requestId} /></p>}
  </div>;
}
