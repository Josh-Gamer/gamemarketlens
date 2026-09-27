import type { BridgeMessage } from "../core/contracts";

export function postCaptureToGmi(message: BridgeMessage, expectedOrigin = window.location.origin): Promise<boolean> {
  // Keep all runtime validation in the serialized function.
  const orderedMessage: BridgeMessage = {
    type: message.type,
    handoff_protocol: message.handoff_protocol,
    capture_protocol: message.capture_protocol,
    pairing_id: message.pairing_id,
    bridge_nonce: message.bridge_nonce,
    steam_app_id: message.steam_app_id,
    research_object_revision: message.research_object_revision,
    page_url: message.page_url,
    page_html: message.page_html
  };
  const origin = window.location.origin;
  const url = new URL(window.location.href);
  if (!["http://127.0.0.1:5173", "https://g18f.localhost:8443",
    "https://gamemarketlens.com"].includes(expectedOrigin) ||
      origin !== expectedOrigin || url.origin !== expectedOrigin ||
      url.username || url.password) {
    throw new Error("GameMarketLens target origin changed.");
  }
  const marker = document.getElementById("gmi-steam-page-handoff-marker");
  if (!marker || message.type !== "gmi.steam-page-handoff.capture.v1" ||
      message.handoff_protocol !== "gmi_steam_page_handoff_v1" ||
      message.capture_protocol !== "steam_store_browser_parser_capsule_v1" ||
      marker.getAttribute("data-handoff-protocol") !== message.handoff_protocol ||
      marker.getAttribute("data-capture-protocol") !== message.capture_protocol ||
      marker.getAttribute("data-pairing-id") !== message.pairing_id ||
      marker.getAttribute("data-bridge-nonce") !== message.bridge_nonce ||
      Number(marker.getAttribute("data-steam-app-id")) !== message.steam_app_id ||
      Number(marker.getAttribute("data-research-object-revision")) !== message.research_object_revision ||
      !(Date.parse(marker.getAttribute("data-expires-at") ?? "") > Date.now())) {
    throw new Error("GameMarketLens pairing changed.");
  }
  // One bounded receipt wait, registered before dispatch. Never retry a send.
  return new Promise<boolean>((resolve) => {
    const finish = (received: boolean) => {
      window.clearTimeout(timer);
      window.removeEventListener("message", receive);
      resolve(received);
    };
    const receive = (event: MessageEvent<unknown>) => {
      const value = event.data;
      if (event.source !== window || event.origin !== expectedOrigin ||
          typeof value !== "object" || value === null || Array.isArray(value)) return;
      const ack = value as Record<string, unknown>;
      if (Object.keys(ack).length === 5 && ack.type === "gmi.steam-page-handoff.received.v1" &&
          ack.pairing_id === message.pairing_id && ack.bridge_nonce === message.bridge_nonce &&
          ack.steam_app_id === message.steam_app_id &&
          ack.research_object_revision === message.research_object_revision) finish(true);
    };
    const timer = window.setTimeout(() => finish(false), 2_000);
    window.addEventListener("message", receive);
    try { window.postMessage(orderedMessage, expectedOrigin); }
    catch { finish(false); }
  });
}
