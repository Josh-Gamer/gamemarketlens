import type {
  CompetitorMappingCandidate,
  FeedbackMappingCandidate
} from "./manualIntake";

export const MANUAL_INTAKE_IMPORT_MAX_BYTES = 1_048_576;
export const MANUAL_INTAKE_COMPETITOR_IMPORT_MAX_RECORDS = 25;
export const MANUAL_INTAKE_FEEDBACK_IMPORT_MAX_RECORDS = 50;
export const MANUAL_INTAKE_IMPORT_ERROR_DISPLAY_LIMIT = 20;

export type ManualIntakeImportFamily = "competitor" | "feedback";
export type ManualIntakeImportFormat = "csv" | "txt";
export type ManualIntakeFileImportErrorCode =
  | "unsupported_extension"
  | "empty_file"
  | "oversized_file"
  | "read_failure"
  | "invalid_utf8"
  | "malformed_csv"
  | "missing_header"
  | "blank_header"
  | "duplicate_header"
  | "missing_required_header"
  | "field_count"
  | "empty_required_field"
  | "empty_multi_value"
  | "missing_tab"
  | "no_records"
  | "record_limit"
  | "id_limit";

export interface ManualIntakeFileImportError {
  code: ManualIntakeFileImportErrorCode;
  family: ManualIntakeImportFamily;
  safeFilename: string;
  message: string;
  physicalLine?: number;
  column?: number;
  dataRecordNumber?: number;
  field?: string;
}

export interface ManualIntakeFileImportWarning {
  code: "unknown_columns";
  message: string;
  unknownColumnCount: number;
}

export type CompetitorCandidateImportRecord = Omit<CompetitorMappingCandidate, "id">;
export type FeedbackCandidateImportRecord = Omit<FeedbackMappingCandidate, "id">;

export type ManualIntakeFileImportResult<T> =
  | {
    success: true;
    family: ManualIntakeImportFamily;
    format: ManualIntakeImportFormat;
    safeFilename: string;
    records: T[];
    warnings: ManualIntakeFileImportWarning[];
  }
  | {
    success: false;
    family: ManualIntakeImportFamily;
    safeFilename: string;
    records: [];
    warnings: [];
    errors: ManualIntakeFileImportError[];
  };

interface FileMetadata {
  name: string;
  size: number;
  type: string;
}

interface FileGateSuccess {
  success: true;
  family: ManualIntakeImportFamily;
  format: ManualIntakeImportFormat;
  safeFilename: string;
}

interface FileGateFailure {
  success: false;
  family: ManualIntakeImportFamily;
  safeFilename: string;
  errors: ManualIntakeFileImportError[];
}

export type ManualIntakeFileGateResult = FileGateSuccess | FileGateFailure;

interface CsvPosition {
  line: number;
  column: number;
}

interface CsvRecord {
  fields: string[];
  fieldStarts: CsvPosition[];
  physicalStartLine: number;
}

interface CsvLexSuccess {
  success: true;
  records: CsvRecord[];
}

interface CsvLexFailure {
  success: false;
  line: number;
  column: number;
  physicalStartLine: number;
  dataRecordNumber?: number;
}

const COMPETITOR_REQUIRED_HEADERS = [
  "name",
  "genre",
  "platforms",
  "positioning",
  "differentiators",
  "source_label",
  "source_url"
] as const;
const COMPETITOR_KNOWN_HEADERS = new Set<string>([
  ...COMPETITOR_REQUIRED_HEADERS,
  "source_type"
]);
const FEEDBACK_REQUIRED_HEADERS = ["source_label", "feedback"] as const;
const FEEDBACK_KNOWN_HEADERS = new Set<string>([
  ...FEEDBACK_REQUIRED_HEADERS,
  "source_url",
  "source_type"
]);
const EMPTY_NOTES = {
  provenance_note: "",
  boundary_reuse_note: "",
  review_note: "",
  decision_reason: ""
} as const;

function familyLabel(family: ManualIntakeImportFamily): string {
  return family === "competitor" ? "Competitor" : "Feedback";
}

export function safeManualIntakeFilename(filename: string): string {
  const leaf = filename.replaceAll("\\", "/").split("/").at(-1) ?? "";
  return leaf.replace(/\s+/g, " ").trim() || "Selected file";
}

function importError(
  family: ManualIntakeImportFamily,
  safeFilename: string,
  code: ManualIntakeFileImportErrorCode,
  message: string,
  location: Partial<Pick<
    ManualIntakeFileImportError,
    "physicalLine" | "column" | "dataRecordNumber" | "field"
  >> = {}
): ManualIntakeFileImportError {
  return {
    code,
    family,
    safeFilename,
    message: `${safeFilename}: ${message}`,
    ...location
  };
}

function failure<T>(
  family: ManualIntakeImportFamily,
  safeFilename: string,
  errors: ManualIntakeFileImportError[]
): ManualIntakeFileImportResult<T> {
  return {
    success: false,
    family,
    safeFilename,
    records: [],
    warnings: [],
    errors
  };
}

export function validateManualIntakeFileMetadata(
  file: FileMetadata,
  family: ManualIntakeImportFamily
): ManualIntakeFileGateResult {
  const safeFilename = safeManualIntakeFilename(file.name);
  const finalDot = safeFilename.lastIndexOf(".");
  const extension = finalDot >= 0 ? safeFilename.slice(finalDot).toLowerCase() : "";
  const accepted = family === "competitor"
    ? extension === ".csv"
    : extension === ".txt" || extension === ".csv";

  if (!accepted) {
    const expected = family === "competitor" ? ".csv" : ".txt or .csv";
    return {
      success: false,
      family,
      safeFilename,
      errors: [importError(
        family,
        safeFilename,
        "unsupported_extension",
        `${familyLabel(family)} candidate import requires a final ${expected} filename suffix.`
      )]
    };
  }
  if (file.size === 0) {
    return {
      success: false,
      family,
      safeFilename,
      errors: [importError(
        family,
        safeFilename,
        "empty_file",
        `${familyLabel(family)} candidate import requires a non-empty file.`
      )]
    };
  }
  if (file.size > MANUAL_INTAKE_IMPORT_MAX_BYTES) {
    return {
      success: false,
      family,
      safeFilename,
      errors: [importError(
        family,
        safeFilename,
        "oversized_file",
        `The selected file exceeds the ${MANUAL_INTAKE_IMPORT_MAX_BYTES}-byte limit.`
      )]
    };
  }
  return {
    success: true,
    family,
    format: extension === ".txt" ? "txt" : "csv",
    safeFilename
  };
}

export type ManualIntakeUtf8DecodeResult =
  | { success: true; text: string }
  | { success: false };

export function decodeManualIntakeUtf8(bytes: Uint8Array): ManualIntakeUtf8DecodeResult {
  const hasLeadingBom =
    bytes.length >= 3 && bytes[0] === 0xef && bytes[1] === 0xbb && bytes[2] === 0xbf;
  const content = hasLeadingBom ? bytes.subarray(3) : bytes;
  try {
    return {
      success: true,
      text: new TextDecoder("utf-8", { fatal: true, ignoreBOM: true }).decode(content)
    };
  } catch {
    return { success: false };
  }
}

function lexCsv(text: string): CsvLexSuccess | CsvLexFailure {
  const records: CsvRecord[] = [];
  let fields: string[] = [];
  let fieldStarts: CsvPosition[] = [];
  let field = "";
  let fieldStart: CsvPosition = { line: 1, column: 1 };
  let recordStartLine = 1;
  let line = 1;
  let column = 1;
  let index = 0;
  let inQuotes = false;
  let afterClosingQuote = false;
  let atFieldStart = true;
  let recordTouched = false;

  function pushField(): void {
    fields.push(field);
    fieldStarts.push(fieldStart);
    field = "";
  }

  function pushRecord(): void {
    pushField();
    records.push({ fields, fieldStarts, physicalStartLine: recordStartLine });
    fields = [];
    fieldStarts = [];
    fieldStart = { line, column };
    atFieldStart = true;
    recordTouched = false;
  }

  function advanceNewline(length: 1 | 2): void {
    index += length;
    line += 1;
    column = 1;
    recordStartLine = line;
    fieldStart = { line, column };
  }

  while (index < text.length) {
    const character = text[index];
    const isCrLf = character === "\r" && text[index + 1] === "\n";
    const isNewline = character === "\r" || character === "\n";

    if (inQuotes) {
      if (character === '"') {
        if (text[index + 1] === '"') {
          field += '"';
          index += 2;
          column += 2;
        } else {
          inQuotes = false;
          afterClosingQuote = true;
          index += 1;
          column += 1;
        }
      } else if (isNewline) {
        field += isCrLf ? "\r\n" : character;
        index += isCrLf ? 2 : 1;
        line += 1;
        column = 1;
      } else {
        field += character;
        index += 1;
        column += 1;
      }
      continue;
    }

    if (afterClosingQuote) {
      if (character === ",") {
        pushField();
        index += 1;
        column += 1;
        fieldStart = { line, column };
        atFieldStart = true;
        afterClosingQuote = false;
        recordTouched = true;
        continue;
      }
      if (isNewline) {
        pushRecord();
        afterClosingQuote = false;
        advanceNewline(isCrLf ? 2 : 1);
        continue;
      }
      return {
        success: false,
        line,
        column,
        physicalStartLine: recordStartLine,
        dataRecordNumber: records.length === 0 ? undefined : records.length
      };
    }

    if (character === '"') {
      if (!atFieldStart) {
        return {
          success: false,
          line,
          column,
          physicalStartLine: recordStartLine,
          dataRecordNumber: records.length === 0 ? undefined : records.length
        };
      }
      inQuotes = true;
      atFieldStart = false;
      recordTouched = true;
      index += 1;
      column += 1;
      continue;
    }
    if (character === ",") {
      pushField();
      index += 1;
      column += 1;
      fieldStart = { line, column };
      atFieldStart = true;
      recordTouched = true;
      continue;
    }
    if (isNewline) {
      pushRecord();
      advanceNewline(isCrLf ? 2 : 1);
      continue;
    }

    field += character;
    atFieldStart = false;
    recordTouched = true;
    index += 1;
    column += 1;
  }

  if (inQuotes) {
    return {
      success: false,
      line,
      column,
      physicalStartLine: recordStartLine,
      dataRecordNumber: records.length === 0 ? undefined : records.length
    };
  }
  if (recordTouched || fields.length > 0 || field !== "" || afterClosingQuote) {
    pushRecord();
  }
  return { success: true, records };
}

function recordLocation(
  record: CsvRecord,
  dataRecordNumber: number,
  field?: string,
  fieldIndex?: number
): Pick<
  ManualIntakeFileImportError,
  "physicalLine" | "column" | "dataRecordNumber" | "field"
> {
  const position = fieldIndex === undefined
    ? { line: record.physicalStartLine, column: 1 }
    : record.fieldStarts[fieldIndex] ?? { line: record.physicalStartLine, column: 1 };
  return {
    physicalLine: position.line,
    column: position.column,
    dataRecordNumber,
    ...(field ? { field } : {})
  };
}

function validateCsvHeader(
  family: ManualIntakeImportFamily,
  safeFilename: string,
  header: CsvRecord,
  requiredHeaders: readonly string[],
  knownHeaders: ReadonlySet<string>
): {
  indexes: Map<string, number>;
  errors: ManualIntakeFileImportError[];
  warnings: ManualIntakeFileImportWarning[];
} {
  const indexes = new Map<string, number>();
  const errors: ManualIntakeFileImportError[] = [];

  header.fields.forEach((name, index) => {
    const position = header.fieldStarts[index] ?? { line: header.physicalStartLine, column: 1 };
    if (name.trim() === "") {
      errors.push(importError(
        family,
        safeFilename,
        "blank_header",
        "CSV header cells cannot be empty or whitespace-only.",
        { physicalLine: position.line, column: position.column }
      ));
      return;
    }
    if (indexes.has(name)) {
      errors.push(importError(
        family,
        safeFilename,
        "duplicate_header",
        "CSV header names must be unique.",
        { physicalLine: position.line, column: position.column }
      ));
      return;
    }
    indexes.set(name, index);
  });

  for (const required of requiredHeaders) {
    if (!indexes.has(required)) {
      errors.push(importError(
        family,
        safeFilename,
        "missing_required_header",
        `CSV is missing the required ${required} header.`,
        { physicalLine: header.physicalStartLine, column: 1, field: required }
      ));
    }
  }

  const unknownColumnCount = header.fields.filter((name) =>
    name.trim() !== "" && !knownHeaders.has(name)
  ).length;
  const warnings: ManualIntakeFileImportWarning[] = unknownColumnCount === 0 ? [] : [{
    code: "unknown_columns",
    message: `${unknownColumnCount} unknown CSV column${unknownColumnCount === 1 ? " was" : "s were"} ignored.`,
    unknownColumnCount
  }];
  return { indexes, errors, warnings };
}

function requiredCsvValue(
  family: ManualIntakeImportFamily,
  safeFilename: string,
  record: CsvRecord,
  dataRecordNumber: number,
  indexes: Map<string, number>,
  field: string,
  errors: ManualIntakeFileImportError[]
): string {
  const index = indexes.get(field);
  const value = index === undefined ? "" : record.fields[index].trim();
  if (!value) {
    errors.push(importError(
      family,
      safeFilename,
      "empty_required_field",
      `CSV data record ${dataRecordNumber} requires ${field}.`,
      recordLocation(record, dataRecordNumber, field, index)
    ));
  }
  return value;
}

function multiValueCsvField(
  family: ManualIntakeImportFamily,
  safeFilename: string,
  record: CsvRecord,
  dataRecordNumber: number,
  indexes: Map<string, number>,
  field: "platforms" | "differentiators",
  errors: ManualIntakeFileImportError[]
): string {
  const index = indexes.get(field);
  const values = (index === undefined ? "" : record.fields[index])
    .split(";")
    .map((item) => item.trim())
    .filter(Boolean);
  if (values.length === 0) {
    errors.push(importError(
      family,
      safeFilename,
      "empty_multi_value",
      `CSV data record ${dataRecordNumber} requires at least one ${field} value.`,
      recordLocation(record, dataRecordNumber, field, index)
    ));
  }
  return values.join("\n");
}

function parseCsvRecords<T>(
  text: string,
  family: ManualIntakeImportFamily,
  safeFilename: string,
  requiredHeaders: readonly string[],
  knownHeaders: ReadonlySet<string>,
  maxRecords: number,
  mapRecord: (
    record: CsvRecord,
    dataRecordNumber: number,
    indexes: Map<string, number>,
    errors: ManualIntakeFileImportError[]
  ) => T
): ManualIntakeFileImportResult<T> {
  const lexed = lexCsv(text);
  if (!lexed.success) {
    return failure(family, safeFilename, [importError(
      family,
      safeFilename,
      "malformed_csv",
      `CSV quoting is malformed at physical line ${lexed.line}, column ${lexed.column}.`,
      {
        physicalLine: lexed.line,
        column: lexed.column,
        ...(lexed.dataRecordNumber === undefined
          ? {}
          : { dataRecordNumber: lexed.dataRecordNumber })
      }
    )]);
  }
  if (lexed.records.length === 0) {
    return failure(family, safeFilename, [importError(
      family,
      safeFilename,
      "missing_header",
      "CSV requires a header record."
    )]);
  }

  const header = lexed.records[0];
  const headerValidation = validateCsvHeader(
    family,
    safeFilename,
    header,
    requiredHeaders,
    knownHeaders
  );
  const errors = [...headerValidation.errors];
  const parsedRecords: T[] = [];
  let nonblankRecordCount = 0;
  const canMap = headerValidation.errors.length === 0;

  lexed.records.slice(1).forEach((record, index) => {
    const dataRecordNumber = index + 1;
    if (record.fields.every((value) => value.trim() === "")) return;
    nonblankRecordCount += 1;
    if (nonblankRecordCount === maxRecords + 1) {
      errors.push(importError(
        family,
        safeFilename,
        "record_limit",
        `${familyLabel(family)} candidate import accepts at most ${maxRecords} nonblank records.`,
        recordLocation(record, dataRecordNumber)
      ));
    }
    if (record.fields.length !== header.fields.length) {
      errors.push(importError(
        family,
        safeFilename,
        "field_count",
        `CSV data record ${dataRecordNumber} must contain exactly ${header.fields.length} fields.`,
        recordLocation(record, dataRecordNumber)
      ));
      return;
    }
    if (!canMap) return;
    const rowErrorStart = errors.length;
    const mapped = mapRecord(
      record,
      dataRecordNumber,
      headerValidation.indexes,
      errors
    );
    if (errors.length === rowErrorStart) parsedRecords.push(mapped);
  });

  if (nonblankRecordCount === 0) {
    errors.push(importError(
      family,
      safeFilename,
      "no_records",
      `${familyLabel(family)} candidate import requires at least one nonblank data record.`
    ));
  }
  if (errors.length > 0) return failure(family, safeFilename, errors);
  return {
    success: true,
    family,
    format: "csv",
    safeFilename,
    records: parsedRecords,
    warnings: headerValidation.warnings
  };
}

export function parseCompetitorCandidateCsv(
  text: string,
  safeFilename = "Selected file"
): ManualIntakeFileImportResult<CompetitorCandidateImportRecord> {
  return parseCsvRecords(
    text,
    "competitor",
    safeFilename,
    COMPETITOR_REQUIRED_HEADERS,
    COMPETITOR_KNOWN_HEADERS,
    MANUAL_INTAKE_COMPETITOR_IMPORT_MAX_RECORDS,
    (record, dataRecordNumber, indexes, errors) => {
      const name = requiredCsvValue(
        "competitor", safeFilename, record, dataRecordNumber, indexes, "name", errors
      );
      const genre = requiredCsvValue(
        "competitor", safeFilename, record, dataRecordNumber, indexes, "genre", errors
      );
      const platforms = multiValueCsvField(
        "competitor", safeFilename, record, dataRecordNumber, indexes, "platforms", errors
      );
      const positioning = requiredCsvValue(
        "competitor", safeFilename, record, dataRecordNumber, indexes, "positioning", errors
      );
      const differentiators = multiValueCsvField(
        "competitor",
        safeFilename,
        record,
        dataRecordNumber,
        indexes,
        "differentiators",
        errors
      );
      const sourceLabel = requiredCsvValue(
        "competitor", safeFilename, record, dataRecordNumber, indexes, "source_label", errors
      );
      const sourceUrl = requiredCsvValue(
        "competitor", safeFilename, record, dataRecordNumber, indexes, "source_url", errors
      );
      const sourceTypeIndex = indexes.get("source_type");
      return {
        review_state: "candidate",
        name,
        genre,
        platforms,
        positioning,
        differentiators,
        source_label: sourceLabel,
        source_url: sourceUrl,
        source_type: sourceTypeIndex === undefined
          ? ""
          : record.fields[sourceTypeIndex].trim(),
        ...EMPTY_NOTES
      };
    }
  );
}

export function parseFeedbackCandidateCsv(
  text: string,
  safeFilename = "Selected file"
): ManualIntakeFileImportResult<FeedbackCandidateImportRecord> {
  return parseCsvRecords(
    text,
    "feedback",
    safeFilename,
    FEEDBACK_REQUIRED_HEADERS,
    FEEDBACK_KNOWN_HEADERS,
    MANUAL_INTAKE_FEEDBACK_IMPORT_MAX_RECORDS,
    (record, dataRecordNumber, indexes, errors) => {
      const sourceLabel = requiredCsvValue(
        "feedback", safeFilename, record, dataRecordNumber, indexes, "source_label", errors
      );
      const feedbackText = requiredCsvValue(
        "feedback", safeFilename, record, dataRecordNumber, indexes, "feedback", errors
      );
      const sourceUrlIndex = indexes.get("source_url");
      const sourceTypeIndex = indexes.get("source_type");
      return {
        review_state: "candidate",
        source_label: sourceLabel,
        source_url: sourceUrlIndex === undefined ? "" : record.fields[sourceUrlIndex].trim(),
        source_type: sourceTypeIndex === undefined ? "" : record.fields[sourceTypeIndex].trim(),
        feedback: feedbackText,
        ...EMPTY_NOTES
      };
    }
  );
}

export function parseFeedbackCandidateTxt(
  text: string,
  safeFilename = "Selected file"
): ManualIntakeFileImportResult<FeedbackCandidateImportRecord> {
  const errors: ManualIntakeFileImportError[] = [];
  const records: FeedbackCandidateImportRecord[] = [];
  let nonblankRecordCount = 0;

  text.split(/\r\n|\n|\r/).forEach((rawLine, index) => {
    if (rawLine.trim() === "") return;
    nonblankRecordCount += 1;
    const location = {
      physicalLine: index + 1,
      column: 1,
      dataRecordNumber: nonblankRecordCount
    };
    if (nonblankRecordCount === MANUAL_INTAKE_FEEDBACK_IMPORT_MAX_RECORDS + 1) {
      errors.push(importError(
        "feedback",
        safeFilename,
        "record_limit",
        `Feedback candidate import accepts at most ${MANUAL_INTAKE_FEEDBACK_IMPORT_MAX_RECORDS} nonblank records.`,
        location
      ));
    }
    const tabIndex = rawLine.indexOf("\t");
    if (tabIndex < 0) {
      errors.push(importError(
        "feedback",
        safeFilename,
        "missing_tab",
        `TXT data record ${nonblankRecordCount} requires one tab between source label and feedback.`,
        location
      ));
      return;
    }
    const sourceLabel = rawLine.slice(0, tabIndex).trim();
    const feedbackText = rawLine.slice(tabIndex + 1).trim();
    const rowErrorStart = errors.length;
    if (!sourceLabel) {
      errors.push(importError(
        "feedback",
        safeFilename,
        "empty_required_field",
        `TXT data record ${nonblankRecordCount} requires source_label.`,
        { ...location, field: "source_label" }
      ));
    }
    if (!feedbackText) {
      errors.push(importError(
        "feedback",
        safeFilename,
        "empty_required_field",
        `TXT data record ${nonblankRecordCount} requires feedback.`,
        { ...location, column: tabIndex + 2, field: "feedback" }
      ));
    }
    if (errors.length === rowErrorStart) {
      records.push({
        review_state: "candidate",
        source_label: sourceLabel,
        source_url: "",
        source_type: "",
        feedback: feedbackText,
        ...EMPTY_NOTES
      });
    }
  });

  if (nonblankRecordCount === 0) {
    errors.push(importError(
      "feedback",
      safeFilename,
      "no_records",
      "Feedback candidate import requires at least one nonblank TXT record."
    ));
  }
  if (errors.length > 0) return failure("feedback", safeFilename, errors);
  return {
    success: true,
    family: "feedback",
    format: "txt",
    safeFilename,
    records,
    warnings: []
  };
}

async function readCandidateFile<T>(
  file: File,
  family: ManualIntakeImportFamily,
  parse: (
    text: string,
    format: ManualIntakeImportFormat,
    safeFilename: string
  ) => ManualIntakeFileImportResult<T>
): Promise<ManualIntakeFileImportResult<T>> {
  const gate = validateManualIntakeFileMetadata(file, family);
  if (!gate.success) return failure(family, gate.safeFilename, gate.errors);

  let bytes: Uint8Array;
  try {
    bytes = new Uint8Array(await file.arrayBuffer());
  } catch {
    return failure(family, gate.safeFilename, [importError(
      family,
      gate.safeFilename,
      "read_failure",
      "The selected file could not be read locally."
    )]);
  }

  const decoded = decodeManualIntakeUtf8(bytes);
  if (!decoded.success) {
    return failure(family, gate.safeFilename, [importError(
      family,
      gate.safeFilename,
      "invalid_utf8",
      "The selected file must use strict UTF-8 encoding."
    )]);
  }
  return parse(decoded.text, gate.format, gate.safeFilename);
}

export function readCompetitorCandidateFile(
  file: File
): Promise<ManualIntakeFileImportResult<CompetitorCandidateImportRecord>> {
  return readCandidateFile(
    file,
    "competitor",
    (text, _format, safeFilename) => parseCompetitorCandidateCsv(text, safeFilename)
  );
}

export function readFeedbackCandidateFile(
  file: File
): Promise<ManualIntakeFileImportResult<FeedbackCandidateImportRecord>> {
  return readCandidateFile(
    file,
    "feedback",
    (text, format, safeFilename) => format === "csv"
      ? parseFeedbackCandidateCsv(text, safeFilename)
      : parseFeedbackCandidateTxt(text, safeFilename)
  );
}
