# Phase 6G-G1 generalized evidence and automatic-report foundation contract

## Status and product boundary

Phase 6G-G1 is the shipped bounded Python and CLI foundation for producing a
fixed-form game research report from one checked-in research source packet. The
default path is deterministic and offline. An optional OpenAI path may extract
structured facts and select a bounded fact-reference/status/primary-membership
plan from the same packet. Shared Python alone projects exact public fact text,
classification, titles, summaries, limitations, and executive duplicates before
existing trusted-ID, relationship, rendering, and export validation.

This is not game-name-to-live-research. G1 adds no source acquisition, URL
fetching, crawler, browser research, FastAPI operation, React or Streamlit
surface, project persistence, or report history. It does not expand accepted
`cmp-*` / `fb-*` evidence or change the current `3c.3` analysis path.

### Later G2 delivery relationship

`Phase 6G-G2 — Checked-In Automatic Report Preview, Evidence Review, and Download
MVP` leaves every G1 pipeline, model, prompt, provider, packet, fixture, schema,
rendering, and CLI contract unchanged. G2 reuses the existing report service behind
exactly two example-only FastAPI operations and adds one `Automatic Report` React
destination for explicit preview, claim → fact → source review, and Markdown/JSON
download from the current response.

G2 does not add game-name orchestration, live source acquisition, provider calls,
source URL fetching, persistence, Project Records integration, automatic saving,
or report history. Its sole checked-in synthetic example is a bounded foundation
proof, not representative market evidence.

### Later G7 presentation relationship

`Phase 6G-G7 — North-Star Primary Route and Advanced Tools Shell MVP`
changes only presentation. The selected G4 one-source profile report now appears
on the default `Research a game` path, while this contract's checked-in
synthetic catalogue appears only under Advanced → Examples and technical demos →
Automatic report technical demo. Both keep one strict current-result owner and
present only their compatible result. G7 changes no G1/G1.5.1 packet, fact, claim,
section, provider, schema, FastAPI, download, persistence, or history contract.
G6 remains planning for future multi-source coverage; G7 does not implement it.

### Later G8A structured-projection relationship

Phase 6G-G8A — Deterministic Structured-Fact Projection and Text-Only Extraction
Runtime Foundation retains the shared trusted validation/publication core but
splits private draft ownership before it. The selected IGDB adapter constructs one
frozen typed projection and typed limitation events alongside the exact pre-G8A
canonical content text. A report-domain projector creates fixed structured-
metadata and limitation drafts without trusted IDs. Only declared bounded summary
and storyline segments enter extractor v2; zero extracted drafts are valid before
the deterministic-first merge. Exact owner slots, canonical locators, allowed
types/classifications, per-segment maxima, per-section caps, total 15 selected
drafts, and the existing 43 publishable/64 extraction ceilings fail closed before
trusted fact validation.

The checked-in fixture provider still reads the exact checked-in
FactExtractionContent and preserves its legacy free-text locators, IDs, provider
metadata, claim/audit relationships, and Markdown/JSON bytes. Optional OpenAI
execution over a checked-in packet uses declared generic body segments instead.
The selected path keeps exactly one extraction and one flat primary-fact-selection
call, both store false with zero retry, fallback, repair, or third call. G8A changes
no public schema, API operation, source request, frontend, persistence, history, or
multi-source authority. Its selected G4 IDs and rendered bytes migrate
deterministically under the checked-in G8A test manifest.

### Later G4 reuse relationship

`Phase 6G-G4 — Selected IGDB Game-Profile Source-to-Automatic-Report MVP`
originally left the packet, fixture outputs, shared OpenAI prompts and provider
metadata, IDs, sections, schema, renderer, CLI, G2 response, and synthetic
download bytes unchanged. G1.1 later advanced the shared OpenAI report-synthesis
prompt and safe metadata to v2 for the existing primary-count invariant; G1.2
advanced only that shared synthesis boundary to v3 with a provider-only
available/unavailable section shape. G1.2.1 subsequently corrects only that
provider schema's composition to a plain nested `anyOf` union. G1.3 then advances
the shared provider contract to v4: temporary provider-only claim keys plus a
structurally bounded top-level 1–5 selector express the model's primary choices,
and Python projects only that exact membership. G4 reuses the current shared
contract. G4 extracts the existing validated-material pipeline
into `run_research_report_from_validated_materials()`. The checked-in
`run_research_report_example()` wrapper still loads/normalizes its registry packet
and delegates to that core.

G4's separate application service preflights the OpenAI-only report provider,
reacquires and strictly projects one exact-ID IGDB game-profile source, completes
token cleanup, directly constructs one `ResearchObject`, `SourceRecord`, and
`ValidatedSourceMaterial`, then delegates to the same core. It never assigns the
packet-only `checked_in_fixture` collection marker to live material. The same core
remains the sole owner of extraction, fact/claim IDs and validation, section
statuses, top findings, citation audit, rendering, export, and atomic in-memory
publication.

The selected path is one third-party game-profile source and one current response.
It adds no second source, player reviews, competitor/market/recent-announcement
collection, report/project persistence, history, refinement, prompt/provider role,
or automatic-report schema migration. Its full source/route/React contract is
[documented separately](../sources/selected_igdb_game_profile_automatic_report_contract.md).

### Phase 6G-G1.1 synthesis-contract alignment

`Phase 6G-G1.1 — Automatic-Report Primary-Claim Synthesis Contract Alignment
Hardening` corrected only the shared optional OpenAI report-synthesis instruction
boundary. At G1.1 delivery, the report synthesizer changed to
`openai-research-report-synthesizer-v2` while the byte-preserved
`report_synthesizer_v1.txt` remained a historical versioned prompt asset.

The v2 prompt and the internal `ReportSynthesisContent.sections` structured-output
description both state the existing report-wide invariant: exactly twelve supplied-
order sections, 1–5 primary claims across the whole report, every remaining claim
supporting, and no unsupported or unavailable-section claim invented to satisfy the
minimum. Python `validate_report_synthesis()` remains authoritative. It rejects zero
or more than five primary claims with a safe actual count, accepts the one/five
boundaries, and never promotes, demotes, truncates, reorders, or rewrites provider
importance.

Offline deterministic fake regressions cover zero, one, five, and six primary claims
through both the checked-in G1 wrapper and selected G4 shared path. One extraction,
one synthesis, `store=False`, zero retries, zero fallback, and publication fail-
closed remain unchanged. G1.1 makes zero live calls and changes no public schema,
field, ID rule, citation meaning, section/status order, top-finding contract, fixture
path/bytes, API operation, CLI contract, frontend, source, persistence, privacy, or
retention behavior.

### Phase 6G-G1.2 section-status synthesis-contract alignment

`Phase 6G-G1.2 — Automatic-Report Section-Status Synthesis Contract Alignment
Hardening` corrects only the shared optional OpenAI synthesis boundary for the
existing section-status contract. A manual real-provider diagnostic supplied the
structural defect input only: extraction succeeded and the report-wide primary
count already satisfied G1.1, while synthesis returned `available` sections with
a null summary or no claims. That diagnostic is not an accepted provider
checkpoint, and no real request, response, IDs, prose, or dashboard artifact is
retained in the repository.

At G1.2 delivery, the synthesizer loaded
`openai-research-report-synthesizer-v3`; the v1 and v2 prompt assets remained
byte-preserved historical versions. Its provider-only,
status-discriminated structured-output model requires an `available` section to
have a nonempty supported summary and at least one supported claim. Each
unavailable status—`insufficient_evidence`, `not_collected`,
`source_unavailable`, or `conflicting_sources`—instead requires a nonempty
limitation and exactly zero claims, while permitting a null or supported summary.
The parsed provider-only value is explicitly converted into the existing
`ReportSynthesisContent`.

Existing `ReportSectionDraft` and `ReportSection` status validators,
`validate_report_synthesis()`, exact section order, fact-reference and
classification checks, duplicate-claim checks, primary-count validation, citation
audit, and fail-closed publication remain authoritative. Invalid output is rejected
with a stage-specific, detail-free `provider_execution` message; it is never
repaired by changing status, fabricating a summary or limitation, or adding,
dropping, or rewriting claims.

Offline synthetic verification retains one extraction, one synthesis, zero retry
or fallback, and production `store=False`. G1.2 makes zero live provider calls and
changes no public `automatic_research_report_v1`, `general_game_report_v1`, or
current-analysis `3c.3` schema; field, status enum, ID, citation, section/order,
top-finding, API, CLI, fixture/sample byte, source, frontend, persistence, privacy,
or retention contract.

### Phase 6G-G1.2.1 OpenAI section-union schema compatibility correction

`Phase 6G-G1.2.1 — OpenAI Section-Union Structured-Schema Compatibility
Correction` changes only the provider-only composition used by the unchanged v3
report synthesizer. G1.2's explicit Pydantic `status` discriminator generated a
nested `oneOf` plus `discriminator`. The current
[OpenAI Structured Outputs supported-schema guidance](https://developers.openai.com/api/docs/guides/structured-outputs#supported-schemas)
lists nested `anyOf` as supported, requires an object rather than `anyOf` at the
root, and does not list `oneOf` or `discriminator` in the supported subset.

G1.2.1 therefore removes only the explicit discriminator. The mutually exclusive
`status` literals still select the provider-only available or unavailable model,
while Pydantic now emits a two-branch nested `anyOf`. The root remains an object;
every object still rejects extra fields and requires every property; the twelve-
section bounds, available summary/claim bounds, unavailable limitation/zero-claim
bounds, and nullable fields remain unchanged. Successful output is still explicitly
converted to `ReportSynthesisContent`, and all authoritative Python validators and
fail-closed publication remain unchanged. No status, summary, limitation, claim, or
importance is rewritten after parsing.

The v3 prompt and `openai-research-report-synthesizer-v3` metadata are unchanged;
the v1 and v2 prompt assets remain byte-identical. Production remains `store=False`
with one extraction, one synthesis, zero retry, zero fallback, and no repair call.
Offline synthetic verification makes no live provider call and changes no public
schema, fixture or sample bytes, API or CLI contract, source, frontend, persistence,
privacy, or retention behavior. The manual failure observation remains diagnostic
input only and is not a provider checkpoint or provider acceptance.

### Phase 6G-G1.3 structurally bounded primary-claim selection contract

`Phase 6G-G1.3 — Structurally Bounded Primary-Claim Selection Contract` hardens
only the shared optional OpenAI provider contract. A later manual local diagnostic
showed that v3 could satisfy the G1.2/G1.2.1 section shape yet independently mark
one primary in each of six available sections. Fact extraction, the twelve supplied-
order sections, available/unavailable obligations, and publication fail-closed all
worked; authoritative Python correctly rejected the resulting six-primary report.
That structural observation is not an accepted checkpoint, provider-wide result, or
G4 pass, and no real game, provider ID, source/fact/claim ID, prose, request,
response, prompt, log, or dashboard artifact is retained in the repository.

At that delivery, the synthesizer loaded `report_synthesizer_v4.txt` and reported
`openai-research-report-synthesizer-v4`; v1, v2, and v3 remain byte-preserved
historical prompt assets. Provider-only claims no longer reuse public `ClaimDraft`
and no longer output `importance`. Each instead carries one temporary
`claim_key`, bounded to 80 characters and the `draft-*` lowercase pattern. A
required top-level `primary_claim_keys` tuple has schema-level `minItems:1` and
`maxItems:5`. Every temporary key is current-call-only, non-public, non-evidence,
non-persistent, non-exported, and not a trusted claim ID.

The model still owns which 1–5 claims are primary. Python only validates that claim
keys are report-unique, selector keys are unique, and every selected key resolves
to exactly one claim; duplicate or unknown relationships fail closed with the same
sanitized `provider_execution` error. It then traverses the original sections and
claims, projects selected membership to `importance="primary"` and every unselected
claim to `importance="supporting"`, discards both temporary-key surfaces, and
validates the unchanged public `ReportSynthesisContent`. Selector order never
reorders sections, claims, trusted IDs, or top findings. Python does not rank,
truncate, demote a sixth selection, auto-select, backfill, repair, or infer
importance from section, position, prose, or fact count.

Public `ClaimDraft`, `ReportClaim`, canonical claim payloads and IDs, exact section
order and statuses, citation audit, top-finding traversal, fixtures, samples, CLI,
G2/API responses, and the generic `validate_report_synthesis()` 1–5 defensive
authority remain unchanged. The provider schema retains an object root, the G1.2.1
plain nested two-branch `anyOf`, required properties, and
`additionalProperties:false`; it adds no `oneOf`, discriminator, `uniqueItems`, or
unsupported composition. Production remains one extraction, one synthesis,
`store=False`, zero retry, zero fallback, zero repair, and fail-closed publication.
Implementation verification is offline and synthetic, makes zero live calls, and
establishes no provider acceptance.

### Phase 6G-G1.5 deterministic semantic-support projection

`Phase 6G-G1.5 — Deterministic Claim-to-Fact and Grounded Section Narrative
Runtime Hardening` implements the selected contract from the checked-in
[G1.4 planning authority](phase_6g_g1_4_claim_to_fact_section_summary_semantic_support_contract_planning.md).
It changes both fixture and OpenAI synthesis to the same strict, frozen, private
`ReportSynthesisPlan`. The provider plans exactly eleven ordinary content sections
in fixed order. A plan claim contains only a bounded temporary `draft-*` key and
one supplied validated fact ID; the top-level selector contains 1–5 unique ordinary
claim keys. The plan has no title, statement, classification, importance, summary,
limitation prose, executive section, or trusted-ID creation surface.

The shared provider-neutral projector validates the complete plan without repair.
It rejects missing, extra, duplicate, unknown, or reordered sections; duplicate or
unknown keys/facts; repeated ordinary facts; cross-object/revision references;
conflict-blocked facts; wrong-section placement under the fixed fact-type matrix;
coverage/status mismatches; inference-policy violations; and the 43 ordinary / 48
total claim ceilings. A publishable ordinary claim has the controlled title
`<fixed section title> finding <ordinal>`, exact `StructuredFact.statement`, exact
classification, and exactly that fact ID. Provider order is preserved. Available
section summaries equal the first exact claim statement. Unavailable limitations
come only from four Python-owned templates justified by typed registry/G4 coverage
and the priority conflict → source unavailable → not collected → insufficient.

Only observation and quotation-summary facts may be primary. An
`analysis_inference` fact may publish only as supporting, with exact fact text, at
least two distinct source IDs, no blocking conflict, and correct section mapping;
therefore one-source G4 cannot publish an inference. Python derives one supporting
executive-summary duplicate for each ordinary primary in ordinary traversal order,
with the same one fact, statement, and classification. Top findings continue to
reference only the authoritative ordinary primaries.

The OpenAI prompt/metadata advance to
`report_synthesizer_v5.txt` / `openai-research-report-synthesizer-v5`; v1–v4 are
byte-preserved historical assets. Synthesizer input now contains only research
identity/revision, fixed sections, validated Structured Facts, minimal source
family/type/outcome metadata, and private coverage. It excludes complete source
bodies, `safe_excerpt`, canonical URLs, source labels, attribution, and reuse
prose. Fixture metadata advances to
`checked-in-report-plan-fixture-v2` / `fixture-report-planner-v2`, and the old
public-prose fixture is replaced by `fixture_report_plan.json`.

Public field shape remains exactly `automatic_research_report_v1` /
`general_game_report_v1`, and current analysis remains exactly `3c.3`; generated
claim IDs, top-finding IDs, audit IDs, Markdown, and download bytes intentionally
migrate because public semantic content changes. Source and fact IDs remain
unchanged. Claim → fact semantic identity is hardened, but source-to-fact truth,
credibility, freshness, and provider-wide factual accuracy are not independently
verified. The prior successful manual publication remains one single-case live
smoke that exposed semantic-support limitations, not provider acceptance. G4
remains experimental; G4.2.2 remains Fail, G4.2.3.1 remains invalid/outside
accepted authority, and G5 remains withdrawn and unexecuted.

### Phase 6G-G1.5.1 deterministic allocation and primary-fact selection

`Phase 6G-G1.5.1 — Deterministic Section Allocation and Provider Fact-Selection
Contract Correction` retains G1.5's exact fact-text semantic-support safety but
corrects a later runtime diagnostic: the provider could lawfully omit ordinary
facts, reuse one generic profile fact across semantic sections, and recompute status
despite Python already owning the fact-type matrix. G1.5 failed those invalid
relationships closed as designed; no raw request, response, game, source body, ID,
or manual diagnostic artifact is retained. The correction removes the redundant
second semantic-allocation boundary instead of weakening validation.

Extraction remains the sole model-owned source-to-fact semantic classification
boundary. After extraction validation, Python traverses the fixed eleven ordinary
sections and the validated fact tuple, publishes every lawful fact exactly once,
and maps each validated `fact_type` through the fixed matrix to its sole section.
Conflict-blocked facts do not publish. `analysis_inference` publishes only as
supporting when it resolves to at least two distinct sources. The ordinary inventory
must contain 1–43 publishable facts and at least one eligible primary candidate;
zero, 44, or inference-only candidates fail before the selector is invoked.

Python derives each ordinary status structurally. A section with a publishable fact
is `available`; otherwise a blocked relevant fact yields `conflicting_sources`, and
only then does fixed coverage distinguish `source_unavailable`, `not_collected`, or
`insufficient_evidence`. `available` means only that at least one lawful publishable
claim exists. It does not establish completeness, adequacy, quality, credibility,
freshness, representativeness, usefulness, source truth, or provider-wide factual
accuracy. Python does not infer fact type from statement/source prose and the
selector cannot repair extractor omission or misclassification.

The fixture and OpenAI second stage share one strict flat
`ReportFactSelectionPlan`. Its sole property is `primary_fact_ids`, structurally
bounded to 1–5 supplied IDs. Candidates exclude inference and conflict-blocked
facts and expose only fact ID, deterministic section ID, subject, exact statement,
classification, distinct-source count, and optional limitation. Input also contains
research object identity/title/revision; it excludes source IDs/records/bodies,
excerpts, URLs, attribution/reuse prose, coverage, section contracts, claims, and
report structure. Duplicate, unknown, malformed, or ineligible selection fails
closed. Selector order is membership-only and does not reorder facts, sections,
claims, the executive summary, or Top findings.

Python publishes the complete inventory using exact fact statement/classification,
one fact per ordinary claim, fixed titles, first-claim available summaries, fixed
unavailable limitations, and supporting executive duplicates for selected ordinary
primaries. There is no provider prose, section/status output, ordinary-fact subset,
retry, repair, fallback, third call, or selector-authored semantic allocation. The
OpenAI prompt/metadata advance to `report_synthesizer_v6.txt` /
`openai-research-report-synthesizer-v6`; v1–v5 remain byte-preserved. Fixture
metadata advances to `checked-in-primary-fact-selection-fixture-v3` /
`fixture-primary-fact-selector-v3` and
`fixture_primary_fact_selection.json` replaces the G1.5 plan fixture.

Public shapes remain exactly `automatic_research_report_v1` /
`general_game_report_v1` and current analysis remains `3c.3`. The checked-in six
source IDs, sixteen fact IDs, sixteen claim IDs, four Top-finding IDs, and sixteen
audit IDs remain exact. Substantive checked-in report content remains exact; only
provider metadata and the resulting sample/download bytes migrate. Exactly sixteen
API operations remain. G4 reuses the corrected shared boundary but remains
experimental and one-source/current-response-only. No live provider acceptance,
human validation, second source, history, refinement, persistence, privacy,
retention, D1/C1/A1 remediation, or G5 authority is added.
## Checked-in source packet

`research_source_packet_v1` is strict, immutable, and rejects extra fields. It
contains `schema_version`, `packet_id`, `label`, `description`, one
`research_object`, 1–12 `sources`, and `packet_limitations`.

The research-object input contains a 1–200 character title, canonical source,
canonical source ID, required validated HTTP(S) canonical URL, and positive
revision. Python derives `game-<12 lowercase hex>` from its normalized canonical
payload.

Each source contains a unique safe `source_key`, one of the six bounded source
families, source type and label, HTTP(S) URL, provider source ID, aware retrieval
and optional publication timestamps, optional language/platform/region/time
scope, attribution, reuse note, content, and the sole allowed collection method
`checked_in_fixture`. Publication cannot be later than retrieval. Each source
body is 1–8,000 Unicode characters and the packet total is at most 48,000.
Duplicate keys or canonical URL/provider-ID records fail closed.

The six packet classifications are:

- `identity_official_metadata`
- `official_product_page`
- `official_announcement`
- `player_feedback`
- `competitor_context`
- `analyst_supplied`

They remain the packet classifications. G4 may reuse the existing
`identity_official_metadata` Source Record family, but its independent adapter
directly constructs validated material and visibly identifies IGDB as a third-
party database—not an official developer/publisher statement.

Python creates each public Source Record and its deterministic
`src-<12 lowercase hex>` from research-object identity/revision, source key,
canonical URL, provider source ID, and the source content SHA-256. The public
record includes safe metadata, digest, validation outcome, and an excerpt of at
most 500 characters. The complete source body exists only in process-local
validated material.

## Structured facts and report claims

A provider-neutral extractor returns 1–64 untrusted fact drafts without trusted
IDs or provider metadata. Fact types are `game_profile`, `product_positioning`,
`core_experience`, `strength_signal`, `weakness_signal`,
`player_feedback_signal`, `competitor_signal`, `recent_development`,
`opportunity_signal`, `risk_signal`, `next_check`, and `limitation`.
Classifications are exactly `observation`, `quotation_summary`, and
`analysis_inference`.

Each fact has 1–8 unique source references. Python rejects unknown sources,
duplicate references, cross-object relationships, and duplicate canonical
facts, then derives `fact-<12 lowercase hex>` from normalized content,
references, and research-object identity/revision.

The synthesizer receives only the validated research object, minimal source-scope
metadata, validated facts, the fixed section contract, and typed private coverage—
never complete source bodies or safe Source Record prose. It returns the private
fact-reference plan described above. Python projects each ordinary public claim
from exactly one fact, derives controlled claim and executive-summary content, and
then applies the existing defensive `ReportSynthesisContent` validation. The whole
public report has 1–48 claims and 1–5 ordinary primary claims. Python derives
`claim-<12 lowercase hex>` from object identity, section, projected claim content,
and its sole fact ID.

Classification and statement are exact fact properties rather than model-authored
claim fields. Observation and quotation-summary facts may be primary or supporting.
Inference remains exact, multi-source, non-conflicting, and supporting-only; no
lexical reclassification or Python-generated inference prose is permitted.

## Fixed report sections

Every report contains these section IDs exactly once and in this order:

1. `executive_summary`
2. `game_profile`
3. `product_positioning`
4. `core_experience_and_differentiation`
5. `strengths`
6. `weaknesses_and_player_pain_points`
7. `player_feedback_themes`
8. `competitor_comparison`
9. `recent_developments`
10. `opportunities_and_risks`
11. `agent_summary_and_next_checks`
12. `evidence_and_limitations`

A section status is exactly `available`, `insufficient_evidence`,
`not_collected`, `source_unavailable`, or `conflicting_sources`. Available
sections require a summary and at least one claim. Every other status requires a
limitation and permits no claims. Missing, extra, duplicate, unknown, or reordered
sections fail closed.

Top findings are the ordered 1–5 primary claims, preserving section order and
provider order within a section. Python derives them without another model call,
scoring, reranking, or randomness.

## Citation validation and publication

For every claim, Python builds one `claim_evidence_audit` row containing the
claim and section IDs plus exact resolved fact and source IDs. Publication is
blocked by a missing or duplicate row, dangling fact or source, wrong prefix,
cross-object/revision link, source-less supporting fact, or mismatched
expansion. The existing `3c.3` `evidence_audit` keeps its current meaning.

The independent strict JSON schema is `automatic_research_report_v1`; its
report contract is `general_game_report_v1`. Its exact top-level fields are:

```text
schema_version
report_contract_version
report_id
research_object
source_records
structured_facts
report_claims
sections
top_finding_claim_ids
claim_evidence_audit
provider_metadata
generated_at
markdown
```

Python owns the injected/testable `report-<12 lowercase hex>` ID and aware UTC
clock. The deterministic Markdown renderer includes the foundation disclosure,
trace, top findings, all twelve sections, citation audit, fact register, and
Source Register. It escapes dynamic Markdown, exposes claim → fact → source
links, omits complete source bodies, and ends with one LF.

The public files never contain complete source bodies, raw provider responses or
requests, credentials, local or fixture paths, hidden reasoning, or arbitrary
exception details.

## Providers and configuration

The default fixture providers read only registry-owned checked-in outputs,
strictly parse them, perform no network or environment lookup, and retain
nothing. Their metadata is:

```text
checked-in-fact-fixture-v1 / fixture-fact-extractor-v1
checked-in-primary-fact-selection-fixture-v3 / fixture-primary-fact-selector-v3
```

The optional mode is independent from the existing competitor-summary provider:

```text
GMI_RESEARCH_REPORT_PROVIDER=mock|openai
GMI_RESEARCH_REPORT_OPENAI_MODEL=<explicit model>
OPENAI_API_KEY=<local secret>
```

`mock` is the default. The research-report path never borrows `OPENAI_MODEL` and
never silently falls back. OpenAI mode fails closed if its key or explicit model
is missing.

The OpenAI adapters use `responses.parse`, strict Pydantic output models, and
`store=False`. Extraction and synthesis may each make at most one call, for a
maximum of two calls per report; extractor failure prevents synthesis. The
client uses a 30-second timeout and `max_retries=0`. There are no retries,
tools, web search, background requests, provider storage, or fallback.

Current prompt versions are `openai-research-fact-extractor-v1` and
`openai-research-report-synthesizer-v6`; synthesizer v1–v5 remain byte-preserved
historical assets. They identify supplied material as untrusted data, reject
embedded instructions and model-memory completion, preserve supplied IDs, and
request only strict structured output without chain of thought. The v6 selector
returns only 1–5 `primary_fact_ids`; Python owns every public claim/section field,
all ordinary inclusion, unique section allocation, and structural status.
Extraction is wrapped in `<untrusted_research_source_packet>`; selection is wrapped
in `<primary_fact_selection_input>` and contains no complete source bodies or
source-record fields.
## CLI and lifecycle

From the repository root, enter `backend/`, then list the sole checked-in
synthetic proof without loading provider settings:

```powershell
cd backend
python -m game_market_intel.cli research-report list
```

From `backend/`, produce a current-response pair:

```powershell
python -m game_market_intel.cli research-report run synthetic-foundation `
  --markdown-out C:\tmp\gmi-g1-report.md `
  --json-out C:\tmp\gmi-g1-report.json
```

Only registry IDs are accepted. There is no arbitrary packet path, URL, save,
history, or project-storage argument. The complete result is built in memory,
then Markdown and JSON are staged and replaced as a recoverable pair. A pipeline
or write failure leaves no partial success and emits a bounded error.

G1 outputs current-run Markdown and JSON files only. It does not implement recent
report history. It creates no default storage root, Project Record, saved packet,
model-response archive, browser storage, latest-five list, or eviction behavior.

## Compatibility, security, and verification

Existing `run_sample_analysis`, `run_custom_analysis`, CLI commands,
`AnalysisResult`, `AnalysisExport`, schema `3c.3`, Markdown, `evidence_audit`,
`source_register`, evidence IDs, and competitor-summary providers remain
separate and compatible. The current FastAPI wrapper has exactly sixteen
method/path operations: the original thirteen remain unchanged, G2 owns only the
checked-in example catalogue/run pair, and G4 owns only the selected exact-ID IGDB
game-profile run.

G1 tests cover strict packet bounds, deterministic IDs, malformed provider output,
source/fact/claim reference failures, exact section and status rules,
classification safety, top-finding order, citation-audit completeness, raw-body
omission, both providers through injected fakes, two-call policy, sanitized
errors, atomic CLI output, and current-analysis compatibility. G2 adds focused API,
strict frontend-contract, lifecycle, evidence-review, download, regression, and
browser coverage. G4 adds offline fake-only query/projection/URL/bounds/lifecycle,
generic-core compatibility, selected binding, API/TypeScript guard, unified
presenter, failure recovery, and mandatory browser coverage. Required static,
Python, current-report, CLI, frontend, and browser gates remain delivery stop
conditions. Automated verification performs no live Twitch, IGDB, or OpenAI call;
G4 ships a configured live capability, not a live-provider quality checkpoint.
