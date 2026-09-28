import { useEffect, useRef, useState } from "react";
import { useAccountSession } from "../AccountSessionBoundary";
import { requireCurrent } from "../bffTransport";
import { GameVisual } from "./GameVisual";
import Button from "./ui/button";
import { UiText, UiElement } from "../i18n/InterfaceLanguage";

type ImageResource = { url: string; kind: "artwork" | "cover" | "screenshot"; synthetic: boolean };
/** Bytes enter only through the bounded authenticated transport; never an arbitrary URL. */
export function PrivateGameVisual({ title, reportId, enabled }: { title: string; reportId?: string; enabled: boolean }) {
  const account = useAccountSession();
  const [resource, setResource] = useState<ImageResource | null>(null);
  const [busy, setBusy] = useState(false);
  const [attempted, setAttempted] = useState(false);
  const expiry = useRef<ReturnType<typeof setTimeout> | null>(null);
  const [note, setNote] = useState("");
  const pending = useRef<AbortController | null>(null);
  const objectUrl = useRef<string | null>(null);
  useEffect(() => {
    const clear = () => {
      pending.current?.abort(); pending.current = null;
      if (expiry.current) clearTimeout(expiry.current);
      expiry.current = null; setAttempted(false);
      if (objectUrl.current) URL.revokeObjectURL(objectUrl.current);
      objectUrl.current = null; setResource(null); setBusy(false); setNote("");
    };
    const unregister = account?.cleanupOnInvalidation(clear);
    if (!enabled) clear();
    return () => { clear(); unregister?.(); };
  }, [account, reportId, enabled]);
  async function load() {
    if (!account || !reportId || !enabled || pending.current || resource || attempted) return;
    const controller = new AbortController();
    pending.current = controller; setBusy(true); setAttempted(true); setNote("");
    try {
      const permit = account.lease();
      const result = await account.transport.presentation(reportId, permit, controller.signal);
      requireCurrent(permit, controller.signal);
      if (pending.current !== controller) return;
      if (!result.ok) { setNote("No permitted artwork is available. The complete report remains readable."); return; }
      const { bytes, kind, synthetic, expiresAt } = result.data;
      const url = URL.createObjectURL(new Blob([Uint8Array.from(bytes).buffer], { type: "image/jpeg" }));
      objectUrl.current = url;
      setResource({ url, kind, synthetic });
      expiry.current = setTimeout(() => {
        if (objectUrl.current === url) {
          URL.revokeObjectURL(url); objectUrl.current = null; setResource(null);
          setNote("No permitted artwork is available. The complete report remains readable.");
        }
      }, Math.max(0, Date.parse(expiresAt) - Date.now()));
    } catch {
      if (!controller.signal.aborted && pending.current === controller) setNote("Artwork could not be loaded. No research was repeated.");
    } finally {
      if (pending.current === controller) { pending.current = null; setBusy(false); }
    }
  }
  return <div className="gml-private-visual">
    <UiElement as={GameVisual} textProps={["credit"]} title={title} src={enabled ? resource?.url : undefined} kind={resource?.kind} synthetic={resource?.synthetic} credit="IGDB presentation image · research coverage unchanged" />
    {account && reportId && !resource && <Button variant="ghost" size="small" disabled={!enabled || busy || attempted} onClick={() => void load()}>{busy ? <UiText text={"Loading permitted artwork…"} /> : <UiText text={"Load permitted artwork"} />}</Button>}
    {note && <p role="status"><UiText text={note} /></p>}
  </div>;
}
