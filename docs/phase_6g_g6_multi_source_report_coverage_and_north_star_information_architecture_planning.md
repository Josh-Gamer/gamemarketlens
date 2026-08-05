# Phase 6G-G6 — Multi-Source Report Coverage and North-Star Information Architecture Planning

**Project:** Game Market Intelligence Agent  
**Repository:** `Josh-Gamer/game-market-intelligence-agent`  
**Classification:** planning-only / product-and-architecture decision / source-coverage and information-architecture rebaseline / zero runtime  
**Planning date:** 2026-08-05  
**Repository authority reviewed:** `1dfa6e3d0f3a27126eff7d91f5454b6c8aa0e029` — `docs: record G1.5.1 authority alignment status`  
**Current G1.5.1 material authority:** `f4edbd03e786b6b85ad2bfa06a410af657953f2a` — `fix: deterministically allocate automatic report facts`

---

## 1. Planning status and selected outcome

Phase 6G-G6 is complete as a conversation-level planning contract. It makes no repository change and ships no runtime behavior.

The selected outcome is:

> **Outcome 1 — Continue toward the G0 north star through staged multi-source coverage, while making the selected-game research journey the only default product path and moving Manual Intake, Custom Analysis, records, and examples behind an explicit Advanced tools boundary.**

The target product shape is:

```text
default:
select game
→ review research scope
→ generate report
→ inspect evidence
→ download

on demand:
Advanced tools
→ Manual research
→ Custom analysis
→ Saved analysis records
→ Examples and technical demos
```

The target research architecture is:

```text
confirmed research object
→ bounded source-coverage plan
→ separately approved source adapters
→ validated Source Records
→ deterministic structured-field fact projection
   + one bounded unstructured-text fact-extraction call
→ validated Structured Facts
→ deterministic section allocation and structural status
→ one bounded primary-fact-selection call
→ exact fact-text public report
```

G6 does not approve a new source request, provider, endpoint, schema migration, UI implementation, persistence, report history, or refinement runtime. Those remain separately approval-gated.

---

## 2. Authority and current shipped boundary

Current pushed `main` is `1dfa6e3d0f3a27126eff7d91f5454b6c8aa0e029`.

The current shipped automatic-report path has these relevant properties:

- G4 acquires one exact-ID IGDB game-profile source.
- The source is current-response-only and non-persistent.
- One OpenAI extraction call creates typed facts.
- G1.5.1 Python publishes every lawful ordinary fact exactly once.
- Python maps validated `fact_type` to one lawful section.
- Python derives structural section status from facts, conflicts, and coverage.
- The second OpenAI stage returns only 1–5 `primary_fact_ids`.
- Public claim text is exact validated-fact text.
- The report uses exactly twelve fixed sections.
- `available` means only that a lawful publishable claim exists.
- Exactly sixteen FastAPI operations remain.
- `automatic_research_report_v1`, `general_game_report_v1`, and current-analysis `3c.3` remain the public schemas.
- There is no second automatic-report source, report history, persistence, or refinement.

G0 remains the canonical north-star authority:

```text
select game
→ generate report
→ inspect evidence
→ download or reopen
→ refine only when needed
```

G6 refines the implementation sequence and user-facing information architecture. It does not replace the G0 product promise.

---

## 3. Manual product evidence reviewed

G6 uses the following bounded evidence:

1. The earlier successful G1.3 Zelda II run.
2. The semantic-support audit that followed that run.
3. The G1.5 section-plan failure diagnostic.
4. The shipped G1.5.1 deterministic-allocation correction.
5. The latest successful G1.5.1 Zelda II run.
6. User-supplied Old/New full-page screenshots.
7. User-supplied current extraction and primary-selection logs.
8. Repeated developer operation of the selected-game path.

### 3.1 Evidence classification

This evidence is classified as:

```text
repeated developer-operated qualitative product evidence
target-user-like workflow feedback
single-game diagnostic evidence
non-independent
non-representative
non-provider-wide
```

It can support product sequencing and interface decisions.

It cannot establish:

- independent human usability;
- representative analyst usefulness;
- provider-wide reliability;
- broad source completeness;
- factual accuracy across games;
- production readiness;
- a G5 Pass;
- a general IGDB rejection.

### 3.2 Chronology

The repository planning authority identifies the first materially successful Zelda II report as the successful G1.3 run. The user-supplied OpenAI history screenshot showing a full `sections` output around Aug 4 aligns with that period.

A later screenshot showing `section_plans` aligns with the G1.5 contract that was subsequently diagnosed for duplicate fact reuse, wrong-section allocation, and status recomputation.

The latest G1.5.1 run uses the v6 primary-fact selector and successfully publishes the report.

### 3.3 Old versus new report interpretation

The older report presented materially more sections as available. The current G1.5.1 report presents only the sections for which the extractor emitted lawful matching fact types.

For the latest supplied run, the extractor produced:

```text
9 game_profile facts
2 core_experience facts
0 product_positioning facts
0 strength_signal facts
0 weakness_signal facts
0 player_feedback_signal facts
0 competitor_signal facts
0 recent_development facts
0 opportunity_signal facts
0 risk_signal facts
0 next_check facts
0 limitation facts
```

The resulting available ordinary sections are therefore:

```text
game_profile
core_experience_and_differentiation
```

The executive summary is derived from primary membership, producing three available sections in total.

The previous report's additional apparent coverage included model-authored positioning, differentiation, strength, and summary language that was not always fully expressed by the cited facts. G1.5 and G1.5.1 correctly removed that semantic overreach.

The product issue is not that G1.5.1 made the report less truthful. It is that the stricter report now exposes the actual narrowness of the source and extraction coverage.

---

## 4. Selected product conclusions

### 4.1 G1.5.1 is retained

G1.5.1 is not rolled back.

The current rule remains:

```text
extractor owns source-to-fact semantic classification
Python owns fact publication, section allocation, status, and public prose
selector owns only 1–5 primary memberships
```

The product must not restore free section placement or free narrative merely to increase the number of available sections.

### 4.2 G4 is technically successful but product-incomplete

The current selected IGDB path should be described as:

> **A technically functional, one-source game-profile report that is product-incomplete for the general research-report promise.**

It is not a general market-intelligence report.

### 4.3 Single-source coverage is insufficient for the north star

Game fame does not increase runtime coverage when the application deliberately reads only one bounded IGDB projection and forbids model memory or web search.

The current path cannot produce supported player-feedback, competitor, market, or recent-development sections because those materials are not collected.

### 4.4 Extractor recall is a separate problem

The supplied source packet includes structured projection limitations and a storyline, while the latest extractor output does not include a `limitation` fact or a storyline fact.

This establishes a source-to-fact coverage gap separate from source-family coverage.

The system must distinguish:

```text
source unavailable
source collected but fact omitted
fact collected but non-publishable
fact published but not primary
```

### 4.5 G5 is not the next blocker

G5 remains withdrawn and unexecuted. It is not reclassified as passed.

The repeated developer-operated evidence is sufficient to proceed with product correction. A standalone G5 exercise over the same one-source UI would have low marginal value.

Independent target-user validation remains necessary later, after:

- the north-star primary shell is visible;
- at least one meaningful multi-source preset exists;
- users can evaluate a report closer to the intended product promise.

---

## 5. Coverage vocabulary

G6 freezes four different meanings of coverage.

### 5.1 Collection coverage

Whether a source family was:

```text
collected
not collected by the preset
unavailable
failed
not applicable
```

This is owned by deterministic orchestration.

### 5.2 Extraction coverage

Whether collected source material became validated facts of the intended types.

This is affected by:

- deterministic structured-field projection;
- LLM extraction recall;
- fact-type classification;
- validation;
- conflict handling.

### 5.3 Publication coverage

Whether a report section contains at least one lawful publishable claim.

This is the meaning of current section `available`.

### 5.4 Product adequacy

Whether the resulting report is sufficiently complete, useful, relevant, and decision-ready for an analyst.

This is not encoded by current section status and must not be inferred from an available-section count.

Product adequacy requires later human evaluation.

---

## 6. Report-scope presentation

G6 selects three user-facing scope descriptions.

### 6.1 One-source game profile

Use when the report contains only identity/official-metadata coverage such as current G4.

User-facing wording:

```text
One-source game profile
```

It must visibly disclose that player feedback, competitors, market context, and recent developments were not collected.

### 6.2 Limited multi-source research report

Use when at least one non-identity source family has been added but the north-star general preset is not yet covered.

User-facing wording:

```text
Limited multi-source research report
```

It must list collected and missing coverage dimensions.

### 6.3 General game research report

Reserve this label for the future general preset that attempts the required source dimensions below.

A report can still be partial if a source is unavailable, but the attempt and limitation must be explicit.

### 6.4 No score

Do not display:

- completeness percentages;
- confidence scores;
- quality scores;
- source-readiness scores;
- a green/red pass derived only from section counts.

Display a deterministic checklist of collected and missing research dimensions instead.

---

## 7. North-star source-coverage preset

The future `general_game_report_v1` product experience should use a bounded source-coverage preset with these dimensions.

| Coverage dimension | Initial role | Required for north-star attempt | Current G4 |
| --- | --- | ---: | --- |
| Identity and profile metadata | Object identity, developer/publisher, release, platform, genre, version context | Yes | Collected |
| Official product description | Product positioning, declared features, core experience, business-model observations | Yes | Not collected |
| Player feedback | Repeated strengths, weaknesses, pain points, contested themes | Yes | Not collected |
| Competitor context | Bounded similarities, differences, relative context | Yes | Not collected |
| Recent official developments | Updates, launches, patches, announcements in a declared time window | Attempt when applicable | Not collected |
| Commercial/market context | Commercial or performance context | Later optional expansion | Not collected |
| Analyst-supplied material | Correction, licensed/private material, override | Advanced only | Not collected |

A first technical two-source runtime does not by itself satisfy the full north-star preset.

---

## 8. Section-to-source coverage matrix

| Report section | Current IGDB contribution | Minimum future evidence direction | G6 decision |
| --- | --- | --- | --- |
| Executive summary | Derived profile/core facts only | Derived from lawful primary facts across collected dimensions | Keep deterministic; scope label must prevent overreading |
| Game profile | Strongest current section | Identity metadata, with official product source as secondary | IGDB remains the required profile source |
| Product positioning | Usually absent under strict typing | Official product/store page or explicit official positioning text | First additional source-family priority |
| Core experience and differentiation | Partial from IGDB summary/storyline | IGDB narrative plus official product description; comparison language requires support | Retain exact fact semantics |
| Strengths | Unsupported by ordinary metadata | Repeated positive player-feedback signals; official claims alone are not strengths | Requires player-feedback source contract |
| Weaknesses and player pain points | Unsupported by ordinary metadata | Repeated negative feedback and bounded sample limitations | Requires player-feedback source contract |
| Player-feedback themes | Not collected | Bounded UGC/community sample with sampling and bias disclosure | High-value, high-governance source |
| Competitor comparison | Not collected | Explicitly selected or safely proposed competitors plus target/competitor facts | Requires separate competitor-selection contract |
| Recent developments | Not collected | Dated official announcements or separately approved platform news | Optional by time applicability, explicit when absent |
| Opportunities and risks | No safe basis in one-source profile | Multi-source inference from at least two evidence roles | Supporting-only under current G1.5.1 policy |
| Agent summary and next checks | Often absent | Derived from published facts and explicit coverage gaps | Requires future deterministic presentation review |
| Evidence and limitations | Source register exists, but no limitation fact in latest run | Collection outcomes, source limitations, truncation, conflict, missing dimensions | Show coverage outside claim prose first; future contract may strengthen the section |

---

## 9. Selected source-family priority

### Priority 1 — Official product or store page

Purpose:

- product positioning;
- official feature descriptions;
- core-experience detail;
- platform, release, edition, and business-model observations when supported.

Why first:

- high section-coverage value;
- existing `official_product_page` source family;
- lower sampling/privacy risk than UGC;
- clear provenance;
- suitable for proving the first two-source orchestration path.

Boundary:

> G6 selects the source family, not a generic fetcher or specific website.

Every runtime adapter still requires provider/site-specific approval covering:

- exact host and path;
- transport method;
- redirects;
- byte/time/item limits;
- terms and attribution;
- freshness;
- canonical URL validation;
- retention;
- unavailable behavior.

Do not implement arbitrary URL fetching or a generic crawler.

### Priority 2 — Player reviews or community feedback

Purpose:

- strengths;
- weaknesses;
- player pain points;
- player-feedback themes;
- premises for opportunities and risks.

Required gate:

- exact provider;
- sample window and size;
- language/region/platform scope;
- privacy;
- quotation policy;
- bias and representativeness wording;
- duplicate/spam handling;
- rating and text normalization;
- retention.

Do not treat a bounded sample as representative of the entire player population.

### Priority 3 — Competitor context

Purpose:

- competitor comparison;
- positioning context;
- relative strengths and weaknesses.

Required gate:

- bounded competitor count;
- visible candidate rationale;
- explicit analyst confirmation or another separately approved safe selection rule;
- no model-memory-only competitor invention;
- source binding for target and each competitor;
- no cross-object evidence leakage.

### Priority 4 — Official announcements and platform news

Purpose:

- recent developments;
- patches;
- launches;
- operational changes.

Existing A1 Steam News does not automatically become an automatic-report source. Its current Source Candidate role and prior Mixed / Narrow Convenience Only result remain unchanged.

### Later — Third-party market databases

Commercial/performance sources remain provider-by-provider, license-, cost-, and methodology-gated.

### Advanced only — Analyst-supplied material

Manual or private material remains an explicit correction/refinement path. It must not become a default prerequisite for the first report.

---

## 10. Hybrid extraction responsibility

G6 selects a hybrid extraction direction for future implementation.

### 10.1 Deterministic structured-field projector

A new provider-neutral service, not the source adapter itself, should project allowlisted structured fields into fact drafts.

For the current IGDB profile, deterministic candidates include:

- canonical title and version/parent relationship;
- developer and publisher;
- first release and bounded release context;
- platforms;
- genres;
- game modes;
- themes;
- player perspectives;
- game type/status when safely represented;
- adapter-owned projection limitations.

This reduces omission of structured fields and produces exact locators.

### 10.2 LLM extraction remains for bounded text

The single extraction call remains useful for:

- summary;
- storyline;
- official product description;
- announcement text;
- bounded player-feedback aggregates;
- bounded competitor descriptions.

### 10.3 Input partitioning

Structured fields already projected deterministically should not be repeated as free LLM extraction input when avoidable.

The future implementation must define disjoint input ownership rather than rely on semantic deduplication after the call.

### 10.4 Fact merge

The service should merge:

```text
deterministic fact drafts
+ validated LLM fact drafts
→ trusted Structured Facts
```

Python remains authoritative for:

- research-object binding;
- source-reference resolution;
- fact IDs;
- duplicate and conflict policy;
- fact count;
- publishability;
- section mapping.

### 10.5 Call budget

The selected direction adds no third LLM role.

Target:

```text
one bounded extraction call
one bounded primary-selection call
zero retry
zero fallback
zero repair
store=False
```

Any source-specific HTTP calls are separately budgeted by the research plan.

---

## 11. Multi-source fact budget

The current public report supports at most:

```text
43 ordinary claims
+ up to 5 executive duplicates
= 48 total claims
```

Publishing every lawful fact works for one source but may not scale without a multi-source budget.

G6 selects the following initial per-section maximums for the future general preset:

| Ordinary section | Maximum public claims |
| --- | ---: |
| Game profile | 8 |
| Product positioning | 4 |
| Core experience and differentiation | 5 |
| Strengths | 4 |
| Weaknesses and player pain points | 4 |
| Player-feedback themes | 4 |
| Competitor comparison | 5 |
| Recent developments | 3 |
| Opportunities and risks | 3 |
| Agent summary and next checks | 1 |
| Evidence and limitations | 2 |
| **Total** | **43** |

These are caps, not targets or quality scores.

A future runtime must not silently truncate validated facts after extraction. It must:

- constrain deterministic projection and extractor output to the approved budgets;
- keep omitted source material visible through source/coverage limitations;
- fail closed if the provider contract exceeds the budget;
- preserve all public schema bounds;
- avoid adding another model call to repair over-budget output.

The exact internal extraction schema and source-family allocation require a separate backend implementation contract.

---

## 12. Source independence and inference

Current G1.5.1 requires two distinct source IDs for a publishable inference. Multi-source work needs a stronger concept of independence.

G6 selects the future policy direction:

```text
record diversity is not automatically evidence-role diversity
```

For future opportunities, risks, relative strengths, and other analytical inference:

- premises should resolve to at least two distinct source families or explicitly approved independent evidence roles;
- two records copied from the same upstream source must not be presented as independent triangulation;
- identity metadata alone cannot establish player sentiment or market opportunity;
- inference remains supporting-only in the first multi-source runtime;
- any future inference-primary policy requires a separate contract and later human validation.

Current G1.5.1 runtime is unchanged until a separately approved implementation ships.

---

## 13. Selected north-star information architecture

### 13.1 Current problem

The current React shell exposes five peer destinations:

```text
Research Workspace
Automatic Report
Custom Analysis
Project Records
Examples
```

The selected-game journey is split across Research Workspace and Automatic Report. The Automatic Report page also displays the checked-in synthetic example beside the real selected-game path.

This reflects project evolution rather than the simplest user job.

### 13.2 Future default

The default page becomes one primary destination:

```text
Research a game
```

It contains:

1. game search;
2. candidate confirmation;
3. selected-game summary;
4. deterministic research-scope disclosure;
5. explicit Generate action;
6. generation status;
7. current report;
8. evidence inspection;
9. Markdown/JSON downloads.

The user should not need to understand which historical workspace owns identity or reporting.

### 13.3 Advanced tools entry

One secondary button is visible:

```text
Advanced tools
```

It opens a separate advanced area containing:

```text
Manual research
Custom analysis
Saved analysis records
Examples and technical demos
```

Recommended labels:

| Current label | Future advanced label |
| --- | --- |
| Research Workspace manual-intake tools | Manual research |
| Custom Analysis | Custom analysis |
| Project Records | Saved analysis records |
| Examples and checked-in report example | Examples and technical demos |

The umbrella label is **Advanced tools**. The specific analyst-supplied workflow is **Manual research**.

### 13.4 Checked-in examples

Checked-in examples no longer appear on the selected-game report page.

They remain available under Examples and technical demos and keep their synthetic disclosure.

### 13.5 Current one-source action

Until multi-source generation ships, the selected-game action should use honest wording such as:

```text
Generate profile report
```

The scope card should state:

```text
One IGDB game-profile source
No player feedback
No competitor research
No market data
No recent announcements
```

Do not label the current G4 result as a complete general research report.

### 13.6 Future action

After the general source preset ships, the default action may become:

```text
Generate research report
```

The scope card must show the planned source dimensions before generation.

---

## 14. Primary-page interaction contract

### 14.1 Initial mount

Initial mount continues to request backend health only.

It must not automatically:

- search for a game;
- load examples;
- load Project Records;
- call IGDB or Wikidata;
- generate a report;
- open Advanced tools;
- read browser draft content.

### 14.2 Search and confirmation

Game search remains explicit.

Ambiguous results still require explicit confirmation.

Confirmation does not generate a report.

### 14.3 Selection presentation

After confirmation:

- show the selected title and disambiguation context;
- collapse ordinary candidate lists behind Change game;
- preserve explicit revision/invalidation behavior;
- show the research-scope card;
- make Generate the dominant action.

### 14.4 Report generation

Generation remains explicit and duplicate submission remains disabled.

Selection changes cancel or invalidate stale selected work.

### 14.5 Result continuity

Ordinary opening/closing of Advanced tools must not clear:

- selected research object;
- current report;
- active report tab;
- valid inspector state;
- manual research candidates;
- Custom Analysis state;
- saved-record state.

### 14.6 Advanced tools

Opening Advanced tools alone performs zero requests.

Each tool preserves its current lazy-load and request contract.

### 14.7 Navigation and accessibility

The future shell should avoid a five-peer horizontal tablist as the primary product navigation.

A recommended pattern is:

```text
primary Research page
+ one Advanced tools button
+ advanced tool cards or a secondary advanced navigation view
+ explicit Back to research
```

Requirements:

- semantic button/disclosure behavior;
- keyboard access;
- deterministic focus entry and return;
- no URL/history mutation unless separately approved;
- no browser-storage change;
- 320/390/640 reflow;
- real Chrome 200% acceptance because global navigation and major layout change.

---

## 15. Frontend ownership direction

Do not duplicate the identity workflow or create a second report client.

The current identity and Manual Intake state are co-located inside `ManualIntakeWorkspace`, while the report state is in `AutomaticResearchReportWorkspace`.

A future frontend slice should extract or recompose ownership so that:

```text
one session owner
├── research-object search and confirmation
├── selected automatic-report object
├── primary report workspace
└── advanced manual-research workspace
```

The implementation may use a parent controller or shared state hook, but must preserve one authoritative state path.

Do not:

- call identity APIs from two components independently;
- reconstruct selected identity from title equality;
- copy candidate arrays into the report workspace;
- make React create evidence;
- couple Manual Intake handoff to automatic report generation;
- present Project Records as automatic-report history.

---

## 16. Backend orchestration direction

The future multi-source route should use a research-plan object owned by Python.

At minimum:

```text
research object and revision
report preset
source dimensions
per-source method and budget
required versus optional dimensions
time/language/platform/region scope
collection outcomes
cancellation state
known exclusions
```

### 16.1 Required-source failure

If the identity/profile source fails, no report is published.

### 16.2 Optional-source failure

A partial report may publish only when the preset permits it and the missing dimension is explicit.

### 16.3 No silent fallback

No adapter silently substitutes another provider.

Any fallback or provider fan-out must be part of the approved plan and visible in the coverage summary.

### 16.4 Atomic publication

No invalid source, fact, claim, or partial export may cross the publication boundary.

---

## 17. Schema, API, and persistence decisions

G6 changes nothing.

### Current schemas

Unchanged:

```text
automatic_research_report_v1
general_game_report_v1
current-analysis 3c.3
```

### Current API

Unchanged:

```text
exactly sixteen method/path operations
```

### Future source runtime

A future multi-source implementation must decide explicitly whether to:

- evolve the existing selected-game POST;
- add a new general-report operation;
- change request/response bodies;
- expose collection coverage in public data;
- retain current one-source operation for compatibility.

G6 does not pre-authorize an operation or schema change.

### Persistence

No report history, latest-five saving, Project Record integration, or refinement persistence is approved by G6.

---

## 18. Human-validation decision

G5 remains:

```text
withdrawn / unexecuted
```

G6 does not execute or close G5.

The new sequence is:

```text
north-star shell
→ structured-source coverage foundation
→ first additional source family
→ broader source bundle
→ independent target-user validation
→ history/refinement
```

Later independent validation should use:

- multiple games;
- at least one modern and one legacy title;
- real target users other than the developer;
- select → generate → inspect → download tasks;
- correction burden;
- evidence comprehension;
- coverage expectation;
- Advanced tools discoverability without default overload.

---

## 19. Staged implementation roadmap

No phase below is approved by G6. Each requires separate explicit approval.
G7 was separately approved and shipped. G8A was subsequently separately approved
as the bounded first implementation slice of G8; it hardens only the existing
selected IGDB and checked-in paths. The remaining G8 multi-source coverage work,
G9A, G9B, and every later source remain separately gated.

### Phase 6G-G7 — North-Star Primary Route and Advanced Tools Shell MVP

**Class:** frontend-only runtime

**User problem:** The current five-peer navigation exposes internal project history and splits the primary job across two destinations.

**Scope:**

- make Research a game the default primary route;
- integrate selection and current report presentation into one path;
- add one Advanced tools entry;
- move Manual research, Custom analysis, Saved analysis records, and Examples/demos behind it;
- remove checked-in report examples from the selected-game page;
- label current G4 output as one-source profile scope;
- preserve all API and state contracts.

**Non-goals:**

- no new source;
- no backend/API/schema change;
- no report history;
- no real refinement;
- no provider call expansion.

### Phase 6G-G8 — Structured-Source Fact Projection and Coverage Budget Foundation

**Implementation status:** G8A implements the deterministic selected-IGDB typed
projection, canonical locator, owner/budget, text-only extractor, zero-fact private
result, deterministic-first merge, G2 exact parity, and G4 migration-manifest
foundation. G8A adds no source or multi-source orchestration. Any remaining G8
coverage work requires a separate slice.

**Class:** backend-only automatic-report foundation hardening

**User problem:** Structured source fields and run limitations can be omitted by the LLM extractor, while multi-source facts will exceed the current unbudgeted all-facts assumption.

**Scope:**

- add a provider-neutral deterministic structured-field fact projector;
- partition structured fields from LLM text input;
- introduce bounded per-section fact budgets;
- add a private research-coverage plan;
- preserve one extraction and one primary-selection call;
- keep public prose exact and Python-owned;
- prove public schema/API compatibility or stop for separate migration approval.

**Non-goals:**

- no new external source request;
- no UI redesign;
- no history/persistence.

### Phase 6G-G9A — First Official Product Source Method Selection

**Class:** source-specific feasibility / compliance / runtime-contract planning

**User problem:** Product positioning and official core-experience detail need a second source family, but a generic web fetch is unsafe.

**Scope:**

- select one exact provider/site method;
- freeze URL/domain/method/field/budget/attribution/freshness/retention rules;
- define unavailable behavior;
- define test/fake contract;
- decide whether a runtime slice is eligible.

### Phase 6G-G9B — First Official Product Source Two-Source Report MVP

**Class:** separately approved backend/API runtime

Only eligible after G9A selects an exact source method.

### Later player-feedback and competitor slices

Player feedback and competitor context require separate source contracts and must not be hidden inside G9B.

---

## 20. Recommended order

The selected order is:

```text
G7 primary-route IA
→ G8 structured-source and coverage foundation
→ G9A exact official-product source selection
→ G9B two-source runtime
→ player-feedback source
→ competitor context
→ independent target-user validation
→ history/refinement
```

Why:

1. G7 immediately removes interface overload with low provider risk.
2. G8 fixes extraction omissions and the 43-claim scaling problem before more sources arrive.
3. G9 proves multi-source orchestration through a lower-risk official descriptive source.
4. Player-feedback and competitor work then add the sections that most affect analyst value.
5. Human validation becomes meaningful only after the experience resembles the promised product.

---

## 21. Verification requirements for future slices

### G7

- frontend typecheck;
- focused and full Vitest;
- production build;
- health-only initial mount;
- zero-request Advanced tools open/close;
- primary search/confirm/generate path;
- state continuity;
- focus return;
- 320/390/640 reflow;
- mandatory real Chrome 200%;
- clean console and expected network;
- no API/schema/storage change.

### G8

- deterministic structured-field fact tests;
- source locator and ID stability;
- extractor input partition tests;
- per-section and global fact-budget tests;
- no silent truncation;
- one extraction + one selection;
- G1/G2/G4 parity;
- public schema exact comparison;
- route inventory;
- offline full Python tests;
- frontend regression;
- no live call.

### New source adapters

- exact request construction;
- allowlist and URL validation;
- bytes/time/items;
- redirects/retries/pagination;
- attribution and reuse;
- cleanup;
- unavailable/partial behavior;
- no raw retention;
- fake-only automated tests;
- source/fact/claim relationship integrity;
- product-value acceptance separate from HTTP success.

---

## 22. Stop conditions

Stop a future implementation if it requires:

- generic web browsing or a crawler;
- arbitrary user-supplied URL fetching in the default path;
- silent provider fallback;
- model-memory fact completion;
- restoring free section allocation;
- using section `available` as a quality score;
- moving all current tools into the primary page;
- representing current Project Records as automatic-report history;
- making official product claims count as observed player strengths;
- UGC automation without a sampling/privacy/quotation contract;
- model-only competitor selection;
- post-extraction silent fact truncation;
- a third model call;
- public schema migration without explicit compatibility approval;
- history or private-material retention without a separate contract.

---

## 23. Product consequence

| Area | G6 planning consequence |
| --- | --- |
| G0 | Remains north-star authority; G6 clarifies staged realization and default UI |
| G1/G1.5.1 | Retained unchanged as the semantic-support core |
| G2 | Checked-in proof remains, but future UI moves it under Examples/demos |
| G4 | Retained as one-source profile capability, not complete general report |
| G5 | Remains withdrawn/unexecuted; no longer the immediate next blocker |
| A1 | Remains non-evidence Source Candidate assistance; not promoted |
| C1 | Remains experimental/optional identity helper |
| D1 | Remains Valid Fail |
| API | Remains exactly sixteen operations |
| Schemas | Remain unchanged |
| OpenAI | Remains one extraction plus one primary-selection call |
| Frontend | Future primary route replaces five-peer default presentation |
| Sources | Official product page is first additional-family priority, provider method unselected |
| Evidence | Source, extraction, publication, and adequacy coverage are distinguished |
| Persistence | No change; history/refinement remain later |
| Human validation | Deferred until multi-source + primary shell exist |

---

## 24. Planning acceptance criteria

G6 closes when:

1. manual evidence is classified without overstating human validation;
2. G1.5.1 safety is retained;
3. G4 is formally framed as one-source profile coverage;
4. source coverage and extractor coverage are separated;
5. a section-to-source matrix is frozen;
6. the first additional source-family priority is selected;
7. a hybrid structured/LLM extraction direction is selected;
8. multi-source fact-budget implications are addressed;
9. the primary/advanced information architecture is frozen;
10. G5 sequencing is decided;
11. runtime work is split into bounded separately approvable slices;
12. no source request, UI change, schema change, or repository write occurs.

All criteria are satisfied by this document.

---

## 25. Recommended next approval sentence

```text
批准 Phase 6G-G7 — North-Star Primary Route and Advanced Tools Shell MVP，作为一个 frontend-only bounded runtime slice：将“Research a game”设为唯一默认主路径，在同一连续页面中呈现游戏搜索、显式确认、one-source scope、显式 Generate、current-response report、evidence 与 downloads；将 Manual research、Custom analysis、Saved analysis records 和 Examples / technical demos 移入一个显式 Advanced tools 次级入口，并从 selected-game report 页面移除 checked-in example catalogue。保持现有 identity/provider requests、selected-object lifecycle、G4 one-source backend、16-operation API、automatic-report/current-analysis schemas、evidence semantics、downloads、Manual Intake/Custom/Project Records state、persistence、history、D1/C1/A1/G4/G5 authority全部不变。本批准不授权新 source、backend/API/schema/provider change、report history、refinement、live-provider acceptance、tag 或 Release。
```

---

## 26. Closure statement

Phase 6G-G6 closes as planning-only.

The selected principles are:

> **The default product should expose one research journey, not the history of how its tools were built.**

> **More available sections must come from better source and extraction coverage, not weaker semantic support.**

> **The next meaningful human validation should evaluate a multi-source report in the simplified primary path, not repeat the current one-source prototype.**

No repository file, branch, worktree, commit, pull request, tag, Release, credential, provider call, or retained runtime artifact was created by this planning work.
