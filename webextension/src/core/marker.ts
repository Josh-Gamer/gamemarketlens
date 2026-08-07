import {
  CAPTURE_PROTOCOL,
  HANDOFF_PROTOCOL,
  type PairingMarker
} from "./contracts";

const MARKER_KEYS = [
  "handoff_protocol", "capture_protocol", "pairing_id", "bridge_nonce",
  "steam_app_id", "research_object_revision", "expires_at"
];

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

export function parsePairingMarker(value: unknown): PairingMarker | null {
  if (!isRecord(value) || Object.keys(value).length !== MARKER_KEYS.length ||
      !MARKER_KEYS.every((key) => Object.hasOwn(value, key))) return null;
  if (value.handoff_protocol !== HANDOFF_PROTOCOL || value.capture_protocol !== CAPTURE_PROTOCOL ||
      typeof value.pairing_id !== "string" || !/^[A-Za-z0-9_-]{22}$/.test(value.pairing_id) ||
      typeof value.bridge_nonce !== "string" || !/^[A-Za-z0-9_-]{22}$/.test(value.bridge_nonce) ||
      typeof value.steam_app_id !== "number" || !Number.isSafeInteger(value.steam_app_id) ||
      value.steam_app_id <= 0 || value.steam_app_id > 4_294_967_295 ||
      typeof value.research_object_revision !== "number" ||
      !Number.isSafeInteger(value.research_object_revision) || value.research_object_revision <= 0 ||
      typeof value.expires_at !== "string" || !value.expires_at.endsWith("Z") ||
      !Number.isFinite(Date.parse(value.expires_at))) return null;
  return value as unknown as PairingMarker;
}
