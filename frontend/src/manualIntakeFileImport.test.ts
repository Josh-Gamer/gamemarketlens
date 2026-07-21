import { describe, expect, it, vi } from "vitest";

import {
  createCompetitorCandidate,
  createFeedbackCandidate,
  serializeApprovedCompetitors,
  serializeApprovedFeedback
} from "./manualIntake";
import {
  MANUAL_INTAKE_COMPETITOR_IMPORT_MAX_RECORDS,
  MANUAL_INTAKE_FEEDBACK_IMPORT_MAX_RECORDS,
  MANUAL_INTAKE_IMPORT_MAX_BYTES,
  decodeManualIntakeUtf8,
  parseCompetitorCandidateCsv,
  parseFeedbackCandidateCsv,
  parseFeedbackCandidateTxt,
  readCompetitorCandidateFile,
  readFeedbackCandidateFile,
  safeManualIntakeFilename,
  validateManualIntakeFileMetadata
} from "./manualIntakeFileImport";

const competitorHeader =
  "name,genre,platforms,positioning,differentiators,source_label,source_url,source_type";
const competitorRow =
  "Synthetic Rival,Action roguelike,PC; Console,Fast runs,Responsive combat; Route variety,Synthetic source,https://example.com/rival,store page";

function bytes(value: string): Uint8Array {
  return new TextEncoder().encode(value);
}

function readableFile(
  value: string | Uint8Array,
  name: string,
  type = "application/octet-stream"
): File {
  const payload = typeof value === "string" ? bytes(value) : value;
  const arrayBuffer = payload.buffer.slice(
    payload.byteOffset,
    payload.byteOffset + payload.byteLength
  ) as ArrayBuffer;
  const file = new File([arrayBuffer], name, { type });
  Object.defineProperty(file, "arrayBuffer", {
    configurable: true,
    value: vi.fn(async () => arrayBuffer.slice(0))
  });
  return file;
}

function expectFailureCode(
  result: ReturnType<typeof parseCompetitorCandidateCsv>,
  code: string
): void {
  expect(result.success).toBe(false);
  if (result.success) throw new Error("Expected a failed import result");
  expect(result.records).toEqual([]);
  expect(result.errors.map((error) => error.code)).toContain(code);
}

describe("Manual Intake candidate file gate and UTF-8 decode", () => {
  it("accepts only the family extensions, final suffix case-insensitively, while MIME stays advisory", () => {
    expect(validateManualIntakeFileMetadata(
      { name: "rivals.CsV", size: 1, type: "text/plain" },
      "competitor"
    )).toMatchObject({ success: true, format: "csv", safeFilename: "rivals.CsV" });
    expect(validateManualIntakeFileMetadata(
      { name: "notes.TxT", size: 1, type: "application/pdf" },
      "feedback"
    )).toMatchObject({ success: true, format: "txt" });
    expect(validateManualIntakeFileMetadata(
      { name: "notes.CSV", size: 1, type: "" },
      "feedback"
    )).toMatchObject({ success: true, format: "csv" });
    expect(validateManualIntakeFileMetadata(
      { name: "rivals.csv.txt", size: 1, type: "text/csv" },
      "competitor"
    )).toMatchObject({ success: false });
    expect(validateManualIntakeFileMetadata(
      { name: "notes.json", size: 1, type: "text/plain" },
      "feedback"
    )).toMatchObject({ success: false });
  });

  it("sanitizes leaf filenames, collapses whitespace, and uses the empty fallback", () => {
    expect(safeManualIntakeFilename("C:\\private\\folder\\  long   rival.csv  "))
      .toBe("long rival.csv");
    expect(safeManualIntakeFilename("/tmp/feedback.csv")).toBe("feedback.csv");
    expect(safeManualIntakeFilename("   ")).toBe("Selected file");
    const result = validateManualIntakeFileMetadata(
      { name: "   ", size: 1, type: "" },
      "competitor"
    );
    expect(result).toMatchObject({ success: false, safeFilename: "Selected file" });
  });

  it("rejects zero bytes and 1 MiB plus one while accepting exactly 1 MiB before reading", () => {
    expect(validateManualIntakeFileMetadata(
      { name: "rivals.csv", size: 0, type: "" },
      "competitor"
    )).toMatchObject({ success: false, errors: [{ code: "empty_file" }] });
    expect(validateManualIntakeFileMetadata(
      { name: "rivals.csv", size: MANUAL_INTAKE_IMPORT_MAX_BYTES, type: "" },
      "competitor"
    )).toMatchObject({ success: true });
    expect(validateManualIntakeFileMetadata(
      { name: "rivals.csv", size: MANUAL_INTAKE_IMPORT_MAX_BYTES + 1, type: "" },
      "competitor"
    )).toMatchObject({ success: false, errors: [{ code: "oversized_file" }] });
  });

  it("decodes strict UTF-8, removes at most one byte-zero BOM, and has no fallback", () => {
    expect(decodeManualIntakeUtf8(bytes("alpha\r\nbeta\ngamma\rdelta")))
      .toEqual({ success: true, text: "alpha\r\nbeta\ngamma\rdelta" });
    expect(decodeManualIntakeUtf8(new Uint8Array([0xef, 0xbb, 0xbf, ...bytes("alpha")])))
      .toEqual({ success: true, text: "alpha" });
    expect(decodeManualIntakeUtf8(new Uint8Array([
      0xef, 0xbb, 0xbf, 0xef, 0xbb, 0xbf, ...bytes("alpha")
    ]))).toEqual({ success: true, text: "\ufeffalpha" });
    expect(decodeManualIntakeUtf8(new Uint8Array([0xc3, 0x28])))
      .toEqual({ success: false });
  });

  it("returns a controlled read failure without attempting a parser fallback", async () => {
    const file = {
      name: "rivals.csv",
      size: 1,
      type: "text/csv",
      arrayBuffer: vi.fn().mockRejectedValue(new Error("PRIVATE_CONTENT"))
    } as unknown as File;
    const result = await readCompetitorCandidateFile(file);
    expect(result).toMatchObject({ success: false, errors: [{ code: "read_failure" }] });
    expect(JSON.stringify(result)).not.toContain("PRIVATE_CONTENT");
    expect(file.arrayBuffer).toHaveBeenCalledOnce();
  });

  it("reads bytes only after metadata passes and rejects invalid UTF-8 atomically", async () => {
    const invalid = readableFile(new Uint8Array([0xc3, 0x28]), "feedback.txt");
    const result = await readFeedbackCandidateFile(invalid);
    expect(result).toMatchObject({ success: false, records: [], errors: [{ code: "invalid_utf8" }] });
    expect(invalid.arrayBuffer).toHaveBeenCalledOnce();

    const oversized = {
      name: "feedback.txt",
      size: MANUAL_INTAKE_IMPORT_MAX_BYTES + 1,
      type: "",
      arrayBuffer: vi.fn()
    } as unknown as File;
    expect(await readFeedbackCandidateFile(oversized)).toMatchObject({
      success: false,
      errors: [{ code: "oversized_file" }]
    });
    expect(oversized.arrayBuffer).not.toHaveBeenCalled();
  });
});

describe("Manual Intake competitor CSV import parser", () => {
  it("maps the canonical generated header and Candidate defaults without an ID", () => {
    const result = parseCompetitorCandidateCsv(`${competitorHeader}\r\n${competitorRow}\r\n`);
    expect(result.success).toBe(true);
    if (!result.success) throw new Error("Expected competitor parse success");
    expect(result.records).toEqual([{
      review_state: "candidate",
      name: "Synthetic Rival",
      genre: "Action roguelike",
      platforms: "PC\nConsole",
      positioning: "Fast runs",
      differentiators: "Responsive combat\nRoute variety",
      source_label: "Synthetic source",
      source_url: "https://example.com/rival",
      source_type: "store page",
      provenance_note: "",
      boundary_reuse_note: "",
      review_note: "",
      decision_reason: ""
    }]);
    expect(result.records[0]).not.toHaveProperty("id");
  });

  it("accepts reordered headers, missing optional source_type, and an inert URL", () => {
    const result = parseCompetitorCandidateCsv([
      "source_url,name,differentiators,positioning,platforms,source_label,genre",
      "not a validated URL,Rival,B; A,Position,Console; PC,Label,Genre"
    ].join("\n"));
    expect(result.success).toBe(true);
    if (!result.success) throw new Error("Expected reordered parse success");
    expect(result.records[0]).toMatchObject({
      name: "Rival",
      platforms: "Console\nPC",
      differentiators: "B\nA",
      source_url: "not a validated URL",
      source_type: ""
    });
  });

  it("ignores unknown unique columns with a nonblocking warning and no mapped leakage", () => {
    const result = parseCompetitorCandidateCsv([
      `${competitorHeader},private_unknown`,
      `${competitorRow},DO_NOT_PERSIST`
    ].join("\n"));
    expect(result.success).toBe(true);
    if (!result.success) throw new Error("Expected unknown-column parse success");
    expect(result.warnings).toEqual([{
      code: "unknown_columns",
      message: "1 unknown CSV column was ignored.",
      unknownColumnCount: 1
    }]);
    expect(JSON.stringify(result.records)).not.toContain("DO_NOT_PERSIST");
  });

  it("supports quoted commas, doubled quotes, and embedded LF, CR, and CRLF", () => {
    for (const [newline, expected] of [["\n", "Line one\nLine two"], ["\r", "Line one\rLine two"], ["\r\n", "Line one\r\nLine two"]]) {
      const result = parseCompetitorCandidateCsv([
        competitorHeader,
        `"Rival, One",Genre,PC,"Line one${newline}Line two","Quote ""A""; Quote B",Label,URL,Type`
      ].join("\r\n"));
      expect(result.success).toBe(true);
      if (!result.success) throw new Error("Expected quoted parse success");
      expect(result.records[0]).toMatchObject({
        name: "Rival, One",
        positioning: expected,
        differentiators: 'Quote "A"\nQuote B'
      });
    }
  });

  it("accepts CRLF, LF, and CR record boundaries plus a final record without newline", () => {
    for (const newline of ["\r\n", "\n", "\r"]) {
      const result = parseCompetitorCandidateCsv(`${competitorHeader}${newline}${competitorRow}`);
      expect(result.success).toBe(true);
    }
  });

  it("skips blank records and trailing blanks without counting them toward the cap", () => {
    const result = parseCompetitorCandidateCsv(
      `${competitorHeader}\n\n, , , , , , , \n${competitorRow}\n\n`
    );
    expect(result.success).toBe(true);
    if (!result.success) throw new Error("Expected blank-record parse success");
    expect(result.records).toHaveLength(1);
  });

  it("rejects missing, duplicate, duplicate unknown, blank, and whitespace header cells", () => {
    const cases: Array<[string, string]> = [
      [competitorHeader.replace(",source_url", ""), "missing_required_header"],
      [`${competitorHeader},name`, "duplicate_header"],
      [`${competitorHeader},extra,extra`, "duplicate_header"],
      [`${competitorHeader},`, "blank_header"],
      [`${competitorHeader},   `, "blank_header"]
    ];
    for (const [header, code] of cases) {
      expectFailureCode(parseCompetitorCandidateCsv(`${header}\n${competitorRow}`), code);
    }
  });

  it("rejects header-only and empty documents", () => {
    expectFailureCode(parseCompetitorCandidateCsv(competitorHeader), "no_records");
    expectFailureCode(parseCompetitorCandidateCsv(""), "missing_header");
  });

  it("rejects unclosed quotes, stray quotes, and content after closing quotes with locations", () => {
    const malformed = [
      `${competitorHeader}\n"Rival,Genre,PC,Position,A,Label,URL,Type`,
      `${competitorHeader}\nRi"val,Genre,PC,Position,A,Label,URL,Type`,
      `${competitorHeader}\n"Rival"x,Genre,PC,Position,A,Label,URL,Type`
    ];
    for (const value of malformed) {
      const result = parseCompetitorCandidateCsv(value, "safe.csv");
      expect(result.success).toBe(false);
      if (result.success) throw new Error("Expected malformed CSV failure");
      expect(result.records).toEqual([]);
      expect(result.errors[0]).toMatchObject({
        code: "malformed_csv",
        safeFilename: "safe.csv",
        dataRecordNumber: 1
      });
      expect(result.errors[0].physicalLine).toBeGreaterThanOrEqual(2);
      expect(result.errors[0].column).toBeGreaterThanOrEqual(1);
    }
  });

  it("rejects fewer and more fields while processing the complete file atomically", () => {
    const result = parseCompetitorCandidateCsv([
      competitorHeader,
      "Too few,Genre,PC,Position,A,Label,URL",
      `${competitorRow},too-many`
    ].join("\n"));
    expect(result.success).toBe(false);
    if (result.success) throw new Error("Expected field-count failure");
    expect(result.records).toEqual([]);
    expect(result.errors.filter((error) => error.code === "field_count")).toHaveLength(2);
  });

  it("reports every required value and semicolon-only list error without echoing supplied values", () => {
    const privateValue = "PRIVATE_FEEDBACK_OR_URL";
    const result = parseCompetitorCandidateCsv([
      competitorHeader,
      ` , , ; , , ; , ,${privateValue}, `
    ].join("\n"));
    expect(result.success).toBe(false);
    if (result.success) throw new Error("Expected required-value failure");
    expect(result.records).toEqual([]);
    expect(result.errors.map((error) => error.field)).toEqual(expect.arrayContaining([
      "name", "genre", "platforms", "positioning", "differentiators", "source_label"
    ]));
    expect(JSON.stringify(result.errors)).not.toContain(privateValue);
  });

  it("preserves file order, duplicate records, and duplicate list items", () => {
    const duplicate = competitorRow.replace("PC; Console", "PC; PC; Console");
    const result = parseCompetitorCandidateCsv([
      competitorHeader,
      duplicate,
      duplicate
    ].join("\n"));
    expect(result.success).toBe(true);
    if (!result.success) throw new Error("Expected duplicate preservation");
    expect(result.records).toHaveLength(2);
    expect(result.records[0]).toEqual(result.records[1]);
    expect(result.records[0].platforms).toBe("PC\nPC\nConsole");
  });

  it("accepts 25 nonblank records and rejects the 26th without partial records", () => {
    const accepted = parseCompetitorCandidateCsv([
      competitorHeader,
      ...Array.from(
        { length: MANUAL_INTAKE_COMPETITOR_IMPORT_MAX_RECORDS },
        (_, index) => competitorRow.replace("Synthetic Rival", `Rival ${index + 1}`)
      )
    ].join("\n"));
    expect(accepted.success).toBe(true);
    if (!accepted.success) throw new Error("Expected 25 records");
    expect(accepted.records).toHaveLength(25);

    const rejected = parseCompetitorCandidateCsv([
      competitorHeader,
      ...Array.from({ length: 26 }, () => competitorRow)
    ].join("\n"));
    expectFailureCode(rejected, "record_limit");
  });
});

describe("Manual Intake feedback TXT and CSV import parsers", () => {
  it("splits TXT on the first tab, preserves later tabs, trims edges, and defaults metadata", () => {
    const result = parseFeedbackCandidateTxt(" Source A \t Feedback\twith later tab ");
    expect(result.success).toBe(true);
    if (!result.success) throw new Error("Expected TXT parse success");
    expect(result.records).toEqual([{
      review_state: "candidate",
      source_label: "Source A",
      source_url: "",
      source_type: "",
      feedback: "Feedback\twith later tab",
      provenance_note: "",
      boundary_reuse_note: "",
      review_note: "",
      decision_reason: ""
    }]);
    expect(result.records[0]).not.toHaveProperty("id");
  });

  it("accepts TXT LF, CRLF, and CR boundaries, skips blanks, and preserves order/duplicates", () => {
    for (const newline of ["\n", "\r\n", "\r"]) {
      const result = parseFeedbackCandidateTxt([
        "Source A\tFeedback A",
        " ",
        "Source A\tFeedback A",
        "Source B\tFeedback B"
      ].join(newline));
      expect(result.success).toBe(true);
      if (!result.success) throw new Error("Expected TXT boundary success");
      expect(result.records.map((record) => record.feedback))
        .toEqual(["Feedback A", "Feedback A", "Feedback B"]);
    }
  });

  it("rejects missing tabs, empty labels, empty feedback, and unsupported multiline continuation", () => {
    const result = parseFeedbackCandidateTxt([
      "continuation without its own tab",
      "\tFeedback",
      "Source\t ",
      "Source\tFirst line",
      "second line"
    ].join("\n"));
    expect(result.success).toBe(false);
    if (result.success) throw new Error("Expected TXT validation failure");
    expect(result.records).toEqual([]);
    expect(result.errors.map((error) => error.code)).toEqual(expect.arrayContaining([
      "missing_tab", "empty_required_field"
    ]));
    expect(result.errors.map((error) => error.physicalLine)).toEqual(expect.arrayContaining([1, 2, 3, 5]));
  });

  it("accepts 50 TXT records and rejects 51 while retaining later validation", () => {
    const accepted = parseFeedbackCandidateTxt(Array.from(
      { length: MANUAL_INTAKE_FEEDBACK_IMPORT_MAX_RECORDS },
      (_, index) => `Source ${index}\tFeedback ${index}`
    ).join("\n"));
    expect(accepted.success).toBe(true);
    if (!accepted.success) throw new Error("Expected 50 records");
    expect(accepted.records).toHaveLength(50);

    const rejected = parseFeedbackCandidateTxt([
      ...Array.from({ length: 50 }, (_, index) => `Source ${index}\tFeedback ${index}`),
      "Source 51\tFeedback 51",
      "malformed final record"
    ].join("\n"));
    expect(rejected.success).toBe(false);
    if (rejected.success) throw new Error("Expected 51-record rejection");
    expect(rejected.records).toEqual([]);
    expect(rejected.errors.map((error) => error.code)).toEqual(expect.arrayContaining([
      "record_limit", "missing_tab"
    ]));
  });

  it("maps canonical and reordered feedback CSV with optional metadata", () => {
    const canonical = parseFeedbackCandidateCsv([
      "source_label,source_url,source_type,feedback",
      "Source A,https://example.com/a,forum,Feedback A"
    ].join("\n"));
    expect(canonical.success).toBe(true);
    if (!canonical.success) throw new Error("Expected feedback CSV success");
    expect(canonical.records[0]).toMatchObject({
      source_label: "Source A",
      source_url: "https://example.com/a",
      source_type: "forum",
      feedback: "Feedback A"
    });

    const reordered = parseFeedbackCandidateCsv([
      "feedback,source_label",
      "Feedback B,Source B"
    ].join("\n"));
    expect(reordered.success).toBe(true);
    if (!reordered.success) throw new Error("Expected reordered feedback CSV success");
    expect(reordered.records[0]).toMatchObject({ source_url: "", source_type: "" });
  });

  it("supports feedback quoted commas, doubled quotes, embedded newlines, and unknown columns", () => {
    const result = parseFeedbackCandidateCsv([
      "feedback,ignored,source_label,source_url,source_type",
      '"Line one, with comma\r\nLine ""two""",DO_NOT_KEEP,Source,not validated,review'
    ].join("\r\n"));
    expect(result.success).toBe(true);
    if (!result.success) throw new Error("Expected quoted feedback CSV success");
    expect(result.records[0]).toMatchObject({
      feedback: 'Line one, with comma\r\nLine "two"',
      source_url: "not validated",
      source_type: "review"
    });
    expect(result.warnings[0]).toMatchObject({ unknownColumnCount: 1 });
    expect(JSON.stringify(result.records)).not.toContain("DO_NOT_KEEP");
  });

  it("rejects feedback CSV field counts, required values, duplicate headers, and blank headers", () => {
    const cases = [
      "source_label,feedback\nSource",
      "source_label,feedback\nSource,Feedback,Extra",
      "source_label,feedback\n , ",
      "source_label,feedback,feedback\nSource,A,B",
      "source_label,feedback, \nSource,A,B"
    ];
    for (const value of cases) {
      const result = parseFeedbackCandidateCsv(value);
      expect(result.success).toBe(false);
      if (result.success) throw new Error("Expected feedback CSV rejection");
      expect(result.records).toEqual([]);
    }
  });

  it("preserves feedback CSV order/duplicates and enforces the 50/51 boundary", () => {
    const rows = Array.from({ length: 50 }, (_, index) =>
      `Source ${index % 2},Feedback ${index % 2}`
    );
    const accepted = parseFeedbackCandidateCsv([
      "source_label,feedback",
      ...rows
    ].join("\n"));
    expect(accepted.success).toBe(true);
    if (!accepted.success) throw new Error("Expected 50 feedback CSV rows");
    expect(accepted.records).toHaveLength(50);
    expect(accepted.records[0]).toEqual(accepted.records[2]);

    const rejected = parseFeedbackCandidateCsv([
      "source_label,feedback",
      ...rows,
      "Source 51,Feedback 51"
    ].join("\n"));
    expect(rejected.success).toBe(false);
    if (rejected.success) throw new Error("Expected 51 feedback CSV rejection");
    expect(rejected.records).toEqual([]);
    expect(rejected.errors.map((error) => error.code)).toContain("record_limit");
  });
});

describe("Manual Intake generated-file semantic round trip", () => {
  it("re-imports exact generated competitor CSV semantics with CRLF and quoting", async () => {
    const candidate = {
      ...createCompetitorCandidate("competitor-41"),
      review_state: "approved_for_mapping" as const,
      name: 'Rival, "Quoted"',
      genre: "Action roguelike",
      platforms: "PC\nPC\nConsole",
      positioning: "Line one\nLine two",
      differentiators: 'Choice "A"\nChoice B',
      source_label: "Source, label",
      source_url: "https://example.com/rival?a=1,b=2",
      source_type: "store page"
    };
    const generated = serializeApprovedCompetitors([candidate]);
    expect(generated).toContain("\r\n");
    const file = readableFile(generated, "COMPETITORS.CSV", "wrong/type");
    const result = await readCompetitorCandidateFile(file);
    expect(result.success).toBe(true);
    if (!result.success) throw new Error("Expected generated competitor round trip");
    expect(result.records[0]).toMatchObject({
      name: candidate.name,
      genre: candidate.genre,
      platforms: candidate.platforms,
      positioning: candidate.positioning,
      differentiators: candidate.differentiators,
      source_label: candidate.source_label,
      source_url: candidate.source_url,
      source_type: candidate.source_type,
      review_state: "candidate"
    });
  });

  it("re-imports exact generated feedback CSV semantics including optional metadata and multiline text", async () => {
    const candidate = {
      ...createFeedbackCandidate("feedback-19"),
      review_state: "approved_for_mapping" as const,
      source_label: 'Review, "quoted"',
      source_url: "https://example.com/review",
      source_type: "forum note",
      feedback: "Line one\r\nLine two, with comma and \"quote\""
    };
    const generated = serializeApprovedFeedback([candidate]);
    const result = await readFeedbackCandidateFile(
      readableFile(generated, "player_feedback.csv", "text/plain")
    );
    expect(result.success).toBe(true);
    if (!result.success) throw new Error("Expected generated feedback round trip");
    expect(result.records[0]).toMatchObject({
      source_label: candidate.source_label,
      source_url: candidate.source_url,
      source_type: candidate.source_type,
      feedback: candidate.feedback,
      review_state: "candidate"
    });
  });
});
