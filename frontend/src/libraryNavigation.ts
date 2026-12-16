/** Only a per-visit display preference can follow a reader back to the library. */
export const textVisit = "library-without-thumbnails";
export function libraryVisitState(state: unknown) {
  return state === textVisit ? textVisit : null;
}
