import type { JointReportExport, JointSection } from "../jointReport";
import { UiText } from "../i18n/InterfaceLanguage";
import { chapterScopeNotes, sectionNotes } from "./sectionNotes";

export function SectionNotes({ value, section, citedBaseGap = false }: {
  value: JointReportExport; section: JointSection; citedBaseGap?: boolean;
}) {
  const scope = chapterScopeNotes(value, section).map(note =>
    <p key={note.text} className="gml-status-banner"><UiText text={note.text} values={note.values} /></p>);
  if (!section.limitation) return <>{scope}</>;
  const notes = sectionNotes(value, section);
  if (citedBaseGap && !notes.length) notes.push({
    text: "The findings above cite their sources. The original report recorded no separate observations for this chapter.",
  });
  return <>{scope}
    <details className="gml-report-limitation">
    <summary><UiText text="Evidence limits and checks" /></summary>
    {!citedBaseGap && <p><UiText text="Evidence available means this chapter has supporting material. It does not mean every conclusion or source has been independently verified." /></p>}
    {notes.length ? <><ul>{notes.map((note, index) => <li key={index}><UiText text={note.text} values={note.values} /></li>)}</ul>
      <details><summary><UiText text="Original saved note" /></summary><p>{section.limitation}</p></details></>
      : <p>{section.limitation}</p>}
    </details></>;
}
