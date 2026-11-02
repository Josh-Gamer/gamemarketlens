export type SavedImageView = "hero" | "thumbnail" | "positioning" | "experience";

/** Finite image-only recovery copy. A generic 404 never proves missing artwork. */
export function savedImageFailure(code: string): { message: string; retry: boolean } {
  switch (code) {
    case "image_not_saved":
      return { message: "No saved artwork is available. The report remains readable.", retry: false };
    case "image_expired":
      return { message: "The saved artwork display period has ended. The report remains readable.", retry: false };
    case "image_denied":
      return { message: "Permission to display this artwork is no longer available.", retry: false };
    case "image_changed":
      return { message: "The saved report version changed. Reopen the report to read its artwork.", retry: false };
    case "image_cancelled":
      return { message: "Artwork reading was interrupted. Retry reads saved images only.", retry: true };
    case "response_timeout":
      return { message: "Reading saved artwork timed out. You can retry without fetching new images.", retry: true };
    case "image_invalid":
    case "invalid_response":
      return { message: "The saved artwork could not be displayed safely. You can retry reading it.", retry: true };
    case "report_not_found":
      return { message: "This report could not be accessed for artwork. Retry reading it or reopen the report.", retry: true };
    default:
      return { message: "Saved artwork is temporarily unreadable. Retry reads saved images only.", retry: true };
  }
}