# Phase 6G-G0 — Game-Name-to-Automatic-Research-Report North-Star Rebaseline and LLM / Evidence / Report-History Boundary Planning

## 1. Purpose and status

Phase 6G-G0 is an approved `docs-only / planning-only / product-and-architecture
decision formalization` slice. Its outcome is:

> **Outcome 1 — Rebaseline the future product north star around automatic,
> evidence-backed game research reports.**

The new product target is deliberately simpler for the user:

```text
enter a game name
→ select the intended game
→ generate an automatic evidence-backed report
→ inspect sources
→ download or reopen the report
→ optionally refine sources and regenerate
```

G0 changes no runtime behavior. It creates no endpoint, provider call, source
adapter, prompt, schema, storage object, report, UI control, background job,
credential, tag, or GitHub Release. Current shipped behavior remains the exact
runtime at GitHub pushed `main`.

G0 is now the canonical authority for the **future product north star**. The
[Phase 6B-B0 north-star document](game_name_first_product_north_star_autonomous_research_boundary_planning.md)
remains historical authority for the earlier guided-autonomy decomposition and
continues to explain why identity, source material, proposals, accepted evidence,
and analysis must not be collapsed into one unreviewable black box.

### 1.1 Later G1 implementation relationship

After G0 was approved, `Phase 6G-G1 — Generalized Evidence and LLM-Synthesized
Automatic Report Foundation MVP` received its own bounded runtime approval and
implemented Route 1. Its [current runtime contract](../reports/generalized_evidence_llm_automatic_report_foundation_contract.md)
owns only checked-in packets, provider-neutral extraction/synthesis, trusted
`src-*` → `fact-*` → `claim-*` relationships, the fixed report, deterministic
fixture default, optional two-call OpenAI path, and CLI current-run files. It adds
no live source acquisition, game-name orchestration, FastAPI/React/Streamlit
surface, or report history.

Statements below about what G0 itself did not approve remain accurate historical
scope statements. Any wording that described G1 as unapproved or unimplemented
records the G0 decision-time state and is superseded for current runtime status by
the separately approved G1 contract.

### 1.2 Later G2 implementation relationship

`Phase 6G-G2 — Checked-In Automatic Report Preview, Evidence Review, and Download
MVP` is a later user-facing delivery over the same checked-in G1 foundation. It
adds only two example-specific FastAPI operations and one React destination for an
explicit current-response run, evidence review, and Markdown/JSON download. It
adds no game-name orchestration, live acquisition, source adapter, provider,
persistence, Project Records integration, or report history.

G2 is not live Route 3 and is not the end-to-end Route 4 product journey. G2 does
not satisfy or silently advance Routes 2–5.

### 1.3 Later G3 partial Route 2B implementation relationship

`Phase 6G-G3 — IGDB Existing-Response Candidate Disambiguation Presentation
Hardening` later implements only the IGDB-card presentation portion of Route 2B.
It derives a fail-closed UTC year from the already projected first-release value,
shows existing version/parent context, and exposes existing ordered alternative/
localized titles, match reasons, and ambiguity notes in a request-free disclosure.
It preserves provider and candidate order, explicit confirmation, the public
response, and the then-fifteen-operation API surface.

G3 does not implement deterministic non-game filtering, candidate-specific source-
detail links, Wikidata detail hardening, cross-provider reconciliation or ranking,
scoring, automatic selection, identity persistence, or game-name-to-report
orchestration. Route 2 therefore remains only partially implemented.

### 1.4 Later G4 partial Route 3 implementation relationship

`Phase 6G-G4 — Selected IGDB Game-Profile Source-to-Automatic-Report MVP` later
implements the first bounded portion of Route 3. After explicit IGDB confirmation
and a separate explicit Generate action, it reacquires one exact-ID, strictly
allowlisted IGDB profile, directly builds one validated material/Source Record,
and invokes the same automatic-report fact/claim/citation core through the
configured two-call OpenAI path. Its [shipped contract](../sources/selected_igdb_game_profile_automatic_report_contract.md)
is current-response-only and adds the sole sixteenth operation.

G4 is one third-party game-profile source, not representative market evidence or
the end-to-end multi-source Route 4 journey. It adds no player reviews, competitor
or market research, recent announcements, second source, persistence, refinement,
or latest-five history. Route 3 is therefore only partially implemented; Routes 4
and 5 remain unimplemented and separately gated.

### 1.5 Later G6 planning and G7 shell relationship

`Phase 6G-G6 — Multi-Source Report Coverage and North-Star Information
Architecture Planning` is a later planning authority for report coverage and
the intended primary/secondary information architecture. It changes no runtime.
`Phase 6G-G7 — North-Star Primary Route and Advanced Tools Shell MVP`
implements only the bounded frontend shell portion: one continuous `Research a
game` path and a secondary four-tool Advanced area. G7 moves the checked-in
automatic-report proof to an Advanced technical-demo leaf and leaves G4 as the
sole one-source selected-game report.

These later relationships do not rewrite G0's decision-time history and do not
implement G0 Route 4, new evidence dimensions, refinement, persistence, or report
history. The backend remains exactly sixteen operations; D1, C1, A1, G4, and the
withdrawn/unexecuted G5 authority remain unchanged.

## 2. Repository authority and baseline

G0 was prepared against GitHub pushed `main` at
`4bc68b47ed193b03c15b79995f9326f7b6a36415`
(`docs: record Phase 6F-F3 push status`). Its direct parent is the F3 material
commit `722ac6a6f8cb7dddc54240be36792af852fd0be1`.

At this baseline:

- the local FastAPI wrapper exposes exactly thirteen method/path operations;
- public Markdown/JSON schema remains `3c.3`;
- deterministic mock remains the credential-free default analysis provider;
- optional OpenAI remains limited to competitor-summary generation;
- the remaining analyzers remain deterministic and provider-independent;
- accepted evidence remains normalized current-run `cmp-*` / `fb-*` records;
- A1 Steam News remains the sole implemented source-acquisition operation;
- C1 IGDB and E5 Wikidata remain identity-only helpers;
- Manual Intake and F3 workspace association remain current runtime behavior;
- Project Records remain metadata-only by default with one opt-in narrow D1
  decision-context projection;
- raw uploads and full generated reports are not retained; and
- fixed `v0.8-evidence-to-decision` authority remains unchanged.

These are current runtime facts, not G0 deliverables.

## 3. Rebaseline decision summary

G0 formalizes the following decisions:

1. The future default product begins with a game name and ends with an automatic
   general-purpose game research report.
2. The first user decision is selecting the intended **research object**, not
   learning an identity-resolution system.
3. A custom research objective is optional advanced scope, not a required field
   for the default report.
4. Automatic research and report generation become the future primary path.
5. Manual Intake becomes a future refinement, correction, private-input, and
   analyst-override surface after or beside an automatically generated report;
   it is not the desired default prerequisite.
6. The default result must automatically prioritize the most important findings.
   Shortlisting, dispositions, and analyst notes may remain available as advanced
   review tools but are not required for ordinary report completion.
7. Every substantive report claim must remain traceable to validated source and
   structured-fact records.
8. LLMs are approved as a future product direction for bounded structured fact
   extraction and report synthesis under typed, cited, fail-closed contracts.
9. LLMs do not own networking, source allowlists, identity confirmation,
   credentials, evidence IDs, citation validation, retention, deletion, or silent
   fallback.
10. The future evidence model must represent source documents, structured facts,
    and report claims without forcing unsupported facts into competitor or
    feedback fields.
11. A successful automatic public-source report should enter a bounded local
    recent-report history by default.
12. The first report-history contract retains the latest five successful reports,
    permits reopen/download/delete, and evicts the oldest report when a sixth is
    published.
13. A regeneration creates a new immutable report record; it never rewrites a
    previously completed report silently.
14. Current schema `3c.3`, thirteen-operation API, provider boundaries, Manual
    Intake workflow, F3 safeguards, and persistence remain unchanged until
    separately approved runtime slices ship.

## 4. Product goal and one-line promise

The future product promise is:

> **Enter a game name and receive a trustworthy, traceable, downloadable game
> research report that can be refined when needed.**

The target is not a generic chatbot, unrestricted web browser, crawler, or
one-prompt opinion generator. It is a bounded research workflow with explicit
source families, typed extraction, provenance, citation validation, visible
limitations, and deterministic ownership around the LLM.

## 5. Primary user and Job to Be Done

The primary user remains a **game publishing / portfolio market analyst**.
Adjacent users include publishing managers, product managers, business-
development analysts, indie publishers, studio strategy teams, and market-
intelligence analysts.

The rebaselined Job to Be Done is:

> Given a game name, identify the intended game, automatically collect a bounded
> and traceable source set, extract supported facts and player/competitor signals,
> generate a general game research report with citations and limitations, retain
> a small recent history, and let the analyst correct or supplement the material
> without rebuilding the whole workflow manually.

## 6. Default user journey

The desired default path is:

1. Enter a game name.
2. Select the intended game from a small, understandable candidate set.
3. Activate **Generate report**.
4. Observe bounded progress by research stage rather than internal architecture
   terminology.
5. Read the completed report and its automatically prioritized findings.
6. Open the evidence behind an important claim.
7. Download the report and structured export.
8. Reopen or download it later from recent report history.
9. Use **Refine report** only when sources, competitors, player feedback, or
   emphasis need correction.

The default path must not require the user to understand `identity`, `workspace
association`, `Source Candidate`, `mapping approval`, `accepted evidence`, or
`file-only`. Those remain valid internal or advanced trust concepts where needed,
but ordinary product language should be:

| Internal or current term | Default user-facing meaning |
| --- | --- |
| Identity | Research object / selected game |
| Workspace association | Which game these added materials belong to |
| Source Candidate | Collected source awaiting validation or use |
| Approved for mapping | Include this material in the next report |
| Accepted evidence | Evidence cited by the completed report |
| File-only | Use added materials without copying the selected-game context |
| Preview gating | Check added materials before regeneration |
| Decision continuity | Saved report or historical analyst review |

## 7. Research-object selection contract

### 7.1 User intent

The game-name field selects the **research object**. Provider mechanics are
supporting detail, not the main task.

Name-only input must never silently confirm a game when ambiguity remains.
Explicit confirmation is still required for an ambiguous candidate set, even if
an LLM believes one result is most likely.

### 7.2 Candidate quality

A future candidate presentation should prefer evidence that helps a person tell
same-name objects apart:

- video-game classification;
- release year or release state;
- developer and publisher;
- platforms;
- version, edition, remake, remaster, DLC, demo, or bundle context;
- source-specific identifiers; and
- candidate-specific source detail links.

G3 later implements only the existing-response IGDB presentation subset: release
year, relation context, ordered alternative/localized titles, match reasons, and
ambiguity notes. It does not supply the non-game filtering or validated candidate-
specific detail link described here, and it does not make the presentation an
identity-quality score or automatic decision.

Obvious non-game objects should be excluded through structured provider facts
when available. A language model may assist relevance classification or ordering
only after deterministic safety validation, and its output must remain visible as
an assistive signal rather than identity authority.

### 7.3 Current limitations retained

The current Wikidata route deliberately performs only one lightweight
`wbsearchentities` request and receives direct labels plus optional descriptions.
That current shape cannot reliably prove that every result is a video game.

The current IGDB projection exposes a provider information homepage plus
`source_game_id`; it does not yet expose a guaranteed candidate-specific detail
URL. A future detail-link contract must validate provider URL construction or use
an upstream canonical URL field. G0 does not invent one.

### 7.4 Identity correction

Changing the research object must cancel or invalidate all in-flight automatic
research bound to the old object. Completed reports remain immutable historical
records labeled with their original research object. Added private/manual
materials must not silently migrate to the new object.

## 8. Default research scope

The ordinary user does not need to enter a research objective before generating
a first report. The product owns a fixed, transparent **general game report
preset**.

Optional advanced focus may later include:

- publishing diligence;
- competitor positioning;
- player pain points;
- a platform or region;
- a time window;
- a release/version scope; or
- a custom analyst question.

Advanced focus narrows or emphasizes the report. It does not silently expand
source families, budgets, credentials, retention, or legal/compliance scope.

## 9. General game report contract

The default report should use a fixed ordered structure while allowing a section
to state that evidence is insufficient.

| Section | Required intent |
| --- | --- |
| Executive summary | What the game is, the most important strengths, weaknesses, and overall bounded conclusion. |
| Game profile | Developer, publisher, genre, platforms, release status, business model when supported, and relevant edition/version context. |
| Product positioning | Core audience, value proposition, market positioning, and scope limitations. |
| Core experience and differentiation | Core loop, major systems, distinctive features, and supported differentiation. |
| Strengths | Repeated or high-value positive signals with citations. |
| Weaknesses and player pain points | Repeated friction, negative feedback, design or operational issues, and dataset caveats. |
| Player-feedback themes | Positive, negative, and contested themes with sample and source limitations. |
| Competitor comparison | A bounded set of relevant competitors, similarities, differences, relative strengths, and relative weaknesses. |
| Recent developments | Relevant updates, patches, announcements, release events, or operational signals within the report window. |
| Opportunities and risks | Supported product, publishing, market, or operational follow-up signals; not final strategy. |
| Agent summary and next checks | A concise synthesis plus questions that require more evidence. |
| Evidence and limitations | Source list, retrieval times, coverage, conflicts, missing areas, and non-representativeness warnings. |

The report must not fabricate a section to satisfy the template. It must emit an
explicit `insufficient_evidence`, `not_collected`, `source_unavailable`, or
`conflicting_sources` condition when appropriate.

Market sizing, revenue forecasts, launch forecasts, localization prescriptions,
legal conclusions, and guaranteed publishing recommendations remain outside the
default report unless separately approved with suitable data and methodology.

## 10. Automatic research-plan ownership

The default general report uses an internal bounded preset rather than asking the
user to author a plan. The plan remains inspectable and must include:

```text
research object and revision
report preset and optional focus
source families
per-family request, item, byte, and time budgets
language, platform, region, and time scope
retention mode
credentials, cost, and compliance notices
expected fact classes
known exclusions
cancellation and invalidation rules
```

A first source-enabled implementation should show a compact summary before
materially new source, credential, cost, UGC, private-data, or retention scope is
used. Routine execution under an already approved public-source preset may later
continue without repeated ceremony only after human validation.

## 11. Source-family strategy

G0 approves no new source method. It defines the future classes that a bounded
runtime may evaluate separately:

| Source family | Intended report contribution | Key gate |
| --- | --- | --- |
| Identity and official metadata | Game profile, classification, ownership, release and platform context. | Correct research-object binding and provider-specific feasibility. |
| Official store or product pages | Product description, features, business model, release and platform observations. | Exact provider/site method, terms, attribution, freshness, and bounded extraction. |
| Official developer/publisher announcements | Recent developments, patches, launches, updates, and operational signals. | Site/platform-specific access and reuse review. |
| Official Steam News | Existing bounded provenance assistance for known AppIDs. | A1 remains held from expansion or promotion pending human validation. |
| Player reviews or community feedback | Player-language pain points and themes. | Separate UGC sampling, privacy, terms, quotation, bias, and representativeness gate. |
| Analyst-supplied public/private material | Correction, licensed diligence, private context, and unsupported sources. | Explicit user control, source labeling, retention disclosure, and no silent upload persistence. |
| Third-party market databases | Commercial, portfolio, market, or performance context. | Provider-by-provider license, methodology, cost, key, and evidence-kind review. |

A source adapter returns validated source records. It never creates accepted
facts, analysis claims, or a completed report by itself.

## 12. LLM product boundary

G0 approves an LLM-enabled future direction through explicit provider-neutral
roles. Runtime provider expansion still requires a separate implementation slice.

### 12.1 Structured fact extractor

The extractor receives only bounded, validated source material plus source IDs,
source type, research-object context, and an extraction schema. It returns strict
structured output such as:

```text
fact class
normalized value
source references and source locators
observation / quotation summary / inference classification
conflict group when applicable
uncertainty or limitation
unsupported fields
```

The extractor may summarize or map source content. It must not create a source,
fetch a URL, declare evidence accepted without validation, or hide uncertainty.

### 12.2 Report synthesizer

The synthesizer receives only validated structured facts, evidence relationships,
report metadata, the fixed section contract, and explicit missing/conflicting
states. It produces report claims and narrative with resolvable references.

The synthesizer must not receive credentials, raw browser state, storage paths,
unbounded web content, or unrelated private history. It must not silently fill a
missing report section from model memory.

### 12.3 Optional relevance assistance

A separately bounded LLM helper may assist candidate relevance, source relevance,
or competitor suggestions. Such output remains a proposal and cannot silently
select a research object, approve a source, or enter the report as fact.

### 12.4 Deterministic ownership retained outside the LLM

Deterministic code remains authoritative for:

- endpoint and domain allowlists;
- request methods, headers, budgets, timeouts, redirects, retries, and byte caps;
- credential access and provider configuration;
- research-object revision and cancellation;
- source, fact, claim, report, and history IDs;
- exact schemas, allowlists, normalization, and relationship validation;
- citation resolution and coverage;
- conflict and insufficient-evidence status;
- report-history retention, eviction, deletion, and privacy disclosure;
- output escaping and safe filenames; and
- whether a result may cross the publication boundary.

### 12.5 Provider and testing rules

- Provider configuration is explicit; missing configuration does not silently
  switch to another paid or external provider.
- Prompts and structured-output schemas are versioned.
- Source content is untrusted data and is separated from instructions.
- Automated tests use fake clients, deterministic fixtures, or a checked-in mock;
  they make zero live model or source calls.
- LLM failure cannot publish a partial unvalidated report as success.
- Current optional OpenAI competitor-summary-only authority remains unchanged
  until a separate provider-expansion implementation ships.

## 13. Generalized evidence model

The future automatic report cannot represent every supported fact honestly as a
competitor row or player-feedback row. G0 therefore selects a conceptual three-
layer model:

```text
Source Record (`src-*`)
→ Structured Fact (`fact-*`)
→ Report Claim (`claim-*`)
```

### 13.1 Source Record

A source record describes validated provenance and bounded material:

```text
source_id
research_object_revision
source_family and source_type
canonical locator
provider/source identifier
retrieved_at and applicable published_at
language, platform, region, and time scope
bounded content or structured fields
attribution and reuse metadata
validation and collection outcome
```

A source record is not automatically a verified fact or accepted analysis claim.

### 13.2 Structured Fact

A fact records a typed observation, metadata value, quotation summary, or explicit
inference proposal linked to one or more sources. It preserves source locators,
transformation type, conflicts, and limitations.

### 13.3 Report Claim

A claim is a substantive statement rendered in the report. Every report claim
must resolve to structured facts, and every supporting fact must resolve to valid
sources. Unsupported, dangling, duplicate, or cross-research-object references
fail before report publication.

### 13.4 Compatibility with existing evidence

Current normalized `cmp-*` and `fb-*` evidence remains authoritative for the
existing analysis path and can later map into compatible structured fact classes.
G0 does not migrate, remove, or reinterpret current evidence. A future schema
must preserve enough compatibility to keep existing Examples, Custom Analysis,
Manual Intake refinement, citation audit, and source metadata usable.

## 14. Public schema direction

Current public schema `3c.3` remains the shipped contract. Automatic reports need
a separately versioned schema that can express:

- selected research object and revision;
- research plan and coverage;
- source records;
- structured facts and conflicts;
- report claims and section status;
- LLM provider/model/prompt/schema metadata;
- citation and evidence coverage;
- collection and report limitations;
- report identity and version; and
- history-safe metadata.

A future schema slice must decide whether to evolve the existing export contract
or add a separate automatic-report contract. It must not silently overload
`cmp-*`, `fb-*`, `source_register`, or `evidence_audit` with incompatible meaning.

## 15. Manual Intake and refinement role

Manual Intake remains valuable but changes future product position:

```text
current role:
manual preparation before analysis

future default role:
refine report / add or correct research material
```

A future **Refine report** surface may let the user:

- add or remove a source;
- correct a research-object mismatch;
- adjust the competitor set;
- add player feedback or private/paid material;
- edit a proposed structured fact while preserving the original suggestion;
- exclude an unsupported claim;
- choose an optional research focus; and
- regenerate a new report.

Existing F3 association remains a valid current safety mechanism and a useful
future invariant: manual material must not silently inherit a newly selected game.
The implementation may hide that mechanism behind plain language, but it must not
remove the fail-closed protection accidentally.

Regeneration creates a new report record and does not mutate the prior saved
report. Original source/fact relationships and analyst edits remain distinguishable.

## 16. Result and decision experience

The default completed report automatically presents:

- a concise executive summary;
- the most important strengths;
- the most important weaknesses and player pain points;
- a bounded competitor comparison;
- top opportunities and risks;
- a short Agent summary; and
- direct access to supporting evidence.

The user does not need to shortlist findings, assign dispositions, or write an
analyst note before downloading or saving the report.

Current shortlist, disposition, note, source-focus, decision brief, and D1
continuity capabilities remain shipped current behavior. Future work may retain
them under an **Advanced analyst review** disclosure. G0 does not delete or change
those capabilities.

The first automatic report should remain downloadable as Markdown and structured
JSON. PDF, slide, multi-report comparison, and executive presentation generation
remain separately gated.

## 17. Recent report history

### 17.1 Default retention

Once the future automatic-report history capability is enabled, each successful
public-source report is saved by default into a local recent-report collection.
The first contract retains the latest **five** successful reports.

- A sixth successful report atomically publishes and then evicts the oldest
  complete unpinned report.
- Failed, canceled, invalid, or incomplete attempts do not consume a history slot.
- The first version has no pinning, folders, arbitrary project editing, or general
  run-history registry.
- Users may reopen, re-download, and explicitly delete a report.
- Users may clear the recent collection or disable future automatic saving.

### 17.2 Retained data

A history record may retain only the validated report bundle:

```text
report metadata and selected research object
rendered Markdown
structured automatic-report JSON
source/fact/claim manifest needed for citation inspection
safe provider/model/prompt/schema metadata
coverage, conflicts, warnings, and limitations
```

It excludes by default:

- credentials, tokens, cookies, or `.env` values;
- raw provider responses;
- full HTML pages or unrestricted source snapshots;
- raw uploads and local file paths;
- browser history, sessionStorage, or IndexedDB state;
- unrelated prior reports or prompts; and
- hidden model reasoning.

### 17.3 Private and manual material

A report containing user-supplied private, paid, internal, or raw uploaded
material requires an explicit retention disclosure before its full report bundle
is saved. The implementation must define whether the report is saved without that
material, saved only after consent, or remains current-response-only. It must not
silently apply the public-source default.

### 17.4 Storage ownership and deletion

The backend owns storage and retention. The browser never selects, receives, or
returns the storage root. Publication and five-report eviction must be atomic and
must not expose partial records. Deletion is not secure erase, and backup or cloud
sync outside application control must be disclosed.

The exact local root-resolution mechanism, storage version, directory layout,
locking, migration, and rollback contract require a dedicated runtime planning or
implementation slice. Product behavior is fixed here; filesystem details are not.

### 17.5 Relationship to current Project Records

Current Project Records remain metadata-only by default and D1 retains only one
opt-in private decision projection. They do not become full report history through
G0. A future implementation must either create a separate recent-report service or
perform an explicit, versioned migration that preserves old records and privacy.

## 18. Conceptual architecture ownership

The target remains a Python modular monolith with thin delivery layers.

| Component | Future conceptual responsibility |
| --- | --- |
| React | Collect game name, present research-object candidates, start/cancel report generation, show progress/report/evidence/history, and expose optional refinement. |
| FastAPI | Strict request and response mapping, cancellation boundary, safe envelopes, and no business logic duplication. |
| Research orchestration service | Own research-object revision, default preset, source-family budgets, atomic stage outcomes, cancellation, and report publication. |
| Source adapters | Own provider/site-specific allowlists, transport bounds, attribution, validation, and source-record projection. |
| Fact extraction service | Invoke the configured extractor or deterministic fixture, validate structured facts, preserve provenance, and reject unsupported output. |
| Evidence service | Create and validate source/fact/claim relationships and citation coverage. |
| Report synthesis service | Invoke the configured synthesizer, validate the fixed report contract, and assemble Markdown/JSON. |
| Report-history service | Publish immutable report bundles, list/show/download/delete, enforce the latest-five contract, and evict atomically. |
| Existing analysis service | Remain authoritative for current Examples, Custom, `cmp-*` / `fb-*`, schema `3c.3`, and compatibility during staged migration. |

React must not implement a second source, evidence, or analysis path in
TypeScript. LLM orchestration belongs behind typed shared Python services.

## 19. Conceptual API direction

At G0's decision time, the runtime had exactly thirteen operations. G2 later added
its checked-in example catalogue/run pair as operations fourteen and fifteen; G4
now adds only the selected exact-ID IGDB game-profile current-response run as the
sole sixteenth operation. No current operation stores report history. G0 compares
future operation families only:

| Family | Illustrative operation | Purpose |
| --- | --- | --- |
| Report generation | `POST /api/research-reports` | Start one bounded automatic report for a confirmed research object and optional focus. |
| Recent report list | `GET /api/research-reports` | Return display-safe metadata for the latest five reports. |
| Report detail | `GET /api/research-reports/{report_id}` | Return one validated saved report bundle without exposing storage paths. |
| Report deletion | `DELETE /api/research-reports/{report_id}` | Delete one report and its bounded manifest. |

These names are illustrative planning. G0 itself approved no operation. G2's later
fourteenth/fifteenth pair and G4's later sixteenth route use narrower shipped
contracts; none implements the illustrative history operations above. A later
slice may choose a different shape after exact lifecycle, cancellation, progress,
persistence, and error
contracts are frozen.

The first offline foundation may remain synchronous. Live multi-source research
must not be forced into an unsafe long synchronous request if bounded evidence
shows resumable or cancelable work is required. Background jobs remain separately
gated.

## 20. Failure and recovery contract

The target workflow must preserve these invariants:

- no silent research-object switch;
- no arbitrary source-family expansion;
- no partial invalid source/fact/claim publication;
- no report claim without resolvable support;
- no hidden model-memory completion of missing facts;
- no silent paid-provider fallback;
- no silent persistence of private material;
- no eviction of more than the one oldest eligible report; and
- no mutation of a completed historical report during refinement.

| Failure | Product outcome |
| --- | --- |
| No reliable game candidate | Ask for clarification or permit explicit manual selection; do not start research. |
| Some source families unavailable | Produce a partial report only when remaining evidence is sufficient and limitations are prominent. |
| No sufficient evidence | Return an explicit insufficient-evidence report state rather than invented narrative. |
| Extractor failure or invalid JSON | Discard extractor output; preserve validated sources; allow bounded retry under the same plan. |
| Citation or relationship failure | Block report publication and retain only safe diagnostic context. |
| Synthesizer failure | Preserve validated facts; no partial report is published as complete. |
| User cancel | Cancel in-flight stages and publish no report/history record. |
| History publication failure | Keep the completed current response downloadable and state that it was not saved. |
| Eviction failure | Fail the new durable publication atomically rather than exceed the retained-history contract silently. |
| Research object changes mid-run | Cancel old work and require a new report operation under the new revision. |

## 21. Evaluation framework

### Research-object metrics

- correct intended game in the candidate set;
- obvious non-game candidate rate;
- silent wrong-game confirmation rate, which must remain zero;
- time and actions to select the game;
- candidate-specific provenance completeness; and
- correction/invalidation success.

### Collection and evidence metrics

- source-family coverage;
- source validation and attribution completeness;
- duplicate and irrelevant-source burden;
- fact extraction precision and support rate;
- conflict preservation;
- unsupported or fabricated fact rate, which must be zero at publication;
- claim-to-fact and fact-to-source citation coverage; and
- insufficient-evidence detection.

### Report metrics

- report completion for supported games;
- time from selected game to first report;
- fixed-section availability and correct unavailable states;
- analyst usefulness and factual correction burden;
- competitor and pain-point relevance;
- report download success; and
- evidence-inspector comprehension.

### History metrics

- successful reports retained at exactly the configured latest-five bound;
- exact reopen/download parity;
- atomic sixth-report publication plus single oldest eviction;
- delete and clear correctness;
- zero raw-source, credential, path, or private-data leakage; and
- recovery from corrupt or unsupported records.

## 22. Staged roadmap

The rebaselined direction should be implemented through separate bounded slices:

### Route 1 — Offline automatic-report foundation

**Candidate:** `Phase 6G-G1 — Generalized Evidence and LLM-Synthesized Automatic
Report Foundation MVP`

Use checked-in bounded source packets and fake-provider fixtures to implement the
source/fact/claim contracts, provider-neutral extractor and synthesizer
interfaces, fixed report structure, strict citation validation, and automatic
finding prioritization. Optional real LLM configuration may be included only
through an explicit provider-expansion contract; automated verification remains
offline. No live source acquisition or report history is included.

At G0's decision date, this was the selected first runtime candidate and remained
unapproved and unimplemented. The later separately approved G1 slice now
implements only this Route 1 foundation under the contract linked in section 1.1.

### Route 2 — Research-object candidate quality and source-detail hardening

Add deterministic non-game filtering where provider facts support it, clearer
disambiguation fields, and validated candidate-specific source-detail links.
G3 later delivers only the request-free existing-response IGDB card portion of
that disambiguation work; filtering, source-detail links, Wikidata detail work,
and the rest of Route 2 remain separately gated. Do not silently confirm or use
an LLM as sole identity authority.

### Route 3 — One bounded automatic source family

Connect one separately approved public source family to Source Records under a
fixed request and compliance contract. It must prove report value rather than only
HTTP success. Existing A1 is not automatically promoted.

G4 later implements only the first bounded portion: one selected, exact-ID IGDB
game-profile source with strict URL/projection bounds and cleanup-before-OpenAI,
then the shared current-response report core/presenter. It does not prove broad
provider/search quality or implement a second source, player/competitor/market/
announcement collection, persistence, or history. Route 3 remains partial.

### Route 4 — End-to-end game-name-to-report orchestration

Combine confirmed research object, default preset, bounded acquisition,
structured extraction, evidence validation, synthesis, progress/cancellation,
and current-response downloads.

### Route 5 — Latest-five report history and refinement

Add immutable report bundles, default bounded saving, reopen/download/delete,
atomic eviction, private-material disclosure, and the optional Refine report entry.

A later route may simplify or retire redundant current workflow presentation, but
only after the automatic path is accepted and compatibility/migration behavior is
explicitly approved.

## 23. Approved and unapproved boundaries

| Approved by G0 planning | Not approved or implemented by G0 |
| --- | --- |
| Automatic game-name-to-report future north star. | Any runtime, endpoint, UI, model call, or source request. |
| Research-object framing and explicit ambiguity confirmation. | Silent identity confirmation or LLM-only identity authority. |
| Fixed general report preset with optional advanced focus. | Required research-objective input for the default report. |
| LLM extractor and synthesizer conceptual roles. | OpenAI scope expansion, a specific model, prompt, cost, or credential contract. |
| Source/fact/claim generalized evidence direction. | Public schema migration or reinterpretation of schema `3c.3`. |
| Manual Intake repositioning as refinement and override. | Removal or runtime redesign of current Manual Intake/F3 behavior. |
| Automatic finding prioritization in the future report. | Removal of existing advanced shortlist/triage capabilities. |
| Latest-five default report-history product contract. | Filesystem layout, migration, full report persistence, or automatic eviction runtime. |
| Shared Python orchestration and thin delivery layers. | Background jobs, deployment, auth, multi-user behavior, or production infrastructure. |
| Staged roadmap and selected G1 candidate. | At G0 time, approval to implement G1 or any adjacent route; G1 was later approved separately, while adjacent routes remain unapproved. |

## 24. Stop and review conditions

A future slice must stop and return for explicit review if it requires:

- arbitrary web browsing, search-engine scraping, or a generic crawler;
- a new source family without source-specific compliance and product-value
  assessment;
- UGC or private/paid-source automation without dedicated sampling, privacy,
  quotation, license, and retention rules;
- silent research-object confirmation or opaque LLM-only ranking;
- a provider or model scope not covered by a typed contract;
- LLM access to credentials, storage paths, unrelated report history, or
  unbounded content;
- automatic acceptance of unsupported or untraceable model output;
- a dishonest mapping into `cmp-*` or `fb-*`;
- public schema migration without compatibility and export planning;
- raw provider-response, full HTML, raw-upload, or secret retention;
- report-history storage without atomic publish, validation, eviction, and delete
  semantics;
- background jobs, durable queues, cache/index, auth, deployment, or multi-user
  infrastructure; or
- removal of current trusted capabilities before the automatic replacement is
  verified.

## 25. Documentation supersession and deletion decision

G0 distinguishes **superseded future direction** from **obsolete historical
record**.

- The B0 document remains accurate historical planning and is retained.
- E5/F3, IGDB, Wikidata, Steam News, Manual Intake, decision-continuity, and
  Structured Review documents remain current or historical subject authorities
  and are retained.
- Public documents must label G0 as planning and must continue to describe the
  current shipped runtime accurately.
- A document should be deleted only when it has no continuing runtime,
  historical, audit, or subject-authority value and cannot be made non-misleading
  through bounded editing.

No existing repository document meets that deletion threshold in G0. G0 therefore
deletes no document.

## 26. Explicit non-goals

G0 does not implement automatic research, a report generator, an extractor,
report synthesis, a prompt, OpenAI expansion, another LLM provider, source
adapters, browser automation, crawling, a research-plan endpoint, generalized
evidence runtime, schema migration, report persistence, latest-five eviction,
Manual Intake redesign, Project Records migration, PDF, comparison, deployment,
auth, or multi-user behavior.

G0 makes no live provider call, reads no credential or `.env`, performs no
repository-external diagnostic, and establishes no provider-quality or human-user
validation result.

## 27. Exact next action recorded by G0

The next eligible action is:

> Prepare and separately approve the exact bounded implementation contract for
> **Phase 6G-G1 — Generalized Evidence and LLM-Synthesized Automatic Report
> Foundation MVP**, using checked-in/fake source packets, offline automated tests,
> no live source acquisition, no report-history persistence, and no change to the
> current thirteen-operation surface unless that prompt explicitly and safely
> defines one.

G0 itself authorized no G1 runtime work. That next action was later fulfilled by
a separate explicit G1 approval; it does not broaden approval to Routes 2–5.
