import { UiText } from "./i18n/InterfaceLanguage";
import type { ProductEvidenceRefusal } from "./productEvidenceRefusal";
import { sourceFailureLabel } from "./presentation/sourceFailure";
import { sourceNames } from "./presentation/sourceNames";

/** Server-recorded coverage only; inspecting these notes never retries a source. */
export function ProductEvidenceRefusalNotes({ value }: { value: ProductEvidenceRefusal }) {
  return <details>
    <summary><UiText text="Source coverage" /></summary>
    <p><UiText text="Game identity alone is not enough to support a report. The source outcomes below were saved with this request." /></p>
    <ul>{value.sources.map(source => <li key={source.stream}>
      <strong><UiText text={sourceNames[source.stream]} /></strong>{" · "}
      <UiText text={sourceFailureLabel(source.reason, source.stream)} />
    </li>)}</ul>
  </details>;
}
