import { useId, useState } from "react";
import Button from "./components/ui/button";
import { nativeId, type CanonicalSource } from "./jointSelection";
import type { TrialSelection } from "./trialResearch";
import { steamAppIdFromInput } from "./steamCandidates";
import { UiText } from "./i18n/InterfaceLanguage";
import styles from "./GameMatchTechnicalPreviewWorkspace.module.css";

export function NativeGameEntry({ sources, title, language, disabled, onPrepare }: {
  sources: readonly CanonicalSource[]; title: string; language: "en" | "zh-CN" | "zh-TW";
  disabled: boolean; onPrepare: (input: TrialSelection) => void;
}) {
  const available = sources.filter((source): source is "Wikidata" | "Steam" => source !== "IGDB");
  const [source, setSource] = useState<"Wikidata" | "Steam">(available.includes("Steam") ? "Steam" : "Wikidata");
  const [input, setInput] = useState("");
  const prefix = useId();
  const steam = source === "Steam" ? steamAppIdFromInput(input) : null;
  const identity = source === "Steam" ? steam === null ? "" : String(steam) : input.trim();
  const valid = available.includes(source) && nativeId(source, identity) && title.trim().length > 0;
  if (!available.length) return null;
  return <details className={styles.hints}>
    <summary><UiText text={"Verify a game by source ID"} /></summary>
    <p><UiText text={"Use the game name entered above and its exact Wikidata QID or Steam app ID. The server verifies the record before preparing a report."} /></p>
    <form className={styles.form} onSubmit={event => {
      event.preventDefault();
      if (disabled || !valid) return;
      onPrepare({ canonical_source: source, canonical_source_id: identity, selected_title: title.trim(), language });
    }}>
      <label htmlFor={prefix + "-source"}><UiText text={"Identity source"} /></label>
      <select id={prefix + "-source"} value={source} disabled={disabled} onChange={event => {
        if (event.target.value === "Wikidata" || event.target.value === "Steam") {
          setSource(event.target.value); setInput("");
        }
      }}>{available.map(value => <option key={value} value={value}>{value}</option>)}</select>
      <label htmlFor={prefix + "-id"}><UiText text={source === "Steam" ? "Steam AppID or store URL" : "Wikidata QID"} /></label>
      <input id={prefix + "-id"} value={input} disabled={disabled} onChange={event => setInput(event.target.value)}
        aria-describedby={prefix + "-hint"} />
      <p id={prefix + "-hint"}><UiText text={"An exact source record must describe this game. Similar names do not prove that two records belong together."} /></p>
      <Button type="submit" disabled={disabled || !valid}><UiText text={"Verify game identity"} /></Button>
    </form>
  </details>;
}
