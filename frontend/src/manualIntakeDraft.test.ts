import { describe, expect, it, vi } from "vitest";

import {
  createCompetitorCandidate,
  createFeedbackCandidate,
  type CompetitorMappingCandidate,
  type FeedbackMappingCandidate
} from "./manualIntake";
import {
  MANUAL_INTAKE_DRAFT_CONTRACT,
  MANUAL_INTAKE_DRAFT_MAX_BYTES,
  MANUAL_INTAKE_DRAFT_STORAGE_KEY,
  MANUAL_INTAKE_DRAFT_VERSION,
  createFirstManualIntakeDraft,
  createUpdatedManualIntakeDraft,
  manualIntakeDraftAuthority,
  manualIntakeDraftContentFromLastIssued,
  manualIntakeDraftMatchesAuthority,
  manualIntakeDraftUtf8ByteLength,
  manualIntakeLastIssuedFromNextSequence,
  parseManualIntakeDraft,
  planManualIntakeSequenceAllocation,
  readManualIntakeDraft,
  removeManualIntakeDraft,
  serializeManualIntakeDraft,
  writeManualIntakeDraft,
  type ManualIntakeDraft,
  type ManualIntakeDraftStorage
} from "./manualIntakeDraft";

const UUID = "123e4567-e89b-42d3-a456-426614174000";
const CREATED_AT = "2026-07-20T01:02:03.000Z";
const UPDATED_AT = "2026-07-20T02:03:04.000Z";

function competitor(id = "competitor-3"): CompetitorMappingCandidate {
  return {
    ...createCompetitorCandidate(id),
    review_state: "deferred",
    name: "Synthetic Rival",
    genre: "Action roguelike",
    platforms: "PC\nConsole",
    positioning: "Short repeatable runs",
    differentiators: "Readable choices\nResponsive combat",
    source_label: "Synthetic competitor source",
    source_url: "https://example.com/rival",
    source_type: "store page",
    provenance_note: "User supplied synthetic row",
    boundary_reuse_note: "Do not treat as evidence",
    review_note: "Needs another review",
    decision_reason: "Deferred for later"
  };
}

function feedback(id = "feedback-7"): FeedbackMappingCandidate {
  return {
    ...createFeedbackCandidate(id),
    review_state: "excluded",
    source_label: "Synthetic feedback source",
    source_url: "https://example.com/feedback",
    source_type: "manual note",
    feedback: "Combat feels responsive; route variety could improve.",
    provenance_note: "Synthetic test text",
    boundary_reuse_note: "Not accepted evidence",
    review_note: "Exclude from this mapping",
    decision_reason: "Duplicate theme"
  };
}

function draft(overrides: Partial<ManualIntakeDraft> = {}): ManualIntakeDraft {
  return {
    draft_contract: MANUAL_INTAKE_DRAFT_CONTRACT,
    draft_version: MANUAL_INTAKE_DRAFT_VERSION,
    draft_id: UUID,
    revision: 4,
    created_at: CREATED_AT,
    updated_at: UPDATED_AT,
    next_competitor_sequence: 4,
    next_feedback_sequence: 8,
    competitors: [competitor()],
    feedback: [feedback()],
    ...overrides
  };
}

function serializedDraft(overrides: Partial<ManualIntakeDraft> = {}): string {
  const result = serializeManualIntakeDraft(draft(overrides));
  if (!result.ok) throw new Error(`Fixture serialization failed: ${result.code}`);
  return result.serialized;
}

function storageWith(raw: string | null) {
  return {
    getItem: vi.fn<ManualIntakeDraftStorage["getItem"]>(() => raw),
    setItem: vi.fn<ManualIntakeDraftStorage["setItem"]>(),
    removeItem: vi.fn<ManualIntakeDraftStorage["removeItem"]>()
  } satisfies ManualIntakeDraftStorage;
}

describe("Manual Intake saved browser draft contract", () => {
  it("round-trips the exact top-level keys, candidate fields, notes, review states, and order", () => {
    const secondCompetitor = { ...competitor("competitor-9"), name: "Second Rival" };
    const secondFeedback = { ...feedback("feedback-11"), source_label: "Second feedback" };
    const result = serializeManualIntakeDraft(draft({
      next_competitor_sequence: 10,
      next_feedback_sequence: 12,
      competitors: [competitor(), secondCompetitor],
      feedback: [feedback(), secondFeedback]
    }));

    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(result.byteLength).toBe(manualIntakeDraftUtf8ByteLength(result.serialized));
    const raw = JSON.parse(result.serialized) as Record<string, unknown>;
    expect(Object.keys(raw)).toEqual([
      "draft_contract",
      "draft_version",
      "draft_id",
      "revision",
      "created_at",
      "updated_at",
      "next_competitor_sequence",
      "next_feedback_sequence",
      "competitors",
      "feedback"
    ]);
    expect(Object.keys((raw.competitors as Record<string, unknown>[])[0])).toEqual([
      "id",
      "review_state",
      "name",
      "genre",
      "platforms",
      "positioning",
      "differentiators",
      "source_label",
      "source_url",
      "source_type",
      "provenance_note",
      "boundary_reuse_note",
      "review_note",
      "decision_reason"
    ]);
    expect(Object.keys((raw.feedback as Record<string, unknown>[])[0])).toEqual([
      "id",
      "review_state",
      "source_label",
      "source_url",
      "source_type",
      "feedback",
      "provenance_note",
      "boundary_reuse_note",
      "review_note",
      "decision_reason"
    ]);
    expect(result.draft.competitors).toEqual([competitor(), secondCompetitor]);
    expect(result.draft.feedback).toEqual([feedback(), secondFeedback]);
  });

  it.each([
    ["missing top-level key", (value: Record<string, unknown>) => delete value.feedback, "invalid_shape"],
    ["unknown top-level key", (value: Record<string, unknown>) => { value.extra = true; }, "invalid_shape"],
    ["unsupported contract", (value: Record<string, unknown>) => { value.draft_contract = "other"; }, "unsupported_contract"],
    ["unsupported version", (value: Record<string, unknown>) => { value.draft_version = 2; }, "unsupported_version"]
  ])("rejects %s without migration or partial recovery", (_name, mutate, code) => {
    const value = JSON.parse(serializedDraft()) as Record<string, unknown>;
    mutate(value);
    expect(parseManualIntakeDraft(JSON.stringify(value))).toMatchObject({ ok: false, code });
  });

  it.each([
    "not-a-uuid",
    "123E4567-E89B-42D3-A456-426614174000",
    "123e4567-e89b-02d3-a456-426614174000",
    "123e4567-e89b-42d3-c456-426614174000"
  ])("rejects non-canonical draft UUID %s", (draftId) => {
    const value = JSON.parse(serializedDraft()) as Record<string, unknown>;
    value.draft_id = draftId;
    expect(parseManualIntakeDraft(JSON.stringify(value))).toMatchObject({
      ok: false,
      code: "invalid_uuid"
    });
  });

  it.each([
    ["non-canonical created timestamp", "created_at", "2026-07-20T01:02:03Z"],
    ["invalid updated timestamp", "updated_at", "not-a-time"],
    ["offset timestamp", "updated_at", "2026-07-20T10:03:04+08:00"]
  ])("rejects %s", (_name, key, timestamp) => {
    const value = JSON.parse(serializedDraft()) as Record<string, unknown>;
    value[key] = timestamp;
    expect(parseManualIntakeDraft(JSON.stringify(value))).toMatchObject({
      ok: false,
      code: "invalid_timestamp"
    });
  });

  it("rejects an updated timestamp earlier than created", () => {
    const value = JSON.parse(serializedDraft()) as Record<string, unknown>;
    value.updated_at = "2026-07-20T00:00:00.000Z";
    expect(parseManualIntakeDraft(JSON.stringify(value))).toMatchObject({
      ok: false,
      code: "invalid_timestamp"
    });
  });

  it.each([
    ["revision string", "revision", "4"],
    ["revision zero", "revision", 0],
    ["revision float", "revision", 1.5],
    ["revision unsafe", "revision", Number.MAX_SAFE_INTEGER + 1],
    ["next sequence string", "next_competitor_sequence", "4"],
    ["next sequence zero", "next_feedback_sequence", 0]
  ])("rejects %s without coercion", (_name, key, invalid) => {
    const value = JSON.parse(serializedDraft()) as Record<string, unknown>;
    value[key] = invalid;
    expect(parseManualIntakeDraft(JSON.stringify(value))).toMatchObject({
      ok: false,
      code: "invalid_integer"
    });
  });

  it.each([
    ["unknown competitor field", (item: Record<string, unknown>) => { item.extra = "x"; }],
    ["missing competitor field", (item: Record<string, unknown>) => { delete item.review_note; }],
    ["wrong competitor type", (item: Record<string, unknown>) => { item.platforms = ["PC"]; }],
    ["derived review state", (item: Record<string, unknown>) => { item.review_state = "approved"; }],
    ["wrong-kind ID", (item: Record<string, unknown>) => { item.id = "feedback-3"; }],
    ["leading-zero ID", (item: Record<string, unknown>) => { item.id = "competitor-03"; }],
    ["unsafe ID", (item: Record<string, unknown>) => { item.id = "competitor-9007199254740992"; }]
  ])("rejects %s as an invalid candidate", (_name, mutate) => {
    const value = JSON.parse(serializedDraft()) as Record<string, unknown>;
    const item = (value.competitors as Record<string, unknown>[])[0];
    mutate(item);
    expect(parseManualIntakeDraft(JSON.stringify(value))).toMatchObject({
      ok: false,
      code: "invalid_candidate"
    });
  });

  it.each([
    ["unknown feedback field", (item: Record<string, unknown>) => { item.extra = "x"; }],
    ["missing raw feedback", (item: Record<string, unknown>) => { delete item.feedback; }],
    ["wrong feedback type", (item: Record<string, unknown>) => { item.feedback = 4; }],
    ["wrong-kind ID", (item: Record<string, unknown>) => { item.id = "competitor-7"; }]
  ])("rejects feedback with %s", (_name, mutate) => {
    const value = JSON.parse(serializedDraft()) as Record<string, unknown>;
    const item = (value.feedback as Record<string, unknown>[])[0];
    mutate(item);
    expect(parseManualIntakeDraft(JSON.stringify(value))).toMatchObject({
      ok: false,
      code: "invalid_candidate"
    });
  });

  it("rejects duplicate IDs and never returns a partially recovered subset", () => {
    const value = JSON.parse(serializedDraft()) as Record<string, unknown>;
    const first = (value.competitors as Record<string, unknown>[])[0];
    value.competitors = [first, { ...first }];
    const result = parseManualIntakeDraft(JSON.stringify(value));
    expect(result).toMatchObject({ ok: false, code: "invalid_candidate" });
    expect(result).not.toHaveProperty("draft");
  });

  it.each([
    [4, 8, true],
    [3, 8, false],
    [4, 7, false]
  ])("requires next sequences above every retained suffix", (nextCompetitor, nextFeedback, valid) => {
    const value = JSON.parse(serializedDraft()) as Record<string, unknown>;
    value.next_competitor_sequence = nextCompetitor;
    value.next_feedback_sequence = nextFeedback;
    const result = parseManualIntakeDraft(JSON.stringify(value));
    expect(result.ok).toBe(valid);
    if (!valid) expect(result).toMatchObject({ code: "invalid_sequence" });
  });

  it("accepts sequence 1 for empty candidate arrays", () => {
    expect(parseManualIntakeDraft(serializedDraft({
      competitors: [],
      feedback: [],
      next_competitor_sequence: 1,
      next_feedback_sequence: 1
    }))).toMatchObject({ ok: true });
  });

  it("serializes field-by-field so undeclared candidate properties are denied", () => {
    const competitorWithSecret = { ...competitor(), unapproved_secret: "do-not-retain" };
    const feedbackWithSecret = { ...feedback(), provider_response: "do-not-retain" };
    const result = serializeManualIntakeDraft(draft({
      competitors: [competitorWithSecret],
      feedback: [feedbackWithSecret]
    }));
    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(result.serialized).not.toContain("unapproved_secret");
    expect(result.serialized).not.toContain("provider_response");
    expect(result.serialized).not.toContain("do-not-retain");
  });

  it("enforces the exact 524,288-byte UTF-8 cap, including multibyte content", () => {
    const emptyFeedback = { ...feedback(), feedback: "" };
    const base = serializeManualIntakeDraft(draft({ feedback: [emptyFeedback] }));
    expect(base.ok).toBe(true);
    if (!base.ok) return;
    const remaining = MANUAL_INTAKE_DRAFT_MAX_BYTES - base.byteLength;
    const exact = serializeManualIntakeDraft(draft({
      feedback: [{ ...emptyFeedback, feedback: "a".repeat(remaining) }]
    }));
    expect(exact).toMatchObject({ ok: true, byteLength: MANUAL_INTAKE_DRAFT_MAX_BYTES });
    const oversized = serializeManualIntakeDraft(draft({
      feedback: [{ ...emptyFeedback, feedback: `${"a".repeat(remaining)}界` }]
    }));
    expect(oversized).toMatchObject({
      ok: false,
      code: "oversized",
      byteLength: MANUAL_INTAKE_DRAFT_MAX_BYTES + 3
    });
    expect(manualIntakeDraftUtf8ByteLength("a界")).toBe(4);
  });

  it("keeps the byte cap as the only overall cap beyond per-batch creation limits", () => {
    const competitors = Array.from({ length: 26 }, (_value, index) =>
      competitor(`competitor-${index + 1}`)
    );
    const feedbackRows = Array.from({ length: 51 }, (_value, index) =>
      feedback(`feedback-${index + 1}`)
    );
    const result = serializeManualIntakeDraft(draft({
      next_competitor_sequence: 27,
      next_feedback_sequence: 52,
      competitors,
      feedback: feedbackRows
    }));
    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(result.draft.competitors).toHaveLength(26);
    expect(result.draft.feedback).toHaveLength(51);
    expect(result.draft.competitors.length + result.draft.feedback.length).toBe(77);
    expect(result.byteLength).toBeLessThan(MANUAL_INTAKE_DRAFT_MAX_BYTES);
  });

  it("maps last-issued refs to persisted next sequences and restores them without gaps", () => {
    const content = manualIntakeDraftContentFromLastIssued([competitor()], [feedback()], 9, 11);
    expect(content).toMatchObject({
      next_competitor_sequence: 10,
      next_feedback_sequence: 12
    });
    expect(manualIntakeLastIssuedFromNextSequence(10)).toBe(9);
    expect(manualIntakeLastIssuedFromNextSequence(1)).toBe(0);
    expect(manualIntakeLastIssuedFromNextSequence(0)).toBeNull();
    expect(manualIntakeDraftContentFromLastIssued([], [], Number.MAX_SAFE_INTEGER, 0)).toBeNull();
  });

  it("allocates ordered safe IDs atomically and fails closed at the integer boundary", () => {
    expect(planManualIntakeSequenceAllocation(0, 1)).toEqual({ first: 1, last: 1 });
    expect(planManualIntakeSequenceAllocation(7, 3)).toEqual({ first: 8, last: 10 });
    expect(planManualIntakeSequenceAllocation(Number.MAX_SAFE_INTEGER - 1, 1)).toEqual({
      first: Number.MAX_SAFE_INTEGER,
      last: Number.MAX_SAFE_INTEGER
    });
    expect(planManualIntakeSequenceAllocation(Number.MAX_SAFE_INTEGER, 1)).toBeNull();
    expect(planManualIntakeSequenceAllocation(Number.MAX_SAFE_INTEGER - 1, 2)).toBeNull();
    expect(planManualIntakeSequenceAllocation(0, 0)).toBeNull();
  });

  it("creates revision 1 with one UUID and timestamp, then preserves identity and creation time", () => {
    const content = manualIntakeDraftContentFromLastIssued([competitor()], [feedback()], 3, 7);
    expect(content).not.toBeNull();
    if (!content) return;
    const first = createFirstManualIntakeDraft(content, {
      randomUUID: () => UUID,
      now: () => CREATED_AT
    });
    expect(first.ok).toBe(true);
    if (!first.ok) return;
    expect(first.draft).toMatchObject({
      draft_id: UUID,
      revision: 1,
      created_at: CREATED_AT,
      updated_at: CREATED_AT
    });
    const updated = createUpdatedManualIntakeDraft(first.draft, content, () => UPDATED_AT);
    expect(updated.ok).toBe(true);
    if (!updated.ok) return;
    expect(updated.draft).toMatchObject({
      draft_id: UUID,
      revision: 2,
      created_at: CREATED_AT,
      updated_at: UPDATED_AT
    });
    const authority = manualIntakeDraftAuthority(updated.draft);
    expect(manualIntakeDraftMatchesAuthority(updated.draft, authority)).toBe(true);
    expect(manualIntakeDraftMatchesAuthority({ ...updated.draft, revision: 3 }, authority)).toBe(false);
  });

  it("fails an update at revision overflow and rejects a non-canonical factory timestamp", () => {
    const content = manualIntakeDraftContentFromLastIssued([], [], 0, 0);
    expect(content).not.toBeNull();
    if (!content) return;
    expect(createUpdatedManualIntakeDraft(
      draft({ revision: Number.MAX_SAFE_INTEGER, competitors: [], feedback: [] }),
      content
    )).toMatchObject({ ok: false, code: "invalid_integer" });
    expect(createFirstManualIntakeDraft(content, {
      randomUUID: () => UUID,
      now: () => "2026-07-20T01:02:03Z"
    })).toMatchObject({ ok: false, code: "invalid_timestamp" });
  });

  it("classifies absent, malformed, unsupported, oversized, and valid reads using one exact key", () => {
    const absent = storageWith(null);
    expect(readManualIntakeDraft(absent)).toEqual({ kind: "absent" });
    expect(absent.getItem).toHaveBeenCalledOnce();
    expect(absent.getItem).toHaveBeenCalledWith(MANUAL_INTAKE_DRAFT_STORAGE_KEY);

    const malformed = storageWith("{");
    expect(readManualIntakeDraft(malformed)).toMatchObject({
      kind: "invalid",
      raw: "{",
      code: "malformed_json"
    });

    const unsupportedValue = JSON.parse(serializedDraft()) as Record<string, unknown>;
    unsupportedValue.draft_version = 99;
    expect(readManualIntakeDraft(storageWith(JSON.stringify(unsupportedValue)))).toMatchObject({
      kind: "invalid",
      code: "unsupported_version"
    });

    const oversizedRaw = "界".repeat(Math.ceil((MANUAL_INTAKE_DRAFT_MAX_BYTES + 1) / 3));
    expect(readManualIntakeDraft(storageWith(oversizedRaw))).toMatchObject({
      kind: "invalid",
      code: "oversized"
    });
    expect(readManualIntakeDraft(storageWith(serializedDraft()))).toMatchObject({ kind: "valid" });
  });

  it("fails closed when storage reads, writes, or removals throw", () => {
    const readFailure: ManualIntakeDraftStorage = {
      getItem: () => { throw new Error("blocked"); },
      setItem: vi.fn(),
      removeItem: vi.fn()
    };
    expect(readManualIntakeDraft(readFailure)).toEqual({ kind: "unavailable" });

    const writeFailure = storageWith(null);
    writeFailure.setItem.mockImplementation(() => { throw new Error("quota"); });
    expect(writeManualIntakeDraft(writeFailure, serializedDraft())).toEqual({
      ok: false,
      kind: "unavailable"
    });
    expect(writeFailure.setItem).toHaveBeenCalledOnce();
    expect(writeFailure.setItem).toHaveBeenCalledWith(
      MANUAL_INTAKE_DRAFT_STORAGE_KEY,
      serializedDraft()
    );

    const removeFailure = storageWith(null);
    removeFailure.removeItem.mockImplementation(() => { throw new Error("blocked"); });
    expect(removeManualIntakeDraft(removeFailure)).toEqual({
      ok: false,
      kind: "unavailable"
    });
    expect(removeFailure.removeItem).toHaveBeenCalledWith(MANUAL_INTAKE_DRAFT_STORAGE_KEY);
  });

  it("performs exactly one validated write or remove and refuses invalid serialized input", () => {
    const storage = storageWith(null);
    const serialized = serializedDraft();
    expect(writeManualIntakeDraft(storage, serialized)).toEqual({ ok: true });
    expect(storage.setItem).toHaveBeenCalledOnce();
    expect(storage.setItem).toHaveBeenCalledWith(MANUAL_INTAKE_DRAFT_STORAGE_KEY, serialized);
    expect(storage.getItem).not.toHaveBeenCalled();

    storage.setItem.mockClear();
    expect(writeManualIntakeDraft(storage, "{}")).toEqual({ ok: false, kind: "invalid" });
    expect(storage.setItem).not.toHaveBeenCalled();
    const oversized = "界".repeat(Math.ceil((MANUAL_INTAKE_DRAFT_MAX_BYTES + 1) / 3));
    expect(writeManualIntakeDraft(storage, oversized)).toEqual({ ok: false, kind: "invalid" });
    expect(storage.setItem).not.toHaveBeenCalled();

    expect(removeManualIntakeDraft(storage)).toEqual({ ok: true });
    expect(storage.removeItem).toHaveBeenCalledOnce();
    expect(storage.removeItem).toHaveBeenCalledWith(MANUAL_INTAKE_DRAFT_STORAGE_KEY);
  });
});
