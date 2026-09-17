import type { BridgeMessage } from "../core/contracts";

export function postCaptureToGmi(message: BridgeMessage, expectedOrigin = window.location.origin): void {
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
    "https://gmi-portfolio.onrender.com"].includes(expectedOrigin) ||
      origin !== expectedOrigin || url.origin !== expectedOrigin ||
      url.username || url.password) {
    throw new Error("GMI target origin changed.");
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
    throw new Error("GMI pairing changed.");
  }
  window.postMessage(orderedMessage, expectedOrigin);
}
