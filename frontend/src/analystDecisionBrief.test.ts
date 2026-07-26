import { describe, expect, it, vi } from "vitest";
import {
  ANALYST_DECISION_BRIEF_CONTRACT,
  ANALYST_DECISION_BRIEF_FILENAME,
  ANALYST_DECISION_BRIEF_MIME_TYPE,
  assessAnalystDecisionBriefAvailability,
  captureAnalystDecisionBrief,
  createAnalystDecisionBrief,
  formatAnalystDecisionBrief
} from "./analystDecisionBrief";
import type {
  ResultDecisionDraft,
  ResultDecisionTriageState
} from "./resultDecisionTriage";
import type { ResultShortlistKey } from "./resultShortlist";
import type { CompletedRunData, JsonObject } from "./types";

const TRACE = {
  generated_at: "2026-07-26T10:00:00Z",
  provider: "mock",
  model: "deterministic-mock-v1",
  prompt_version: "mock-v1",
  feedback_analyzer_version: "feedback-v1",
  opportunity_risk_analyzer_version: "opportunity-risk-v1",
  recommendation_candidate_analyzer_version: "recommendation-v1",
  executive_snapshot_analyzer_version: "snapshot-v1"
};

function jsonExport(): JsonObject {
  return {
    schema_version: "3c.3",
    generated_at: TRACE.generated_at,
    provider_metadata: {
      provider: TRACE.provider,
      model: TRACE.model,
      prompt_version: TRACE.prompt_version,
      mode: "offline"
    },
    normalized_inputs: {
      game: {
        name: "Project Aurora",
        genre: "Action roguelike",
        platforms: ["PC", "Console"],
        target_market: "North America",
        audience: "Core players",
        business_question: "Which supplied signals deserve follow-up?",
        source_label: "Supplied project scope"
      },
      competitors: [{
        name: "Rival One",
        genre: "Action roguelike",
        platforms: ["PC", "Console"],
        positioning: "Fast repeat runs",
        differentiators: ["Weapon variety", "Fast restarts"],
        source_label: "Competitor source",
        source_url: "https://example.com/rival?a=1&b=2",
        source_type: null,
        evidence_id: "cmp-111111111111"
      }, {
        name: "Rival Two",
        genre: "Action",
        platforms: ["PC"],
        positioning: "Long campaigns",
        differentiators: ["Narrative arcs"],
        source_label: "Secondary source",
        source_url: "https://example.com/rival-two",
        source_type: "publisher page",
        evidence_id: "cmp-333333333333"
      }],
      player_feedback: [{
        text: "Combat variety supports another run.",
        source_label: "Feedback source",
        source_url: null,
        source_type: null,
        evidence_id: "fb-222222222222"
      }]
    },
    competitor_summary: {
      overview: "The supplied set emphasizes repeat-run combat.",
      claims: [{
        text: "Rival One emphasizes fast runs.",
        evidence_ids: ["cmp-111111111111"]
      }],
      provider: TRACE.provider,
      model: TRACE.model,
      prompt_version: TRACE.prompt_version
    },
    player_feedback_themes: [{
      title: "Combat variety",
      sentiment: "positive",
      analysis: "The supplied feedback links variety with replay interest.",
      evidence_ids: ["fb-222222222222"],
      classification: "analysis_inference"
    }],
    opportunities_and_risks: [{
      kind: "opportunity",
      title: "Validate replay depth",
      analysis: "The bounded set supports follow-up validation.",
      evidence_ids: ["fb-222222222222", "cmp-111111111111", "fb-222222222222"],
      classification: "analysis_inference"
    }, {
      kind: "opportunity",
      title: "Validate replay depth",
      analysis: "A second independently indexed opportunity remains distinct.",
      evidence_ids: ["cmp-333333333333"],
      classification: "analysis_inference"
    }, {
      kind: "risk",
      title: "Bounded sample",
      analysis: "The sample is not representative.",
      evidence_ids: ["cmp-111111111111"],
      classification: "analysis_inference"
    }],
    recommendation_candidates: [{
      title: "Research replay depth",
      classification: "analysis/inference",
      recommendation_type: "research_followup_candidate",
      rationale: "The supplied evidence supports further validation.",
      caveat: "This bounded dataset is not representative research.",
      supporting_evidence_ids: ["fb-222222222222"],
      derived_from: ["Validate replay depth", "Bounded sample"]
    }],
    executive_snapshot: {
      classification: "analysis/inference",
      items: [],
      coverage_note: "No supported primary item was selected from this bounded set."
    },
    analysis_trace: { ...TRACE }
  };
}

function completedRun(): CompletedRunData {
  return {
    rendered_markdown: "# Existing analysis report\n\nSecret sentinel outside brief.",
    json_export: jsonExport(),
    run_metadata: {
      schema_version: "3c.3",
      generated_at: TRACE.generated_at,
      provider: "mock",
      model: TRACE.model,
      prompt_version: TRACE.prompt_version,
      provider_mode: "offline"
    },
    analysis_trace: { ...TRACE },
    executive_snapshot: { classification: "analysis/inference" },
    evidence_audit: [{ secret_audit_sentinel: "must not enter brief" }],
    source_register: [{ secret_source_sentinel: "must not enter brief" }]
  };
}

function triage(entries: Array<[ResultShortlistKey, ResultDecisionDraft]>): ResultDecisionTriageState {
  return {
    shortlistSelection: new Set(entries.map(([key]) => key)),
    decisionByKey: new Map(entries)
  };
}

function completeTriage(): ResultDecisionTriageState {
  return triage([
    ["recommendation:0", { disposition: "no_current_follow_up", note: "" }],
    ["risk:0", { disposition: "hold", note: " \t\n" }],
    ["opportunity:1", { disposition: "not_assessed", note: " note " }],
    ["opportunity:0", { disposition: "advance", note: "First line\r\nSecond\tline 😀" }]
  ]);
}

function cloneRun(response: CompletedRunData): CompletedRunData {
  return JSON.parse(JSON.stringify(response)) as CompletedRunData;
}

function exported(response: CompletedRunData): Record<string, unknown> {
  return response.json_export as Record<string, unknown>;
}

function normalized(response: CompletedRunData): Record<string, unknown> {
  return exported(response).normalized_inputs as Record<string, unknown>;
}

describe("analyst decision brief capture and formatter", () => {
  it("creates the fixed deterministic contract in canonical order with unique first-reference evidence", () => {
    const response = completedRun();
    const state = completeTriage();
    const first = createAnalystDecisionBrief(response, state);
    const second = createAnalystDecisionBrief(response, state);
    expect(first).toEqual(second);
    expect(first.status).toBe("success");
    if (first.status !== "success") return;
    expect(first.filename).toBe(ANALYST_DECISION_BRIEF_FILENAME);
    expect(first.filename).toBe("analyst-decision-brief.md");
    expect(first.mimeType).toBe(ANALYST_DECISION_BRIEF_MIME_TYPE);
    expect(first.mimeType).toBe("text/markdown;charset=utf-8");
    expect(first.markdown.startsWith("# Analyst Decision Brief\n")).toBe(true);
    expect(first.markdown.endsWith("\n")).toBe(true);
    expect(first.markdown.endsWith("\n\n")).toBe(false);
    expect(first.markdown).not.toContain("\r");
    expect(first.markdown.split("\n").some((line) => /[ \t]+$/u.test(line))).toBe(false);
    expect(new TextEncoder().encode(first.markdown).slice(0, 3)).not.toEqual(
      new Uint8Array([0xef, 0xbb, 0xbf])
    );

    const headings = first.markdown.split("\n").filter((line) => /^#{1,2} /u.test(line));
    expect(headings).toEqual([
      "# Analyst Decision Brief",
      "## Artifact and analysis metadata",
      "## Supplied project scope",
      "## Decision summary",
      "## Opportunity decisions",
      "## Risk decisions",
      "## Recommendation decisions",
      "## Referenced evidence appendix",
      "## Trust, privacy, and limitations"
    ]);
    expect(first.markdown.indexOf("item_key: opportunity:0")).toBeLessThan(
      first.markdown.indexOf("item_key: opportunity:1")
    );
    expect(first.markdown.indexOf("item_key: opportunity:1")).toBeLessThan(
      first.markdown.indexOf("item_key: risk:0")
    );
    expect(first.markdown.indexOf("item_key: risk:0")).toBeLessThan(
      first.markdown.indexOf("item_key: recommendation:0")
    );
    expect(first.markdown).toContain("total_shortlisted_items: 4");
    expect(first.markdown).toContain("not_assessed: 1");
    expect(first.markdown).toContain("advance: 1");
    expect(first.markdown).toContain("hold: 1");
    expect(first.markdown).toContain("no_current_follow_up: 1");
    expect(first.markdown.match(/^### Evidence appendix item /gmu)).toHaveLength(3);
    expect(first.markdown.indexOf("evidence_id: fb\\-222222222222")).toBeLessThan(
      first.markdown.indexOf("evidence_id: cmp\\-111111111111")
    );
    expect(first.markdown.indexOf("evidence_id: cmp\\-111111111111")).toBeLessThan(
      first.markdown.indexOf("evidence_id: cmp\\-333333333333")
    );
    expect(first.markdown.match(/evidence_id: fb\\-222222222222/gmu)).toHaveLength(1);
    expect(first.markdown).not.toContain("Secret sentinel outside brief");
    expect(first.markdown).not.toContain("secret_audit_sentinel");
    expect(first.markdown).not.toContain("secret_source_sentinel");
  });

  it("deep-copies and freezes the capture without mutating response, Set, or Map", () => {
    const response = completedRun();
    const state = completeTriage();
    const before = JSON.stringify(response);
    const captured = captureAnalystDecisionBrief(response, state);
    expect(captured.status).toBe("success");
    if (captured.status !== "success") return;
    expect(JSON.stringify(response)).toBe(before);
    expect(Object.isFrozen(captured.capture)).toBe(true);
    expect(Object.isFrozen(captured.capture.scope)).toBe(true);
    expect(Object.isFrozen(captured.capture.scope.platforms)).toBe(true);
    expect(Object.isFrozen(captured.capture.decisions)).toBe(true);
    expect(Object.isFrozen(captured.capture.decisions[0])).toBe(true);
    expect(Object.isFrozen(captured.capture.referencedEvidence)).toBe(true);
    expect(Object.isFrozen(captured.capture.referencedEvidence[0])).toBe(true);

    ((normalized(response).game as Record<string, unknown>).platforms as string[])[0] = "Mutated";
    (state.decisionByKey.get("opportunity:0") as ResultDecisionDraft).note = "Mutated";
    expect(captured.capture.scope.platforms[0]).toBe("PC");
    expect(captured.capture.decisions[0].analystNote).toBe("First line\r\nSecond\tline 😀");
    expect(state.shortlistSelection.size).toBe(4);
    expect(state.decisionByKey.size).toBe(4);
  });

  it("keeps availability validation separate from confirmation-time freezing", () => {
    const freeze = vi.spyOn(Object, "freeze");
    try {
      expect(assessAnalystDecisionBriefAvailability(completedRun(), completeTriage())).toEqual({
        status: "available"
      });
      expect(freeze).not.toHaveBeenCalled();
      expect(captureAnalystDecisionBrief(completedRun(), completeTriage()).status).toBe("success");
      expect(freeze).toHaveBeenCalled();
    } finally {
      freeze.mockRestore();
    }
  });

  it.each([
    ["", "Analyst note: No analyst note supplied (empty string)."],
    [" ", "Whitespace-only analyst note preserved (1 UTF-16 code units, 1 logical lines)."],
    ["\t", "Whitespace-only analyst note preserved (1 UTF-16 code units, 1 logical lines)."],
    ["\n", "Whitespace-only analyst note preserved (1 UTF-16 code units, 2 logical lines)."],
    ["\r", "Whitespace-only analyst note preserved (1 UTF-16 code units, 1 logical lines)."],
    ["\r\n", "Whitespace-only analyst note preserved (2 UTF-16 code units, 2 logical lines)."],
    [" \t\r\n ", "Whitespace-only analyst note preserved (5 UTF-16 code units, 2 logical lines)."],
    ["\u00A0", "Whitespace-only analyst note preserved (1 UTF-16 code units, 1 logical lines)."],
    ["\uFEFF", "Whitespace-only analyst note preserved (1 UTF-16 code units, 1 logical lines)."],
    [" note ", "Supplied analyst note (6 UTF-16 code units, 1 logical lines)."],
    ["\tmeaningful note\n", "Supplied analyst note (17 UTF-16 code units, 2 logical lines)."]
  ])("preserves and classifies analyst note %j", (note, expected) => {
    const result = createAnalystDecisionBrief(
      completedRun(),
      triage([["opportunity:0", { disposition: "not_assessed", note }]])
    );
    expect(result.status).toBe("success");
    if (result.status !== "success") return;
    expect(result.markdown).toContain(expected);
    if (note === "") {
      expect(result.markdown).not.toContain('    1: ""');
    } else {
      note.split("\n").forEach((line, index) => {
        expect(result.markdown).toContain(`    ${index + 1}: ${JSON.stringify(line)}`);
      });
    }
  });

  it("accepts 500 UTF-16 units and a valid surrogate pair, but rejects 501 or unpaired surrogates", () => {
    const accepted = "a".repeat(498) + "😀";
    expect(accepted.length).toBe(500);
    expect(createAnalystDecisionBrief(
      completedRun(),
      triage([["opportunity:0", { disposition: "advance", note: accepted }]])
    ).status).toBe("success");
    for (const note of ["a".repeat(501), "bad\ud800", "bad\udc00"]) {
      expect(createAnalystDecisionBrief(
        completedRun(),
        triage([["opportunity:0", { disposition: "advance", note }]])
      )).toEqual({ status: "unavailable", reason: "contract_invalid" });
    }
  });

  it("keeps Markdown, HTML, URL, control, Unicode, and whitespace input in plain-text value contexts", () => {
    const response = completedRun();
    const game = normalized(response).game as Record<string, unknown>;
    game.name = "# heading <script>& [link](x) ![image](x) | table";
    const rows = normalized(response).player_feedback as Array<Record<string, unknown>>;
    rows[0].text = "```\n- list\n> quote\n<div>unsafe</div>\n中文 😀";
    rows[0].source_url = "https://example.com/<unsafe>?a=1&b=2";
    const result = createAnalystDecisionBrief(
      response,
      triage([["opportunity:0", { disposition: "advance", note: "\t# note\n```\r" }]])
    );
    expect(result.status).toBe("success");
    if (result.status !== "success") return;
    expect(result.markdown).toContain("title (user-supplied scope): \\# heading &lt;script&gt;&amp; \\[link\\]\\(x\\) \\!\\[image\\]\\(x\\) \\| table");
    expect(result.markdown).toContain('    1: "```"');
    expect(result.markdown).toContain('    2: "- list"');
    expect(result.markdown).toContain('    4: "<div>unsafe</div>"');
    expect(result.markdown).toContain("中文 😀");
    expect(result.markdown).not.toContain("\n# heading <script>");
    expect(result.markdown).not.toContain("\n- list\n");
    expect(result.markdown).not.toContain("\n> quote\n");
    expect(result.markdown).not.toContain("\n<div>unsafe</div>\n");
    expect(result.markdown).not.toContain("](x)");
  });

  it("renders the exact empty-family sentences and trusted Not supplied optional metadata", () => {
    const result = createAnalystDecisionBrief(
      completedRun(),
      triage([["opportunity:0", { disposition: "not_assessed", note: "" }]])
    );
    expect(result.status).toBe("success");
    if (result.status !== "success") return;
    expect(result.markdown).toContain("No shortlisted risk decisions.");
    expect(result.markdown).toContain("No shortlisted recommendation decisions.");
    expect(result.markdown).toContain("source_type (supplied metadata): Not supplied");
    expect(result.markdown).toContain('source_url (supplied metadata; not verified):\n\n    1: "Not supplied"');
    expect(result.markdown).toContain(`artifact_contract: ${ANALYST_DECISION_BRIEF_CONTRACT}`);
  });

  it("fails closed for response replacement, unavailable Review, empty shortlist, map mismatch, and out-of-range key", () => {
    const response = completedRun();
    expect(captureAnalystDecisionBrief(response, completeTriage(), cloneRun(response))).toEqual({
      status: "unavailable", reason: "response_replaced"
    });
    expect(assessAnalystDecisionBriefAvailability(response, triage([]))).toEqual({
      status: "unavailable", reason: "shortlist_empty"
    });
    expect(createAnalystDecisionBrief(response, {
      shortlistSelection: new Set(["opportunity:0"]), decisionByKey: new Map()
    })).toEqual({ status: "unavailable", reason: "contract_invalid" });
    expect(createAnalystDecisionBrief(response, triage([
      ["opportunity:99", { disposition: "advance", note: "" }]
    ]))).toEqual({ status: "unavailable", reason: "contract_invalid" });
    const unavailable = completedRun();
    delete exported(unavailable).normalized_inputs;
    expect(createAnalystDecisionBrief(unavailable, completeTriage())).toEqual({
      status: "unavailable", reason: "review_unavailable"
    });
  });

  it("fails every required metadata mismatch without falling back to rendered Markdown", () => {
    const mutations: Array<(response: CompletedRunData) => void> = [
      (response) => { response.run_metadata.schema_version = "3c.2"; },
      (response) => { exported(response).schema_version = "3c.2"; },
      (response) => { exported(response).generated_at = "different"; },
      (response) => { response.run_metadata.provider = null; },
      (response) => { response.run_metadata.model = ""; },
      (response) => { response.run_metadata.prompt_version = null; },
      (response) => { response.run_metadata.provider_mode = "online"; },
      (response) => { (exported(response).provider_metadata as Record<string, unknown>).model = "different"; },
      (response) => { (exported(response).analysis_trace as Record<string, unknown>).prompt_version = "different"; },
      (response) => { response.analysis_trace.feedback_analyzer_version = "different"; },
      (response) => { (exported(response).competitor_summary as Record<string, unknown>).model = "different"; }
    ];
    for (const mutate of mutations) {
      const response = completedRun();
      mutate(response);
      expect(createAnalystDecisionBrief(response, completeTriage()).status).toBe("unavailable");
    }
  });

  it("rejects invalid triage disposition and referenced missing, malformed, duplicate, or wrong-kind evidence", () => {
    const invalidDisposition = triage([["opportunity:0", {
      disposition: "approved" as ResultDecisionDraft["disposition"], note: ""
    }]]);
    expect(createAnalystDecisionBrief(completedRun(), invalidDisposition)).toEqual({
      status: "unavailable", reason: "contract_invalid"
    });

    const mutations: Array<(response: CompletedRunData) => void> = [
      (response) => {
        const findings = exported(response).opportunities_and_risks as Array<Record<string, unknown>>;
        findings[0].evidence_ids = ["fb-999999999999"];
      },
      (response) => {
        const findings = exported(response).opportunities_and_risks as Array<Record<string, unknown>>;
        findings[0].evidence_ids = [""];
      },
      (response) => {
        const findings = exported(response).opportunities_and_risks as Array<Record<string, unknown>>;
        findings[0].evidence_ids = ["cmp-not-canonical"];
      },
      (response) => {
        const competitors = normalized(response).competitors as Array<Record<string, unknown>>;
        competitors.push({ ...competitors[0] });
      },
      (response) => {
        const competitors = normalized(response).competitors as Array<Record<string, unknown>>;
        competitors[0].name = "";
      },
      (response) => {
        const findings = exported(response).opportunities_and_risks as Array<Record<string, unknown>>;
        findings[0].evidence_ids = ["cmp-111111111111"];
        const competitors = normalized(response).competitors as Array<Record<string, unknown>>;
        competitors[0].evidence_id = "fb-111111111111";
      }
    ];
    for (const mutate of mutations) {
      const response = completedRun();
      mutate(response);
      expect(createAnalystDecisionBrief(
        response,
        triage([["opportunity:0", { disposition: "advance", note: "" }]])
      ).status).not.toBe("success");
    }
  });

  it("ignores an unreferenced malformed row but retains its normalized-array count", () => {
    const response = completedRun();
    const competitors = normalized(response).competitors as Array<Record<string, unknown>>;
    competitors.push({ unrelated: "malformed and unreferenced" });
    const result = createAnalystDecisionBrief(
      response,
      triage([["opportunity:0", { disposition: "advance", note: "" }]])
    );
    expect(result.status).toBe("success");
    if (result.status !== "success") return;
    expect(result.markdown).toContain("competitor_count: 3");
    expect(result.markdown).not.toContain("malformed and unreferenced");
  });

  it("returns a safe formatter failure for a structurally invalid captured object", () => {
    const captured = captureAnalystDecisionBrief(completedRun(), completeTriage());
    expect(captured.status).toBe("success");
    if (captured.status !== "success") return;
    const invalid = {
      ...captured.capture,
      summary: { ...captured.capture.summary, total: 0 }
    };
    expect(formatAnalystDecisionBrief(invalid)).toEqual({
      status: "unavailable", reason: "contract_invalid"
    });
  });
});
