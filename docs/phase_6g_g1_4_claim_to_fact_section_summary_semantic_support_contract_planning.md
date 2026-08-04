# Phase 6G-G1.4 — Claim-to-Fact and Section-Summary Semantic Support Contract Planning

**Project:** Game Market Intelligence Agent  
**Repository:** `Josh-Gamer/game-market-intelligence-agent`  
**Classification:** planning-only / evidence-integrity contract / zero runtime  
**Planning date:** 2026-08-04  
**Repository authority reviewed:** `61869abb23f56fdd13be055b1f533ade9f4e50d2` — `docs: record Phase 6G-G1.3 push status`  
**G1.3 material authority:** `83804bdb803018238b3f760ad64947940aebe859` — `fix: bound automatic report primary selection`

---

## 1. Planning status and selected outcome

Phase 6G-G1.4 is complete as a conversation-level planning contract. It makes no repository change and ships no runtime behavior.

The selected outcome is:

> **Outcome A — Deterministic semantic-support publication projection with model-owned bounded selection.**

The future automatic-report synthesis boundary should change from free-text claim and section narrative generation to a bounded provider plan that contains only validated fact references, section statuses, temporary claim keys, and a 1–5 primary selector. Python should then deterministically construct all public claim text, classification, titles, section summaries, and unavailable-section limitations.

The target flow is:

```text
validated source materials
→ structured fact extraction
→ validated Structured Facts
→ provider-only report plan
   - fixed content-section order
   - fact references only
   - temporary claim keys
   - bounded 1–5 primary selector
   - no public claim prose
   - no section summary or limitation prose
→ deterministic Python semantic-support projection
→ existing public ReportSynthesisContent
→ existing trusted claim IDs / validation / audit / rendering / export
```

This plan preserves the model’s bounded editorial role—selecting which supported facts enter the report and which 1–5 lawful claims are primary—while removing its authority to introduce new substantive language after fact validation.

---

## 2. User problem

The current automatic-report evidence inspector can show a complete claim → fact → source relationship even when the claim adds a relationship, evaluation, consequence, or positioning statement that its cited facts do not express.

The successful G1.3 Zelda II run exposed four representative failure forms:

1. a cited `Main Game` fact was expanded into “direct sequel and core entry”;
2. a genre-list fact was expanded into “differentiates its product positioning” and labeled observation;
3. a perspectives fact was expanded into “diversifying player experience” and labeled observation;
4. section summaries independently added relationship and evaluative language without fact references.

The product problem is therefore not a dangling citation. It is that referential integrity can be mistaken for semantic entailment.

The user-facing failure is:

> An analyst opens the evidence inspector and reasonably believes the complete displayed claim has been supported, although only part of it is represented in the cited facts.

---

## 3. Contract objective

The future runtime must guarantee, at the claim-to-fact publication boundary, that:

- every substantive public claim statement is exact validated-fact text;
- every public claim title is non-substantive deterministic presentation text;
- every public claim classification is derived from its fact rather than chosen by the synthesizer;
- every public claim references exactly one validated fact in the first runtime;
- no section summary introduces prose beyond projected claims;
- no unavailable-section limitation is model-authored free text;
- no source excerpt or complete Source Record can bypass extraction and enter substantive synthesis;
- the model may still select a bounded subset of eligible facts and the primary membership;
- Python remains fail-closed and never repairs, truncates, demotes, promotes, backfills, or silently reclassifies an invalid provider plan.

This phase guarantees **claim-to-fact semantic identity**, not universal factual truth. Source-to-fact semantic accuracy remains the extractor’s separate boundary and is not silently claimed to be solved by G1.4.

---

## 4. Selected architecture

### 4.1 Shared provider-neutral plan

Both the checked-in fixture synthesizer and the OpenAI synthesizer must return the same provider-neutral internal plan rather than directly returning public `ReportSynthesisContent`.

A future internal shape should be equivalent to:

```text
ReportSynthesisPlan
  section_plans: exactly 11 content sections
  primary_claim_keys: 1–5 temporary claim keys

SectionPlan
  section_id
  status
  claims

PlannedClaim
  claim_key
  fact_id
```

The eleven provider-planned content sections are the fixed public section order excluding `executive_summary`:

```text
game_profile
product_positioning
core_experience_and_differentiation
strengths
weaknesses_and_player_pain_points
player_feedback_themes
competitor_comparison
recent_developments
opportunities_and_risks
agent_summary_and_next_checks
evidence_and_limitations
```

Python derives `executive_summary` from the validated primary membership.

The provider plan contains no:

```text
title
statement
classification
importance
summary
limitation prose
trusted fact ID creation
trusted claim ID creation
public claim ID
```

### 4.2 OpenAI structured-output shape

The OpenAI provider-only schema should retain:

- an object root;
- fixed required properties;
- `additionalProperties: false`;
- exact eleven-section bounds;
- a plain nested available/unavailable `anyOf`;
- `primary_claim_keys` with structural `minItems: 1` and `maxItems: 5`;
- no root `anyOf`;
- no `oneOf`;
- no discriminator;
- no `uniqueItems`;
- no unsupported composition keyword.

Relationship uniqueness and cross-reference validity remain authoritative Python checks.

### 4.3 Shared projection ownership

The deterministic projector must live outside the OpenAI adapter so that:

- fixture and OpenAI paths use one semantic-support rule;
- G2 cannot bypass the new guarantee through checked-in final prose;
- G4 cannot use a separate selected-game projection;
- provider adapters remain transport/parse boundaries;
- the shared application core owns the public transition.

---

## 5. Exact planned-claim contract

### 5.1 Claim cardinality

Each planned claim contains exactly:

```text
claim_key
fact_id
```

The first runtime does not support a multi-fact public claim.

Rationale:

- one fact per claim makes semantic identity directly testable;
- multi-fact free-text composition recreates the original gap;
- splitting multiple facts into multiple claims is honest and reversible;
- clause-to-fact assembly may be reconsidered after human validation.

### 5.2 Claim-key rules

Temporary claim keys retain the G1.3 role:

- current-call-only;
- `draft-*` bounded pattern;
- unique across the entire provider plan;
- non-public;
- non-evidence;
- non-persistent;
- not a trusted claim ID;
- discarded before public validation, rendering, JSON, API, React, or export.

### 5.3 Fact-reference rules

Python must reject the complete plan when any planned claim:

- references an unknown fact;
- references a fact from another research object or revision;
- repeats a fact already used by another non-executive planned claim;
- places a fact in a section not allowed for its `fact_type`;
- references a conflict-blocked fact;
- violates the inference eligibility policy;
- produces more than the bounded public claim budget.

No invalid reference is dropped or moved to another section.

---

## 6. Deterministic section eligibility matrix

The canonical fact-type-to-section matrix is:

| Fact type | Sole ordinary content section |
| --- | --- |
| `game_profile` | `game_profile` |
| `product_positioning` | `product_positioning` |
| `core_experience` | `core_experience_and_differentiation` |
| `strength_signal` | `strengths` |
| `weakness_signal` | `weaknesses_and_player_pain_points` |
| `player_feedback_signal` | `player_feedback_themes` |
| `competitor_signal` | `competitor_comparison` |
| `recent_development` | `recent_developments` |
| `opportunity_signal` | `opportunities_and_risks` |
| `risk_signal` | `opportunities_and_risks` |
| `next_check` | `agent_summary_and_next_checks` |
| `limitation` | `evidence_and_limitations` |

A generic `game_profile` or genre fact cannot be moved into `product_positioning` or `strengths`. This is necessary because section placement itself communicates meaning even when the claim statement is copied exactly.

The provider may select a subset when a section has several eligible facts, but:

- if a section has at least one eligible publishable fact, the provider must return it as `available` with at least one lawful planned claim;
- it may not mark a fact-supported section unavailable merely by omitting all eligible facts;
- omitted additional facts do not become public claims;
- provider order within a section remains the public claim order.

---

## 7. Inference policy

### 7.1 Observation and quotation-summary claims

For facts classified as `observation` or `quotation_summary`:

- public statement = exact `StructuredFact.statement`;
- public classification = exact `StructuredFact.classification`;
- public `fact_ids` = one-element tuple containing that fact ID;
- the provider cannot rewrite or relabel the statement;
- either class may be selected as primary when all other rules pass.

### 7.2 Analysis-inference claims

An `analysis_inference` fact may become a public supporting claim only when:

- its public statement is exact fact text;
- its fact references at least two distinct source IDs;
- it is not conflict-blocked;
- its fact type maps to the requested section;
- it is not selected by `primary_claim_keys`.

This produces a uniform rule across G2 and G4. A one-source G4 run therefore cannot publish an analysis-inference claim.

The first runtime must reject, not demote, a primary selector that points to an inference claim.

### 7.3 Why inference is restricted rather than removed from the model

The generalized evidence model already permits explicit inference facts. G1.4 does not redefine them as observations. It instead requires:

```text
multi-source premise at the fact layer
+ exact fact-text projection
+ supporting-only publication
```

A future separately planned slice may evaluate clause-bound multi-fact inference or inference-primary eligibility after human validation. That is not part of the first semantic-support runtime.

---

## 8. Deterministic public claim projection

For every valid planned claim, Python creates `ClaimDraft` as follows:

```text
title          = controlled section-local title
statement      = exact StructuredFact.statement
classification = exact StructuredFact.classification
fact_ids       = (fact.fact_id,)
importance     = primary if claim_key is selected, otherwise supporting
```

### 8.1 Controlled title rule

The title must not become another assertion surface.

The planned first rule is:

```text
<fixed public section title> finding <1-based ordinal>
```

Examples:

```text
Game profile finding 1
Product positioning finding 1
Strengths finding 1
```

Titles contain no model-authored game relationship, quality judgment, comparison, causal statement, or external fact.

### 8.2 Importance and ordering

- the provider owns primary membership only;
- `primary_claim_keys` contains 1–5 unique keys;
- every key resolves to one ordinary content claim;
- selector order is membership-only;
- sections retain fixed order;
- claims retain provider order within their section;
- Python does not rerank, reorder, truncate, backfill, promote, or demote;
- inference claims are selector-ineligible and cause fail-closed rejection when selected.

---

## 9. Executive-summary derivation

The provider does not write an executive-summary section.

Python derives it after validating ordinary content claims and primary membership:

- one executive-summary supporting claim is created for each primary ordinary claim;
- each executive claim uses the same single fact, exact statement, and classification;
- executive titles use `Executive summary finding <ordinal>`;
- executive duplicates remain `supporting`;
- ordinary selected claims remain the authoritative `primary` claims;
- `top_finding_claim_ids` therefore continue to point to ordinary section claims;
- executive claims do not change primary membership;
- executive summary text is the exact first executive claim statement;
- no new connective or evaluative prose is added.

To preserve the current 48-claim public cap:

```text
ordinary planned claims ≤ 43
executive duplicates ≤ 5
total public claims ≤ 48
```

The plan must fail closed if any relationship would exceed the public bound.

---

## 10. Section summary and limitation projection

### 10.1 Available sections

For an ordinary available section:

```text
summary    = exact statement of its first projected claim
limitation = null
```

For the executive summary:

```text
summary    = exact statement of its first derived executive claim
limitation = null
```

The complete list of claims remains visible below the summary. The summary is deliberately concise rather than a second free-text synthesis surface.

### 10.2 Unavailable sections

Unavailable sections contain:

```text
summary = null
claims  = empty
```

Their public limitation uses one deterministic template selected from a Python-owned justified status:

- `insufficient_evidence`  
  `Validated facts do not support a publishable <section title> claim for this run.`

- `not_collected`  
  `The current research scope did not collect material for <section title>.`

- `source_unavailable`  
  `Planned material for <section title> was unavailable in this run.`

- `conflicting_sources`  
  `Validated facts for <section title> conflict and do not support one publishable conclusion.`

Dynamic content is limited to the fixed public section title. The provider supplies no limitation prose.

### 10.3 Status justification

The shared projector validates status against an internal coverage object and validated facts.

Priority for an unavailable section is:

```text
conflicting_sources
→ source_unavailable
→ not_collected
→ insufficient_evidence
```

Rules:

- `conflicting_sources` requires relevant conflict-tagged facts and no publishable non-conflicting claim;
- `source_unavailable` requires a Python-owned planned-but-failed coverage state;
- `not_collected` requires a Python-owned out-of-scope collection state;
- otherwise an unsupported section is `insufficient_evidence`;
- any provider status inconsistent with Python-owned coverage fails closed.

For the current selected G4 one-source profile:

```text
not_collected:
  player_feedback_themes
  competitor_comparison
  recent_developments

collected-but-may-be-insufficient:
  game_profile
  product_positioning
  core_experience_and_differentiation
  strengths
  weaknesses_and_player_pain_points
  opportunities_and_risks
  agent_summary_and_next_checks
  evidence_and_limitations
```

The checked-in G2/G1 example receives a registry-owned internal coverage plan consistent with its six checked-in source families. The coverage plan is not a public report field and does not create a new API operation.

---

## 11. Synthesizer input boundary

The current synthesizer receives complete public Source Records, including `safe_excerpt`. G1.4 selects a stricter boundary.

The future synthesizer input may contain:

```text
research object identity and revision
fixed section contract
validated Structured Facts
minimal source-scope metadata
```

Minimal source-scope metadata may contain only:

```text
source_id
source_family
source_type
collection outcome / section coverage state
source count
```

It must exclude:

```text
safe_excerpt
complete source body
source label
canonical URL prose
attribution prose
reuse-note prose
provider response
raw request
credentials
paths
logs
```

The synthesizer may see fact statements and their source references; it may not recover omitted source prose from Source Records. This makes fact extraction the sole substantive gateway into synthesis.

---

## 12. Fixture and OpenAI parity

The current fixture synthesizer directly reads final public `ReportSynthesisContent`. That would bypass the new guarantee.

The future runtime must therefore:

- replace the checked-in final-prose synthesis fixture with a checked-in provider-neutral plan fixture;
- make fixture and OpenAI synthesizers return the same internal plan type;
- run both through the same shared deterministic projector;
- update fixture provider metadata to a new explicit version;
- advance the OpenAI report-synthesis prompt and metadata to a new version;
- retain historical prompt assets byte-for-byte;
- ensure neither provider can return public prose directly.

G2 and G4 must not have different semantic-support standards.

---

## 13. Public schema and ID impact

### 13.1 Intended public shape

The selected design is intended to preserve the field-level public shapes of:

```text
automatic_research_report_v1
general_game_report_v1
current-analysis 3c.3
ClaimDraft
ReportClaim
ReportSection
ClaimEvidenceAuditRow
```

The following remain unchanged:

- twelve public section IDs and order;
- section status enum;
- `primary` / `supporting` enum;
- claim/fact/source ID formats;
- top-level automatic-report JSON keys;
- claim evidence audit shape;
- API envelope shape;
- exactly sixteen API operations.

This is an intended compatibility result, not an assumption. The runtime slice must prove exact generated-schema identity before delivery.

### 13.2 Content and identity changes

Although the field shape may remain unchanged, output identity and bytes will change.

`ClaimDraft` canonical content includes:

```text
title
statement
classification
fact_ids
importance
```

Therefore deterministic title/statement/classification/importance projection can change:

- trusted `claim-*` IDs;
- executive-summary claim IDs;
- `top_finding_claim_ids`;
- `claim_evidence_audit` claim IDs;
- rendered Markdown;
- JSON bytes;
- checked-in sample bytes;
- G2 fixture expectations;
- React test fixtures;
- download byte counts.

These are planned semantic migrations inside the existing public shape. They must be treated as explicit compatibility work, not hidden as “schema unchanged.”

Fact IDs and Source Record IDs remain unchanged when extraction output and sources are unchanged.

---

## 14. Citation-audit meaning

`claim_evidence_audit` retains its field shape and exact relationship expansion:

```text
claim
→ one validated fact
→ one or more validated sources
```

After the new projection, the public claim statement is exact fact text, so the audit can safely support the narrower statement:

> The published claim text is projected from the cited validated fact, and the audit proves the fact/source relationship resolves.

It must still not be described as:

- source credibility scoring;
- independent factual verification;
- source freshness scoring;
- provider-wide accuracy;
- fact-to-source semantic-verifier output;
- human usefulness evidence.

---

## 15. React evidence-inspector consequence

The existing inspector already renders claim, classification, importance, fact statements, and Source Records. No new API field is required for the selected first runtime.

A future runtime should align the visible trust copy to the stronger but bounded guarantee:

- observation/source-summary claims use exact validated fact text;
- inference claims, when present, are explicitly supporting and multi-source at the fact layer;
- audit resolution is not source credibility or independent external verification.

The UI must not claim that the system has independently verified the source’s truth.

Any frontend copy change requires focused accessibility, focus-continuity, reflow, and browser acceptance, but it does not require another operation or browser storage.

---

## 16. Failure behavior

The complete synthesis publication fails closed on:

- missing or extra content sections;
- reordered content sections;
- invalid available/unavailable branch;
- unknown or duplicate claim key;
- unknown or duplicate fact reference;
- repeated fact across ordinary planned claims;
- section/fact-type mismatch;
- selected inference claim;
- one-source inference publication;
- conflict-blocked fact publication;
- zero or more than five primary keys;
- unknown selector key;
- a section with eligible facts incorrectly marked unavailable;
- unjustified `not_collected`, `source_unavailable`, or `conflicting_sources`;
- ordinary claim count over 43;
- projected total claim count over 48;
- public validation failure;
- trusted-ID failure;
- citation-audit failure;
- rendering or JSON-export failure.

There is:

```text
zero retry
zero fallback
zero repair
zero post-hoc demotion
zero post-hoc promotion
zero truncation of provider selections
zero silent section reassignment
zero partial publication
```

---

## 17. Preserved runtime boundaries

The future runtime candidate must preserve:

- one structured fact-extraction call;
- one report-plan synthesis call;
- two provider calls maximum;
- `store=False`;
- `max_retries=0`;
- no tools;
- no web search;
- no model verifier;
- no second source;
- no new provider role;
- no raw provider response retention;
- no report history;
- no Project Record write;
- no browser storage;
- exactly sixteen API operations;
- current-analysis schema `3c.3`;
- G4 exact-ID IGDB query and fields;
- token cleanup before OpenAI;
- D1 Valid Fail;
- C1 experimental/optional;
- A1 non-evidence;
- G4 experimental;
- G4.2.2 Fail;
- G4.2.3.1 invalid/outside accepted authority;
- G5 withdrawn/unexecuted until separately resumed.

---

## 18. Remediation decisions

| Option | G1.4 decision |
| --- | --- |
| Prompt-only strengthening | Rejected as a publication guarantee; may remain supporting instruction only. |
| Deterministic fact text | Selected as the first-runtime semantic guarantee. |
| Clause-to-fact provider contract | Deferred; useful future readability option after human validation, but not needed to close the first defect. |
| Restricted inference | Selected: exact fact text, at least two distinct sources, supporting-only. |
| Third model verifier | Rejected for the first runtime; changes the two-call boundary and remains circular/non-deterministic. |
| Lexical/entity guard | Optional defense-in-depth only; cannot replace exact projection. |
| Human review/documentation only | Retained for product acceptance, not accepted as automatic-publication protection. |
| Second source first | Rejected ordering; additional sources do not fix synthesis entailment. |

---

## 19. Verification contract for the future runtime

### 19.1 Static and schema gates

Prove:

- current pushed baseline and exact changed scope;
- public JSON schema hash/structure unchanged, or stop for explicit migration approval;
- exact sixteen-operation route inventory;
- exact G4 IGDB query/fields parity;
- historical prompt assets unchanged;
- new provider-plan schema object root;
- exact eleven content sections;
- nested plain `anyOf`;
- zero `oneOf`, discriminator, `uniqueItems`, or unsupported composition;
- no `safe_excerpt` or complete Source Record in synthesizer input;
- no temporary key leakage;
- no provider-authored claim/summary/limitation prose surface;
- production `store=False`;
- call budget remains one extraction plus one synthesis.

### 19.2 Projection tests

Cover:

- observation exact projection;
- quotation-summary exact projection;
- deterministic title and ordinal;
- one-fact public claim;
- classification derivation;
- 1 and 5 primary boundaries;
- 0 and 6 primary rejection;
- duplicate/unknown claim keys;
- duplicate/unknown fact IDs;
- wrong-section fact rejection;
- provider order preservation;
- selector membership without reorder;
- inference supporting success with two distinct sources;
- one-source inference rejection;
- inference-primary rejection;
- conflict-blocked publication;
- executive-summary derivation;
- ordinary ≤43 and total ≤48 bounds;
- deterministic unavailable limitation templates;
- status/coverage mismatch rejection;
- unchanged source and fact IDs;
- expected claim-ID migration.

### 19.3 Regression cases from the successful G1.3 run

Freeze offline plan regressions demonstrating that the following cannot cross publication:

```text
direct sequel and core entry
genre mix differentiates product positioning
perspectives diversify player experience
stands out / innovation without a strength_signal fact
free-text section-summary positioning or evaluation
```

Expected behavior with the same validated Zelda II facts:

- `game_profile` remains available from exact game-profile facts;
- `core_experience_and_differentiation` may be available only from exact `core_experience` facts;
- `product_positioning` is unavailable unless a `product_positioning` fact exists;
- `strengths` is unavailable unless a `strength_signal` fact exists;
- one-source inference cannot publish;
- summaries contain exact first-claim text only;
- no source excerpt can bypass the fact set.

### 19.4 Shared-path gates

Run offline fake/fixture verification through:

- checked-in G1 wrapper;
- G2 FastAPI response projection;
- G2 React fixture and evidence inspector;
- selected G4 fake source path;
- CLI checked-in report;
- Markdown/JSON equality;
- trusted claim IDs and audit;
- full Python regressions;
- strict mypy;
- Ruff;
- frontend typecheck;
- canonical Vitest;
- production build;
- applicable browser/focus/reflow gates if frontend copy changes.

No live Twitch, IGDB, OpenAI, Wikidata, Steam, credential, or `.env` gate is part of implementation verification.

---

## 20. Acceptance criteria

The future runtime is acceptable only when all of the following are true:

1. No provider-authored substantive claim title or statement enters public output.
2. Every public claim statement is byte-for-byte equal to its sole cited fact statement.
3. Every public claim classification equals that fact’s classification.
4. Section placement passes the fixed fact-type matrix.
5. A generic profile or genre fact cannot make a positioning or strength section available.
6. Analysis-inference claims require at least two distinct source IDs and are supporting-only.
7. A one-source G4 report publishes no analysis-inference claim.
8. Section summaries are deterministic projections of claims.
9. Unavailable limitations use fixed Python templates and justified statuses.
10. `safe_excerpt` is absent from substantive synthesis input.
11. Fixture and OpenAI paths use the same provider-neutral plan and projector.
12. Temporary keys are absent from public models, logs, API, Markdown, JSON, React, and downloads.
13. Public schema identity is proven; otherwise the slice stops for migration approval.
14. Claim-ID and output-byte migrations are fully enumerated and updated.
15. One extraction, one synthesis, `store=False`, zero retry/fallback/repair remain true.
16. Exactly sixteen API operations remain.
17. G2 and G4 expose the same semantic-support guarantee.
18. No D1, C1, A1, G4, G4.2.2, G4.2.3.1, or G5 authority is reinterpreted.
19. Automated verification remains offline and secret-free.
20. The successful G1.3 run remains a single-case diagnostic success with semantic limitation, not retroactive provider acceptance.

---

## 21. Stop conditions

Stop the future runtime slice if:

- GitHub `main` moves with overlapping report-contract changes;
- the selected design requires a third model call;
- public schema identity cannot be preserved and schema migration is not separately approved;
- the OpenAI structured-output subset cannot represent the plan safely;
- fixture and OpenAI paths cannot share one plan/projector;
- `safe_excerpt` or source-body prose remains necessary for synthesis;
- claim-ID migration cannot be fully enumerated;
- exact output/sample/download compatibility cannot be reconciled;
- a required test, type, lint, build, browser, or static gate fails;
- implementation requires a second source, query/field change, history, persistence, Route 4, refinement, or G5;
- implementation requires retry, repair, fallback, raw-response retention, or credential exposure;
- implementation would reinterpret D1, C1, A1, G4.2.2, or G4.2.3.1.

---

## 22. Product sequencing consequence

The recommended product order is confirmed:

```text
semantic-support runtime
→ human validation
→ second source
→ report history
→ refinement
```

Reasoning:

- human validation should evaluate an evidence inspector whose semantic promise is already trustworthy;
- a second source increases evidence coverage but does not repair claim entailment;
- report history should not persist a report contract known to overstate semantic support;
- refinement needs stable fact/claim ownership and predictable identity changes;
- stronger public positioning must follow, not precede, the semantic-support guarantee.

G4 may remain available as an experimental manual smoke surface while the current limitation is disclosed. It is not the accepted default report journey.

---

## 23. Separately approval-gated runtime candidate

The planning-selected next runtime candidate is:

> **Phase 6G-G1.5 — Deterministic Claim-to-Fact and Grounded Section Narrative Runtime Hardening**

Classification:

```text
shared automatic-report backend/runtime hardening
+ fixture/OpenAI internal contract migration
+ bounded React trust-copy alignment when required
+ zero new user story
```

G1.5 is not approved by this planning document. It requires a separate explicit runtime approval before repository changes begin.

Suggested runtime scope:

- introduce the provider-neutral report plan;
- migrate fixture and OpenAI synthesizers to it;
- remove substantive Source Record prose from synthesis input;
- implement the section/fact-type matrix;
- implement deterministic claim, executive-summary, summary, and limitation projection;
- enforce inference and primary policy;
- update versioned prompt/provider metadata;
- migrate checked-in fixture/sample/test outputs;
- align evidence-inspector trust wording;
- update affected authority documentation;
- preserve every boundary listed in this plan.

---

## 24. Planning closure statement

Phase 6G-G1.4 closes with an implementation-ready evidence contract and no runtime delivery.

The selected principle is:

> **The LLM may choose supported material and bounded importance; only deterministic Python may turn validated facts into public report prose.**

No repository file, branch, worktree, commit, pull request, tag, Release, credential, provider request, or retained artifact was created by this planning work.
