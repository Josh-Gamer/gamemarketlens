import { useCallback, useEffect, useRef, useState, useSyncExternalStore } from "react";
import { useAccountSession } from "../AccountSessionBoundary";
import { requireCurrent } from "../bffTransport";
import { envelopeGuard, HISTORY_ERRORS } from "../bffWire";
import { artworkCopy, isArtworkData, type ArtworkData, type ArtworkUse } from "../reportArtwork";
import { UiText } from "../i18n/InterfaceLanguage";
import { PrivateGameVisual } from "./PrivateGameVisual";
import { RequestReference } from "./RequestReference";
import Button from "./ui/button";

const noSession = () => null;
const noSubscription = () => () => undefined;
const guard = envelopeGuard(isArtworkData, [...HISTORY_ERRORS, "image_denied", "image_changed"]);

/** Saved state controls first preparation; reading or remounting cannot retry a claim. */
export function ReportArtwork({ title, reportId, enabled, initial, version, takeRecoveredArtwork, onSavedReadState }: {
  title: string; reportId?: string; enabled: boolean; initial: boolean; version: string;
  takeRecoveredArtwork: () => boolean; onSavedReadState?: (ready: boolean, revision: number) => void;
}) {
  const account = useAccountSession();
  const session = useSyncExternalStore(account?.subscribe ?? noSubscription, account?.snapshot ?? noSession);
  const [data, setData] = useState<ArtworkData | null>(null);
  const [checked, setChecked] = useState(false);
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  const [requestId, setRequestId] = useState<string>();
  const [failureCode, setFailureCode] = useState<string>();
  const [readRevision, setReadRevision] = useState(0);
  const [heroReads, setHeroReads] = useState(0);
  const heroRead = useCallback(() => setHeroReads(value => value + 1), []);
  const pending = useRef<AbortController | null>(null);
  const refreshButton = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    const clear = () => {
      pending.current?.abort(); pending.current = null;
      setHeroReads(0); setData(null); setChecked(false); setBusy(false); setFailed(false); setRequestId(undefined); setFailureCode(undefined);
    };
    clear();
    const unregister = account?.cleanupOnInvalidation(clear);
    return () => { clear(); unregister?.(); };
  }, [account, reportId, version, session?.epoch]);
  const read = useCallback(async (use?: ArtworkUse) => {
    if (!account || !reportId || !enabled || pending.current) return;
    const controller = new AbortController();
    const epoch = account.snapshot().epoch;
    pending.current = controller; setBusy(true); setFailed(false); setRequestId(undefined); setFailureCode(undefined);
    try {
      const permit = account.lease();
      const result = await account.transport.request(use ? "prepareArtwork" : "artworkStatus", guard, permit, {
        id: reportId, signal: controller.signal, ...(use ? { body: { use } } : {}),
      });
      requireCurrent(permit, controller.signal);
      if (pending.current !== controller || account.snapshot().epoch !== epoch) return;
      setChecked(true);
      if (result.ok) {
        setData(result.data); setReadRevision(value => value + 1);
        if (use) refreshButton.current?.focus({ preventScroll: true });
      } else {
        setData(null); setFailed(true); setRequestId(result.failure.diagnostic?.requestId); setFailureCode(result.failure.code);
      }
    } catch {
      if (pending.current === controller && account.snapshot().epoch === epoch) {
        setChecked(true); setData(null); setFailed(true);
      }
    } finally {
      if (pending.current === controller) { pending.current = null; setBusy(false); }
    }
  }, [account, reportId, enabled]);
  useEffect(() => {
    let current = true;
    void Promise.resolve().then(() => {
      if (current && !checked && enabled && session?.status === "authenticated") void read();
    });
    return () => { current = false; };
  }, [read, checked, enabled, session?.status, session?.epoch]);
  // Only an explicit legacy response permits the older first-result flow.
  const legacy = data?.enabled === false;
  const controlled = account !== null && reportId !== undefined;
  const denied = data?.enabled && ["revoked", "expired", "unavailable"].includes(data.web.state);
  const ready = enabled && !!data && (data.enabled ? data.web.state === "ready" : heroReads > 0);
  useEffect(() => {
    onSavedReadState?.(ready, readRevision + heroReads);
  }, [ready, readRevision, heroReads, onSavedReadState]);
  return <div className="gml-report-artwork">
    <PrivateGameVisual title={title} reportId={reportId} enabled={enabled && !denied && (!controlled || checked)}
      initial={initial && (!controlled || legacy)} version={version} readRevision={readRevision} onRead={heroRead}
      takeRecoveredArtwork={!controlled || legacy ? takeRecoveredArtwork : undefined} />
    {controlled && data?.enabled && <div className="gml-report-note" aria-live="polite" aria-busy={busy || undefined}>
      {(["web", "pdf"] as const).map(use => <div key={use}>
        <p><strong><UiText text={use === "web" ? "Web artwork" : "PDF artwork"} /></strong>{" · "}
          <span><UiText text={artworkCopy[data[use].state]} /></span></p>
        {data[use].can_prepare && <Button variant="ghost" size="small" disabled={!enabled || busy}
          focusableWhenDisabled={enabled && busy} onClick={() => void read(use)}>
          <UiText text={use === "web" ? "Prepare Web artwork" : "Prepare PDF artwork"} />
        </Button>}
      </div>)}
      {(data.web.can_prepare || data.pdf.can_prepare) && <p><UiText text="This uses the report’s unused image allowance once. It does not regenerate the report or call a model." /></p>}
    </div>}
    {controlled && failed && <p role="status"><UiText text={failureCode === "image_denied"
      ? "This artwork allowance is unavailable for preparation. Check its saved status."
      : failureCode === "image_changed" ? "The saved report changed. Reopen it before preparing artwork."
      : "Artwork status cannot be confirmed right now. Check status before attempting preparation again."} /><RequestReference id={requestId} /></p>}
    {controlled && (data?.enabled || failed || busy) && <Button ref={refreshButton} variant="ghost" size="small"
      disabled={!enabled || busy} focusableWhenDisabled={enabled && busy} onClick={() => void read()}>
      <UiText text="Check artwork status" />
    </Button>}
    {controlled && busy && <p role="status"><UiText text="Checking or preparing artwork. Your saved report remains readable." /></p>}
  </div>;
}
