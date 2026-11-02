import country from "./commercialCountriesFixture.json";
import audience from "./audienceReportFixture.json";
import { commercialGuard } from "../commercialWire";
import type { AudienceLanguageRow } from "../audienceWire";

/** Public synthetic retained projections, joined only by their exact subject binding. */
export function audienceReaderFixture() {
  const data: unknown = { ...structuredClone(country), commercial: {
    ...structuredClone(country.commercial), audience: structuredClone(audience.commercial.audience)
  } };
  const guard = commercialGuard(country.report_id, country.original_sha256);
  if (!guard(data) || !data.commercial?.audience?.material) throw Error("Invalid reader fixtures");
  const subject = data.commercial.audience.material.subjects[0], coverage = subject.coverage!;
  const base = coverage.rows[0];
  const row = (index: number, language: AudienceLanguageRow["language"], id: number, name: string) => ({
    ...base, id: index + 1, source_index: index, language, language_support_type: { id, name }
  });
  const english = { id: 10, name: "English", native_name: "English", locale: "en-US" };
  const chinese = { id: 11, name: "Chinese (Simplified)", native_name: "简体中文", locale: "zh-CN" };
  const french = { id: 12, name: "French", native_name: "Français", locale: "fr-FR" };
  coverage.rows = [row(0, english, 1, "Interface"), row(1, english, 2, "Subtitles"),
    row(2, chinese, 1, "Interface"), row(3, french, 99, "Voice")];
  coverage.returned_count = 5;
  coverage.omissions = [{ source_index: 4, reason: "foreign_game" }];
  subject.state = coverage.state = "partial";
  if (!guard(data)) throw Error("Expanded reader fixture must satisfy the wire contract");
  return data;
}
