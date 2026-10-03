// Synthetic presentation only: no account or provider calls.
import { createRoot } from "react-dom/client";
import { useState } from "react";
import { jointFixture } from "../src/test/jointFixture";
import { JointReaderClaim } from "../src/presentation/JointReaderClaim";
import { InterfaceLanguageProvider, useInterfaceLanguage, type InterfaceLanguage } from "../src/i18n/InterfaceLanguage";
import { AppearanceProvider } from "../src/appearance/Appearance";
import "../src/styles/game-market-lens.css";
import "../src/styles/workspaces.css";
import "../src/styles/interface-language.css";
import "../src/styles/appearance.css";

function Fixture() {
  const { language, setLanguage } = useInterfaceLanguage();
  const [base, setBase] = useState(false);
  const value = jointFixture();
  value.presentation = {
    version: "joint-report-translation-v1", language, coverage: "complete",
    translations: [], untranslated_unit_ids: []
  };
  const fact = value.report.structured_facts.find(row => row.stream === "igdb" && row.kind === "metadata")!;
  const claim = value.report.report_claims.find(row => row.fact_ids[0] === fact.fact_id)!;
  const projection = value.igdb_projection!;
  Object.assign(projection, { genres: ["Adventure", "Role-playing (RPG)"],
    game_type: "MainGame", game_status: "Released",
    game_modes: ["Single player"], player_perspectives: ["Third person"],
    themes: ["Synthetic exploration across a very long imaginary world"],
    platforms: ["Synthetic desktop platform with a long display name"] });
  if (base) value.edition_base_projection = projection;
  const fields = ["genres", "platforms", "themes", "game_modes", "player_perspectives"];
  return <main className="gml-root" style={{ maxWidth: "960px", margin: "auto", padding: "16px", overflowWrap: "anywhere" }}>
    <h1>GameMarketLens · Metadata acceptance</h1>
    <p>Synthetic presentation only. No account, provider, model or report generation.</p>
    <label>Interface language <select value={language} onChange={e => setLanguage(e.target.value as InterfaceLanguage)}>
      <option value="en">English</option><option value="zh-CN">简体中文</option><option value="zh-TW">繁體中文</option>
    </select></label>
    <label><input type="checkbox" checked={base} onChange={e => setBase(e.target.checked)} /> Base-game metadata for a selected edition</label>
    <section className="gml-surface" style={{ padding: "24px", marginBlock: "16px" }}>
      {fields.map(field => {
        const values = projection[field] as string[];
        const statement = (base ? `Base game — ${projection.canonical_title}: ` : "") +
          `IGDB lists ${field}: ${values.join(", ")}.` +
          (field === "genres" ? " IGDB reports game_type: MainGame. IGDB reports game_status: Released." : "");
        const row = { ...fact, statement, locator: (base ? "/edition_base/" : "") + "json:igdb_game_profile_source_v1#/" + field };
        const displayed = { ...value, report: { ...value.report, structured_facts: [row] } };
        return <article key={field}><JointReaderClaim value={displayed} claim={{ ...claim, statement }} /></article>;
      })}
    </section>
  </main>;
}
createRoot(document.getElementById("root")!).render(<AppearanceProvider>
  <InterfaceLanguageProvider initialLanguage="zh-CN"><Fixture /></InterfaceLanguageProvider>
</AppearanceProvider>);
