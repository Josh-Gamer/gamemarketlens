import type { SelectedIgdbSteamAutomaticReportResearchObject } from "./automaticResearchReport";

export const STEAM_HANDOFF_PROTOCOL = "gmi_steam_page_handoff_v1" as const;
export const STEAM_CAPTURE_PROTOCOL = "steam_store_browser_parser_capsule_v1" as const;
export const STEAM_HANDOFF_MESSAGE_TYPE = "gmi.steam-page-handoff.capture.v1" as const;

export interface SteamBrowserPairingMarker {
  pairingId: string;
  bridgeNonce: string;
  expiresAt: string;
  selected: SelectedIgdbSteamAutomaticReportResearchObject;
}

export interface SteamBrowserCaptureMessage {
  type: typeof STEAM_HANDOFF_MESSAGE_TYPE;
  handoff_protocol: typeof STEAM_HANDOFF_PROTOCOL;
  capture_protocol: typeof STEAM_CAPTURE_PROTOCOL;
  pairing_id: string;
  bridge_nonce: string;
  steam_app_id: number;
  research_object_revision: number;
  page_url: string;
  page_html: string;
}

const exactKeys = [
  "type",
  "handoff_protocol",
  "capture_protocol",
  "pairing_id",
  "bridge_nonce",
  "steam_app_id",
  "research_object_revision",
  "page_url",
  "page_html"
] as const;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function withinTextBound(value: string, scalars: number, bytes: number): boolean {
  return Array.from(value).length <= scalars && new TextEncoder().encode(value).length <= bytes;
}

export function isSteamBrowserCaptureMessage(
  value: unknown,
  pairing: Omit<SteamBrowserPairingMarker, "selected"> & {
    selected: Pick<SelectedIgdbSteamAutomaticReportResearchObject, "steamAppId" | "researchObjectRevision">;
  }
): value is SteamBrowserCaptureMessage {
  if (!isRecord(value) || Object.keys(value).length !== exactKeys.length ||
      !exactKeys.every((key) => Object.hasOwn(value, key))) return false;
  return value.type === STEAM_HANDOFF_MESSAGE_TYPE &&
    value.handoff_protocol === STEAM_HANDOFF_PROTOCOL &&
    value.capture_protocol === STEAM_CAPTURE_PROTOCOL &&
    value.pairing_id === pairing.pairingId &&
    value.bridge_nonce === pairing.bridgeNonce &&
    value.steam_app_id === pairing.selected.steamAppId &&
    value.research_object_revision === pairing.selected.researchObjectRevision &&
    typeof value.page_url === "string" && value.page_url.length > 0 &&
    withinTextBound(value.page_url, 2_048, 8_192) &&
    typeof value.page_html === "string" &&
    withinTextBound(value.page_html, 32_768, 131_072);
}
