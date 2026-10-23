import { keys, type Guard } from "./bffWire";

export type ArtworkState = "not_started" | "preparing" | "ready" | "no_suitable_image" |
  "fetch_failed" | "save_failed" | "expired" | "revoked" | "unknown" | "unavailable";
export type ArtworkUse = "web" | "pdf";
export interface ArtworkStatus { state: ArtworkState; can_prepare: boolean }
export interface ArtworkData { enabled: boolean; web: ArtworkStatus; pdf: ArtworkStatus }
export const artworkCopy: Record<ArtworkState, string> = {
  not_started: "Artwork has not been prepared. The report is saved and readable.",
  preparing: "Artwork preparation is in progress. You can leave this page and check again later.",
  ready: "Artwork is saved.",
  no_suitable_image: "No suitable artwork was found in this permitted preparation.",
  fetch_failed: "Artwork could not be retrieved. The saved report remains readable.",
  save_failed: "Artwork was retrieved but could not be saved. The report remains readable.",
  expired: "The original artwork permission or retention period has ended.",
  revoked: "Permission for this artwork has been withdrawn.",
  unknown: "The previous artwork attempt has no confirmed result. Its allowance cannot be reused automatically.",
  unavailable: "Artwork is not available under the current report or source permissions.",
};
const isArtworkStatus: Guard<ArtworkStatus> = (value): value is ArtworkStatus =>
  keys(value, ["state", "can_prepare"]) && typeof value.state === "string" &&
  Object.hasOwn(artworkCopy, value.state) && typeof value.can_prepare === "boolean" &&
  (!value.can_prepare || value.state === "not_started");
export const isArtworkData: Guard<ArtworkData> = (value): value is ArtworkData =>
  keys(value, ["enabled", "web", "pdf"]) && typeof value.enabled === "boolean" &&
  isArtworkStatus(value.web) && isArtworkStatus(value.pdf) &&
  (value.enabled || value.web.state === "unavailable" && value.pdf.state === "unavailable");
