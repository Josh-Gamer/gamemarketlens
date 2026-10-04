import { expect, it } from "vitest";
import { reportLanguageGuard } from "./reportLanguageVersions";
import { languageQuery, type ReportLanguageSelection } from "./reportLanguageSelection";
import { isJointReport } from "./jointReport";
import { languageOriginal, pendingLanguage, completedLanguage, languageRevision, revisionMetadata } from "./test/reportLanguageVersionsFixture";

it.each(["en", "zh-CN", "zh-TW"] as const)("accepts saved %s independent of initial display language", language => {
  const original = languageOriginal(), data = completedLanguage(language);
  expect(isJointReport(data.report)).toBe(true);
  expect(reportLanguageGuard(original, { language })(data)).toBe(true);
  expect(reportLanguageGuard(original, { language })(pendingLanguage(language))).toBe(true);
  expect(original.presentation).toBeUndefined();
});

it("rejects foreign content, language drift and incoherent availability", () => {
  const data = completedLanguage(), guard = reportLanguageGuard(languageOriginal(), { language: "zh-CN" });
  for (const delta of [
    { report_id: "report-ffffffffffff" }, { language: "zh-TW" }, { attempt_id: null },
    { selected_revision: null }, { current_revision: null }, { availability: "not_generated" },
    { report: null }, { source: "original" }, { add_allowed: true }, { secret: "not allowed" },
    { revisions: [revisionMetadata(1), revisionMetadata(1)] }
  ]) expect(guard({ ...data, ...delta })).toBe(false);
  const drift = structuredClone(data);
  drift.report!.descriptor.scope.locale = "zh-TW";
  expect(guard(drift)).toBe(false);
});

it("accepts an earlier complete revision after a later failure without claiming the failure succeeded", () => {
  const data = completedLanguage("zh-TW", 1);
  data.state = "failed_after_settlement"; data.attempt_id = languageRevision(3);
  data.current_revision = languageRevision(2); data.retry_allowed = true; data.retranslate_allowed = false;
  data.revisions = [revisionMetadata(2), revisionMetadata(1)];
  const selection = { language: "zh-TW", revision: languageRevision(1) } as const;
  expect(reportLanguageGuard(languageOriginal(), selection)(data)).toBe(true);
  expect(reportLanguageGuard(languageOriginal(), { language: "zh-TW" })(data)).toBe(false);
});

it("a report-wide unknown attempt blocks mutations while a saved language remains readable", () => {
  const data = completedLanguage("zh-CN");
  data.retranslate_allowed = false; data.retry_allowed = false;
  data.blocked_by = { language: "zh-TW", state: "uncertain", attempt_id: languageRevision(5) };
  const guard = reportLanguageGuard(languageOriginal(), { language: "zh-CN" });
  expect(guard(data)).toBe(true);
  expect(guard({ ...data, retranslate_allowed: true })).toBe(false);
});

it("bounds history and requires an exact cursor for a full page", () => {
  const data = completedLanguage(), guard = reportLanguageGuard(languageOriginal(), { language: "zh-CN" });
  data.revisions = Array.from({ length: 20 }, (_, i) => revisionMetadata(20 - i));
  data.next_before = languageRevision(1);
  expect(guard(data)).toBe(true);
  expect(guard({ ...data, next_before: languageRevision(2) })).toBe(false);
  expect(guard({ ...data, revisions: [...data.revisions, revisionMetadata(21)] })).toBe(false);
  expect(guard({ ...data, revisions: data.revisions.slice(1) })).toBe(false);
});

it("encodes only finite canonical selectors, with no arbitrary URL or write-history query", () => {
  expect(languageQuery({ language: "zh-CN", revision: languageRevision(1) }))
    .toBe("?language=zh-CN&revision=" + languageRevision(1));
  expect(languageQuery({ language: "en", before: languageRevision(2) }, true))
    .toBe("?language=en&before=" + languageRevision(2));
  for (const value of [
    { language: "en&owner=other" }, { language: "en", revision: "uppercase-invalid" },
    { language: "en", revision: languageRevision(0) }, { language: "en", before: languageRevision(1) },
    { language: "en", revision: languageRevision(1), before: languageRevision(2) },
    { language: "en", url: "https://example.com" }
  ]) expect(() => languageQuery(value as ReportLanguageSelection)).toThrow();
});
