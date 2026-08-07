import type { BridgeMessage } from "../core/contracts";

export function postCaptureToGmi(message: BridgeMessage): void {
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
  window.postMessage(orderedMessage, "http://127.0.0.1:5173");
}
