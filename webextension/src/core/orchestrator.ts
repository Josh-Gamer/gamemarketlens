import {
  BRIDGE_MESSAGE_TYPE,
  CAPTURE_PROTOCOL,
  HANDOFF_PROTOCOL,
  type BridgeMessage,
  type HandoffPort,
  type PageIdentityAdapter,
  type SendCode,
  type SendResult
} from "./contracts";
import { parsePairingMarker } from "./marker";

const messages: Record<SendCode, string> = {
  sent: "GameMarketLens received the Steam page. Report generation and saving are separate; check GameMarketLens for their status.",
  ready: "Page ready. No age confirmation is needed on this page. Send once when you are ready.",
  delivery_unconfirmed: "Receipt was not confirmed. Check GameMarketLens before creating another pairing; nothing was automatically replayed.",
  login_required: "Steam is showing a login page. Complete it yourself, then explicitly check the page again.",
  verification_required: "Steam requires additional verification. Complete it yourself; the extension cannot handle verification.",
  access_failed: "Steam is showing an access or error page. No store content was sent.",
  unsupported_page: "This is not a supported final Steam product page.",
  age_check_incomplete: "The Steam age-check page is not complete. Finish it manually, then send the final product page.",
  wrong_app_id: "The current Steam page does not match the AppID waiting in GameMarketLens.",
  no_paired_gmi_tab: "No paired GameMarketLens tab is waiting for this Steam page.",
  multiple_paired_gmi_tabs: "Multiple paired GameMarketLens tabs match. Cancel all but one pairing and try again.",
  pairing_expired: "The matching GameMarketLens pairing expired. Return to GameMarketLens and explicitly prepare a new supplement pairing.",
  capture_too_large: "The sanitized page capsule is too large and was not sent.",
  capture_structure_unavailable: "The required Steam product-page structure is unavailable.",
  page_not_english: "This Steam product page is not in English. Use Steam's visible language control to select English, then explicitly press Send again.",
  page_navigated: "The page navigated during capture. Verify the final product page and explicitly try again.",
  worker_interrupted: "The extension action was interrupted. Check GameMarketLens for receipt before preparing a fresh pairing; nothing was automatically replayed."
};

function result(code: SendCode): SendResult {
  return { ok: code === "sent" || code === "ready", code, message: messages[code] };
}

export async function performExplicitSend(
  port: HandoffPort,
  identityAdapter: PageIdentityAdapter,
  now: () => number = Date.now,
  checkOnly = false
): Promise<SendResult> {
  try {
    const active = await port.activeTab();
    if (!active) return result("unsupported_page");
    const page = await port.inspect(active.id);
    if (!page.ok) return result(page.code);
    const identity = identityAdapter.resolve(active.url);
    if (!identity) return result("unsupported_page");
    if (page.pageUrl !== active.url || page.appId !== identity.appId) return result("page_navigated");

    const tabs = await port.gmiTabs();
    if (tabs.length === 0) return result("no_paired_gmi_tab");
    const markers: Array<{ tab: { id: number }; marker: ReturnType<typeof parsePairingMarker> }> = [];
    for (const tab of tabs) {
      markers.push({ tab, marker: parsePairingMarker(await port.marker(tab.id)) });
    }
    const sameApp = markers.filter((entry) => entry.marker?.steam_app_id === identity.appId);
    const activeMatches = sameApp.filter((entry) =>
      entry.marker !== null && Date.parse(entry.marker.expires_at) > now());
    if (activeMatches.length === 0) {
      if (sameApp.some((entry) => entry.marker !== null)) return result("pairing_expired");
      if (markers.some((entry) => entry.marker !== null)) return result("wrong_app_id");
      return result("no_paired_gmi_tab");
    }
    if (activeMatches.length !== 1) return result("multiple_paired_gmi_tabs");
    const match = activeMatches[0];
    if (!match.marker) return result("no_paired_gmi_tab");
    if (checkOnly) return result("ready");
    const capture = await port.capture(active.id);
    if (!capture.ok) return result(capture.code);
    if (active.url !== capture.inside_before_url || active.url !== capture.inside_after_url) {
      return result("page_navigated");
    }
    const insideIdentity = identityAdapter.resolve(capture.inside_before_url);
    if (!insideIdentity || insideIdentity.appId !== identity.appId ||
        insideIdentity.pageUrl !== identity.pageUrl) return result("page_navigated");
    const message: BridgeMessage = {
      type: BRIDGE_MESSAGE_TYPE,
      handoff_protocol: HANDOFF_PROTOCOL,
      capture_protocol: CAPTURE_PROTOCOL,
      pairing_id: match.marker.pairing_id,
      bridge_nonce: match.marker.bridge_nonce,
      steam_app_id: match.marker.steam_app_id,
      research_object_revision: match.marker.research_object_revision,
      page_url: identity.pageUrl,
      page_html: capture.page_html
    };
    const received = await port.post(match.tab.id, message);
    return result(received ? "sent" : "delivery_unconfirmed");
  } catch {
    return result("worker_interrupted");
  }
}
