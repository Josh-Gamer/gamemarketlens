import { useCallback, useEffect, useRef, useState, useSyncExternalStore } from "react";
import { useAccountSession } from "../AccountSessionBoundary";
import { requireCurrent } from "../bffTransport";
import { savedImageFailure } from "../savedImageState";
import { RequestReference } from "./RequestReference";
import { canRequestPresentation, notePresentationAttempt, presentationOutcome } from "../presentationAttempts";
import { GameVisual } from "./GameVisual";
import { ActivityIndicator } from "./ActivityStatus";
import { acquirePresentationTurn } from "../presentationScheduling";
import Button from "./ui/button";
import { UiText, UiElement, useUiCopy } from "../i18n/InterfaceLanguage";

type ImageResource = { url: string; kind: "artwork" | "cover" | "screenshot"; synthetic: boolean };
const noSession = () => null;
const noSubscription = () => () => undefined;
/** Bytes enter only through the bounded authenticated transport; never an arbitrary URL. */
export function PrivateGameVisual({ title, reportId, enabled, compact = false, initial = false, version = "", readRevision = 0, takeRecoveredArtwork, section, onRead }: {
  title: string; reportId?: string; enabled: boolean; compact?: boolean; initial?: boolean; version?: string; readRevision?: number;
  takeRecoveredArtwork?: () => boolean; section?: "positioning" | "experience"; onRead?: () => void;
}) {
  const account = useAccountSession();
  const t = useUiCopy();
  const container = useRef<HTMLDivElement>(null);
  const retryControl = useRef<HTMLButtonElement>(null);
  const view = section ?? (compact ? "thumbnail" : "hero");
  const attemptKey = `${view}:${reportId}:${version}`;
  const started = useRef(false);
  const wasEnabled = useRef(enabled);
  const session = useSyncExternalStore(account?.subscribe ?? noSubscription, account?.snapshot ?? noSession);
  const [resource, setResource] = useState<ImageResource | null>(null);
  const [busy, setBusy] = useState(false);
  const [acquiring, setAcquiring] = useState(false);
  const [unavailable, setUnavailable] = useState(false);
  const expiry = useRef<ReturnType<typeof setTimeout> | null>(null);
  const [note, setNote] = useState("");
  const [requestId, setRequestId] = useState<string>();
  const pending = useRef<AbortController | null>(null);
  const objectUrl = useRef<string | null>(null);
  const reset = useRef<() => void>(() => undefined);
  useEffect(() => {
    const clear = () => {
      pending.current?.abort(); pending.current = null;
      if (expiry.current) clearTimeout(expiry.current);
      expiry.current = null; started.current = false; setUnavailable(false);
      if (objectUrl.current) URL.revokeObjectURL(objectUrl.current);
      objectUrl.current = null; setResource(null); setBusy(false); setNote(""); setRequestId(undefined);
    };
    reset.current = clear;
    const unregister = account?.cleanupOnInvalidation(clear);
    return () => { clear(); unregister?.(); };
  }, [account, reportId, compact, section, version, session?.epoch]);
  useEffect(() => {
    if (!enabled && wasEnabled.current && session?.status !== "checking") reset.current();
    wasEnabled.current = enabled;
  }, [enabled, session?.status]);
  useEffect(() => {
    // A successful, user-requested library refresh may recheck a failed image once.
    if (!objectUrl.current) started.current = false;
  }, [readRevision]);
  const load = useCallback(async (first = false) => {
    if (!account || !reportId || !attemptKey || !enabled || pending.current || objectUrl.current) return;
    const controller = new AbortController();
    const epoch = account.snapshot().epoch;
    const returnFocus = !first && document.activeElement === retryControl.current;
    pending.current = controller; setBusy(true); setUnavailable(false); setRequestId(undefined);
    if (first) setNote("");
    let release: (() => void) | undefined;
    try {
      release = await acquirePresentationTurn(account, controller.signal, view, reportId);
      const permit = account.lease();
      requireCurrent(permit, controller.signal);
      if (account.snapshot().epoch !== epoch || pending.current !== controller) return;
      // A recovered new result may use its original first acquisition once.
      // Ordinary saved reads and every remount after dispatch remain saved-only.
      const acquire = !section && first && canRequestPresentation(account, attemptKey) &&
        presentationOutcome(account, attemptKey) === undefined &&
        (initial || !compact && takeRecoveredArtwork?.() === true);
      setAcquiring(acquire);
      if (acquire) notePresentationAttempt(account, attemptKey, "pending");
      const result = await account.transport.presentation(reportId, permit, controller.signal,
        view, acquire ? "initial" : "saved");
      requireCurrent(permit, controller.signal);
      if (pending.current !== controller) return;
      if (!result.ok) {
        const failure = savedImageFailure(result.failure.code);
        setUnavailable(!failure.retry);
        setRequestId(result.failure.diagnostic?.requestId);
        setNote(section && result.failure.code === "image_not_saved" ? "" : failure.message);
        return;
      }
      const { bytes, kind, synthetic, expiresMonotonic } = result.data;
      if (section && kind !== "screenshot") {
        setNote(savedImageFailure("image_invalid").message);
        return;
      }
      if (expiresMonotonic <= performance.now()) {
        setNote("This image display has expired. You can check whether artwork is still available.");
        return;
      }
      const url = URL.createObjectURL(new Blob([Uint8Array.from(bytes).buffer], { type: "image/jpeg" }));
      objectUrl.current = url;
      if (returnFocus && document.activeElement === retryControl.current) container.current?.focus({ preventScroll: true });
      setResource({ url, kind, synthetic }); setNote(""); setRequestId(undefined);
      onRead?.();
      expiry.current = setTimeout(() => {
        if (objectUrl.current === url) {
          URL.revokeObjectURL(url); objectUrl.current = null; setResource(null);
          setNote("This image display has expired. You can check whether artwork is still available.");
        }
      }, Math.max(0, expiresMonotonic - performance.now()));
    } catch {
      // Failed reads never create or reset acquisition attempt state.
      if (pending.current === controller && account.snapshot().epoch === epoch) {
        setUnavailable(false);
        setNote(savedImageFailure(controller.signal.aborted ? "image_cancelled" : "image_read_unavailable").message);
      }
    } finally {
      if (pending.current === controller) { pending.current = null; setBusy(false); }
      release?.();
    }
  }, [account, reportId, enabled, compact, section, view, attemptKey, initial, takeRecoveredArtwork, onRead]);
  useEffect(() => {
    let current = true;
    // The microtask lets StrictMode dispose its probe before any network side effect.
    void Promise.resolve().then(() => {
      if (!current || !enabled || !account || !reportId || !attemptKey || pending.current ||
          objectUrl.current || account.snapshot().status !== "authenticated") return;
      if (!started.current) { started.current = true; void load(true); }
    });
    return () => { current = false; };
  }, [account, reportId, attemptKey, enabled, load, readRevision, session?.status, session?.epoch]);
  if (section && !resource && !busy && !note) return null;
  return <div ref={container} tabIndex={-1} role="group" aria-label={t("{value1} · {value2}", { value1: title, value2: t("Presentation image") })} className={section ? "gml-private-visual gml-section-visual" : compact ? "gml-private-visual gml-private-visual-compact" : "gml-private-visual"} aria-busy={busy || undefined}>
    {(!section || resource) && <UiElement as={GameVisual} textProps={["credit"]} title={title} compact={compact} thumbnail={compact} src={resource?.url} kind={resource?.kind} synthetic={resource?.synthetic} credit="IGDB presentation image · research coverage unchanged"
      onDecodeFailure={() => {
        if (objectUrl.current) URL.revokeObjectURL(objectUrl.current);
        objectUrl.current = null; setResource(null); setUnavailable(false);
        if (expiry.current) clearTimeout(expiry.current);
        expiry.current = null;
        setNote(savedImageFailure("image_invalid").message);
      }} />}
    {busy && <p role="status" className="gml-artwork-loading"><ActivityIndicator /><span><UiText text={acquiring ? "Loading permitted artwork…" : "Reading saved artwork…"} /></span></p>}
    {account && reportId && !resource && note && !unavailable && <Button ref={retryControl} variant="ghost" size="small" disabled={!enabled || busy} focusableWhenDisabled={enabled && busy} onClick={() => void load()}><UiText text="Retry artwork reading" /></Button>}
    {note && <p role="status"><UiText text={note} /><RequestReference id={requestId} /></p>}
  </div>;
}
