import { useEffect, useRef, useState } from "react";
import Button from "./components/ui/button";
import { ActivityStatus } from "./components/ActivityStatus";
import { SteamIdentityReview } from "./SteamIdentityReview";
import { SteamPurchaseReview } from "./SteamPurchaseReview";
import type { JointIdentity } from "./jointReport";
import type { JointGenerationData } from "./jointSteamAccess";
import type { ReportLanguage } from "./reportLanguage";
import type { JointSupplementPairing } from "./jointSteamSupplement";
import { useReportWorkflow, type WorkflowReply } from "./reportWorkflow";
import { isSteamBrowserCaptureMessage, type SteamBrowserCaptureMessage } from "./steamBrowserHandoff";
import { steamAppIdFromInput } from "./steamCandidates";
import styles from "./SteamCandidates.module.css";
import { UiElement, UiText } from "./i18n/InterfaceLanguage";

export function JointSteamSupplementPanel({ identity, active, locked, previousReportId, onBusy, onResult, onIdentityConfirmed, showSupplement = false, storeCollected = false, reportLanguage }: {
  identity: JointIdentity; active: boolean; locked: boolean; previousReportId: string | null;
  reportLanguage?: ReportLanguage;
  onBusy: (busy: boolean) => void; onResult: (reply: WorkflowReply<JointGenerationData>) => void;
  onIdentityConfirmed?: (value: JointIdentity) => void; showSupplement?: boolean; storeCollected?: boolean;
}) {
  const workflow = useReportWorkflow();
  const [confirmed, setConfirmed] = useState(!!identity.steam_candidate);
  const [manualBusy, setManualBusy] = useState(false);
  const [purchaseBusy, setPurchaseBusy] = useState(false);
  const [supplementExpanded, setSupplementExpanded] = useState(showSupplement);
  useEffect(() => { if (showSupplement) setSupplementExpanded(true); }, [showSupplement]);
  const [note, setNote] = useState("");
  const [stage, setStage] = useState<"idle" | "preparing" | "waiting" | "received" | "generating" | "saved">("idle");
  const [marker, setMarker] = useState<JointSupplementPairing | null>(null);
  const pair = useRef<JointSupplementPairing | null>(null);
  const capture = useRef<SteamBrowserCaptureMessage | null>(null);
  const prior = useRef<string | null>(null);
  const request = useRef<AbortController | null>(null);
  const actionButton = useRef<HTMLButtonElement | null>(null);
  const alive = useRef(true);
  const candidate = identity.steam_candidate;
  const busy = stage === "preparing" || stage === "generating";
  const available = active && !locked && !busy && !manualBusy && !purchaseBusy && workflow.canGenerate();
  const canCancel = active && !locked && !busy && workflow.current();
  const restoreFocus = useRef(false);
  useEffect(() => {
    if (restoreFocus.current && !busy) { restoreFocus.current = false; actionButton.current?.focus(); }
  }, [busy]);
  function clear() {
    request.current?.abort(); request.current = null;
    pair.current = null; capture.current = null; setMarker(null); setStage("idle");
  }
  useEffect(() => {
    alive.current = true;
    const unregister = workflow.onInvalidation(() => { clear(); setNote(""); setConfirmed(false); });
    return () => { alive.current = false; clear(); unregister(); };
  }, [identity, workflow]);
  useEffect(() => { if (!active || locked) clear(); }, [active, locked]);
  useEffect(() => { onBusy(busy || manualBusy || purchaseBusy || stage === "waiting" || stage === "received"); }, [busy, manualBusy, purchaseBusy, stage, onBusy]);
  useEffect(() => {
    if (!marker || stage !== "waiting") return;
    const receive = (event: MessageEvent<unknown>) => {
      if (!active || locked || !workflow.inFlight() || event.source !== window ||
          event.origin !== window.location.origin || pair.current !== marker || capture.current ||
          Date.parse(marker.expires_at) <= Date.now()) return;
      const selected = { steamAppId: marker.research_object.steam_app_id,
        researchObjectRevision: identity.selection.research_object_revision };
      if (!isSteamBrowserCaptureMessage(event.data, { pairingId: marker.pairing_id,
        bridgeNonce: marker.bridge_nonce, expiresAt: marker.expires_at, selected })) return;
      if (steamAppIdFromInput(event.data.page_url) !== selected.steamAppId ||
          !/^https:\/\/store\.steampowered\.com\/app\/[1-9][0-9]{0,9}(?:\/[A-Za-z0-9_-]+)?\/$/.test(event.data.page_url)) {
        setNote("Page identity does not match the confirmed Steam game. Check the exact store page before sending."); return;
      }
      capture.current = event.data;
      setMarker(null); setStage("received");
      setNote("GameMarketLens received the page in this tab. No report has been generated or saved.");
      window.postMessage({ type: "gmi.steam-page-handoff.received.v1",
        pairing_id: marker.pairing_id, bridge_nonce: marker.bridge_nonce,
        steam_app_id: marker.research_object.steam_app_id,
        research_object_revision: marker.research_object.research_object_revision }, window.location.origin);
    };
    window.addEventListener("message", receive);
    return () => window.removeEventListener("message", receive);
  }, [active, locked, marker, stage, identity, workflow]);
  useEffect(() => {
    const pairing = pair.current;
    if (!pairing || (stage !== "waiting" && stage !== "received")) return;
    const timer = window.setTimeout(() => {
      const received = capture.current !== null;
      clear(); setNote(received
        ? "GameMarketLens received the page, but pairing expired before generation. The page was discarded; no report started. Explicitly prepare a new supplement."
        : "Pairing expired. Explicitly prepare a new supplement in the current valid session. Nothing was replayed.");
    }, Math.max(0, Date.parse(pairing.expires_at) - Date.now()));
    return () => window.clearTimeout(timer);
  }, [stage]);
  async function act(action: "begin" | "generate" | "cancel") {
    if (request.current || (action === "cancel" ? !canCancel : !available || !candidate || !confirmed)) return;
    const pairing = pair.current, page = capture.current;
    if (action !== "begin" && !pairing) return;
    if (action === "generate" && (!page || Date.parse(pairing!.expires_at) <= Date.now())) {
      clear(); setNote("Pairing expired. Prepare a new supplement; no report started."); return;
    }
    const controller = new AbortController();
    request.current = controller;
    const current = () => alive.current && request.current === controller &&
      !controller.signal.aborted && workflow.inFlight();
    setStage(action === "generate" ? "generating" : "preparing"); setNote("");
    try {
      if (action === "begin") {
        prior.current = previousReportId;
        const reply = await workflow.beginJointSteamSupplement(identity, prior.current, controller.signal);
        if (!current()) return;
        if (!reply.data) { setStage("idle"); setNote(reply.errors[0]?.message ?? "Pairing unavailable. Nothing was sent."); return; }
        pair.current = reply.data; capture.current = null; setMarker(reply.data); setStage("waiting");
        setNote("Waiting for your explicit Send. No model task is running.");
      } else if (action === "cancel") {
        restoreFocus.current = true;
        pair.current = null; capture.current = null; setMarker(null);
        const reply = await workflow.cancelJointSteamSupplement(identity, pairing!, prior.current, controller.signal);
        if (current()) { setStage("idle"); setNote(reply.data ? "Supplement cancelled. You can generate using other available sources." :
          "Local supplement cleared. Server cancellation was not confirmed; the old pairing will not be replayed."); actionButton.current?.focus(); }
      } else {
        pair.current = null; capture.current = null; setMarker(null);
        const reply = await workflow.runJointSteamSupplement(identity, pairing!, page!, prior.current, controller.signal, reportLanguage);
        if (!current()) return;
        onResult(reply);
        const saved = !!reply.data && "json_export" in reply.data && reply.capture?.kind === "protected" && reply.capture.value.status === "saved";
        setStage(saved ? "saved" : "idle");
        setNote(saved ? "Saved. A new report with the supplement is in your history; previous reports are unchanged." :
          reply.errors[0]?.message ?? "No report was saved. Nothing will be retried automatically.");
      }
    } catch {
      if (current()) { pair.current = null; capture.current = null; setMarker(null); setStage("idle");
        setNote("Completion is unconfirmed. Check report history before starting again. Nothing was replayed."); }
    } finally { if (request.current === controller) request.current = null; }
  }
  return <UiElement as={"section"} textProps={["aria-label"]} className={styles.panel} aria-label="Steam candidates and optional supplement">
    <h4><UiText text={"Steam store page"} /></h4>
    <p><UiText text={candidate ? "Steam identity is matched. This does not confirm store-page access." : "Steam identity needs attention. Review the search result before adding store-page content."} /></p>
    <details open={candidate ? undefined : true}>
    <summary><UiText text={"Review Steam identity"} /></summary>
    {candidate ? <article className={styles.candidate}>
      <h5>{candidate.title}<UiText text={" · Steam AppID "} />{candidate.binding.provider_id}</h5>
      <p><a href={"https://store.steampowered.com/app/" + candidate.binding.provider_id + "/"} target="_blank" rel="noreferrer"><UiText text={"Steam store page"} /></a>
        {" · "}<a href={candidate.source_url} target="_blank" rel="noreferrer"><UiText text={"Matching source"} /></a></p>
      <p><UiText text={candidate.binding.method === "author_confirmed_candidate" ? "Relationship confirmed by you. Evidence: " : "Previously verified official cross-ID. Evidence: "} />{candidate.binding.evidence_references.join(", ")}.</p>
      <p><UiText text={"Type: "} />{candidate.binding.game_type.replaceAll("_", " ")}<UiText text={". Edition: "} />{candidate.binding.edition.replaceAll("_", " ")}<UiText text={". Platform: "} />{candidate.binding.platform}<UiText text={". Region: "} />{candidate.binding.region}<UiText text={". Release information: unknown."} /></p>
      <Button disabled={!available || confirmed} onClick={() => setConfirmed(true)}>{confirmed ? <UiText text={"Steam game confirmed"} /> : <UiText text={"Confirm Steam game"} />}</Button>
    </article> : onIdentityConfirmed ? <p><UiText text={"No Steam identity is linked yet. Add a store link below to verify it."} /></p> : null}
    {onIdentityConfirmed && <SteamIdentityReview identity={identity} active={active}
      locked={locked || purchaseBusy || stage !== "idle"} onBusy={setManualBusy} onConfirmed={onIdentityConfirmed} />}
    </details>
    {candidate && identity.private_access && onIdentityConfirmed && <SteamPurchaseReview
      identity={identity} active={active} locked={locked || manualBusy || stage !== "idle"}
      onBusy={setPurchaseBusy} onConfirmed={onIdentityConfirmed} />}
    {candidate && !showSupplement && !storeCollected && <p><UiText text={"Generate normally to try reading the Steam store page automatically. The extension is optional if page access needs help."} /></p>}
    {!storeCollected && <details className={styles.supplementDetails} open={supplementExpanded || busy || stage === "waiting" || stage === "received"}
      onToggle={event => setSupplementExpanded(event.currentTarget.open)}>
    <summary aria-disabled={busy || stage === "waiting" || stage === "received"} onClick={event => {
      if (busy || stage === "waiting" || stage === "received") event.preventDefault();
    }}><UiText text={showSupplement ? "Add page content through the extension" : "Need help reading the Steam page?"} /></summary>
    <UiElement as={"section"} className={styles.supplement} textProps={["aria-label"]} aria-label="Optional Steam store page supplement">
    <h4><UiText text={"Optional Steam store page supplement"} /></h4>
    <p><UiText text={"You can skip the store-page supplement and generate from other available sources. This does not guarantee access to Steam Store content. An age check or another access failure leaves that content missing; Steam Reviews are a separate source."} /></p>
    <p className="gml-steam-language-note"><strong><UiText text={"Use the English Steam store page."} /></strong>{" "}<UiText text={"In Steam’s language menu, select English before checking or sending the page. This requirement is independent of the GameMarketLens interface language."} /></p>
    <Button ref={actionButton} disabled={!available || !confirmed || stage === "waiting" || stage === "received"}
      onClick={() => void act("begin")}><UiText text={"Supplement Steam store page"} /></Button>
    {(stage === "waiting" || stage === "received") && <>
      <p><UiText text={"Open the confirmed Steam page. If its game description is already visible, it is ready. Only if Steam shows an age check, complete it yourself. Login, additional verification and errors must be resolved separately."} /></p>
      <p><UiText text={"The extension checks only after your action. Use Check page readiness or Send current Steam page once. Only public store fields are sent; no birthday, cookies or account information."} /></p>
      <Button disabled={!canCancel} onClick={() => void act("cancel")}><UiText text={"Cancel supplement"} /></Button>
    </>}
    {stage === "received" && <Button variant="contained" disabled={!available} onClick={() => void act("generate")}><UiText text={"Generate new report with supplement"} /></Button>}
    {(busy || note) && <ActivityStatus compact busy={busy}>{stage === "preparing" ? <UiText text={"Preparing supplement…"} /> : stage === "generating" ? <UiText text={"Report generating… Saving is not yet confirmed."} /> : <UiText text={note} />}</ActivityStatus>}
    </UiElement>
    </details>}
    {marker && active && !locked && <div hidden id="gmi-steam-page-handoff-marker"
      data-handoff-protocol="gmi_steam_page_handoff_v1" data-capture-protocol={marker.capture_protocol}
      data-pairing-id={marker.pairing_id} data-bridge-nonce={marker.bridge_nonce}
      data-steam-app-id={marker.research_object.steam_app_id}
      data-research-object-revision={marker.research_object.research_object_revision} data-expires-at={marker.expires_at} />}
  </UiElement>;
}
