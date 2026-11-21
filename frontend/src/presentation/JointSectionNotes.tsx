import type { JointReportExport, JointSection } from "../jointReport";
import { UiText } from "../i18n/InterfaceLanguage";
import { chapterScopeNotes, sectionNotes } from "./sectionNotes";

export function SectionNotes({ value, section }: { value: JointReportExport; section: JointSection }) {
  const scope = chapterScopeNotes(value, section).map(note =>
    <p key={note.text} className="gml-status-banner"><UiText text={note.text} values={note.values} /></p>);
  if (!section.limitation) return <>{scope}</>;
  const notes = sectionNotes(value, section);
  return <>{scope}
    <details className="gml-report-limitation">
    <summary><UiText text="Evidence limits and checks" /></summary>
    <p><UiText text="Evidence available means this chapter has supporting material. It does not mean every conclusion or source has been independently verified." /></p>
    {notes.length ? <><ul>{notes.map((note, index) => <li key={index}><UiText text={note.text} values={note.values} /></li>)}</ul>
      <details><summary><UiText text="Original saved note" /></summary><p>{section.limitation}</p></details></>
      : <p>{section.limitation}</p>}
    </details></>;
}
