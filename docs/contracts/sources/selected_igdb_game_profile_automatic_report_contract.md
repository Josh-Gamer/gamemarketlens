# Phase 6G-G4 — Selected IGDB Game-Profile Source-to-Automatic-Report MVP

## Shipped user story

G4 is the first selected-game, live-source, current-response automatic game-profile
report over one exact-ID IGDB source. Under the later G7 shell, the analyst
explicitly confirms an IGDB candidate, continues to the visible one-source scope,
and explicitly generates the profile report. The
backend reacquires one bounded IGDB game profile for that exact ID, validates and
projects it, cleans up its request token, and then uses the existing automatic-
report fact, claim, citation, Markdown, and JSON pipeline.

This is a one-source game-profile report. It is not representative market evidence,
player-review research, competitor research, market-performance analysis, recent-
announcement research, game-name search-quality acceptance, IGDB provider-quality
acceptance, or an end-to-end multi-source automatic market report. D1 remains
**Valid Fail — quality thresholds failed**, and C1 remains experimental/optional.

## Volatile selected research object

React owns one automatic-report-only value with exactly these meanings:

```ts
{
  provider: "igdb";
  sourceGameId: number;
  title: string;
  selectionRevision: number;
}
```

Only explicit confirmation of an IGDB candidate creates it; both name-search and
exact-ID candidates are eligible. A manual-title or Wikidata confirmation clears
or does not create it. A new confirmation creates a new revision even when the
title is unchanged. Identity input edits, a new search, Change game, Clear game
setup, Reset Manual Intake, a successful Restore, an applied Manual Intake handoff,
and the relevant reset/unmount lifecycle clear it. Objective-only edits and
ordinary top-level mode switches preserve it.

The value does not enter `ConfirmedGameIdentity`, Custom requests, handoff bytes,
browser draft v1, dirty calculation, URL/history, browser storage, candidate
files, Project Records, D1, `cmp-*` / `fb-*`, report history, or any persistence.
It is never reconstructed from title equality, provider completion order, or a
stale candidate response. Under G7, `Continue to profile report` only
scrolls/focuses the primary one-source scope; it issues no report request.

## FastAPI contract

G4 adds the sole sixteenth method/path operation:

```text
POST /api/research-reports/igdb-game-profile
```

It accepts no query parameters. Its strict JSON body has exactly these keys:

```json
{
  "igdb_id": 123,
  "selected_title": "Validated candidate title",
  "research_object_revision": 4
}
```

The ID and revision are positive integers. The selected title is a safe, nonempty
value bounded to 180 Unicode scalars and 720 UTF-8 bytes. Extra fields, multipart,
browser-supplied URLs, provider configuration, source text, packet paths, and
candidate metadata are rejected.

A successful safe envelope has an exact `data` object with these keys:

```text
operation
research_source
rendered_markdown
json_export
run_metadata
```

`operation` is `research_report_igdb_game_profile_run`. `research_source` contains
exactly `provider: "igdb"`, the positive `source_game_id`, and the upstream-
validated canonical `title`. The route cross-checks that source against the
request, report research object, sole Source Record, provider/report metadata,
and exact Markdown before publication. Responses are `Cache-Control: no-store`
and the complete successful envelope remains under the existing 1 MiB automatic-
report cap. Health includes `research_report_igdb_game_profile_run`; existing
capability names are unchanged. The complete local FastAPI inventory is exactly
sixteen method/path operations.

## Exact IGDB source request

G4 owns an adapter and service independent from the C1 identity adapter, query,
public response, guard, and uncertainty latch. It makes exactly one IGDB Games
request after token acquisition and validation:

```text
where id = <positive IGDB ID>;
fields id,name,url,summary,storyline,genres.name,game_modes.name,themes.name,player_perspectives.name,game_type.type,game_status.status,version_parent.id,version_parent.name,version_title,parent_game.id,parent_game.name,involved_companies.developer,involved_companies.publisher,involved_companies.company.name,platforms.name,first_release_date,release_dates.date,release_dates.human,release_dates.platform.name,release_dates.release_region.region,release_dates.status.name;
limit 1;
```

There is no search, name fallback, second query, pagination, retry, redirect,
Wikidata fallback, `fields *`, similar-games, ratings, popularity, media, websites,
arbitrary expansion, or candidate-URL fetch. The response must be a JSON array
with at most one item. Zero items fail closed with no source/report publication;
multiple items, a wrong ID, unknown fields, malformed present fields, or malformed
nested rows also fail closed. Every present nested row is validated before any
projection is published, and no raw provider body is retained.

Phase 6G-G4.2.5 adds one input-compatibility exception for expanded taxonomy
references only. Under the IGDB enum-to-table retained-value contract, present
`game_type.id` and `game_status.id` accept strict non-negative Python integers,
including zero; their required `type` / `status` text remains strictly validated,
and the reference ID is not projected. Negative integers, booleans, floats,
numeric strings, unknown keys, and malformed text or objects fail the whole
profile closed. Every other present top-level, named-reference, list-resource,
involved-company, company, release-row, release-platform, release-region, and
release-status ID remains strict positive-only. This synthetic/offline
compatibility closure changes no request field or byte, transport, public schema,
API, sixteen-operation inventory, Source Record, report, provider-quality
conclusion, or live-provider authority.

## Source bounds and canonical URL

The source-specific bounds are:

- 262,144 bytes for the decompressed Games response;
- one game item;
- 32 received rows per nested list and 12 projected rows/values;
- 6,000 Unicode scalars and 24,000 UTF-8 bytes received for each summary/storyline,
  followed by deterministic exact-prefix projection to 2,000 validated scalars;
- 8,000 characters and 32,000 UTF-8 bytes for canonical projected `content_text`;
- 500 characters for the upstream canonical URL and the existing 500-character
  public safe excerpt;
- 4/3/8/4-second token/validate/Games/revoke stage caps and one 20-second overall
  source deadline.

Canonical `content_text` is compact, key-sorted UTF-8 JSON containing only the
approved projection and explicit projection limitations. List truncation and long-
text projection are recorded in those limitations.

The canonical URL comes only from the upstream `url` field. It must use exactly
`https`, host `www.igdb.com`, no userinfo, explicit port, query, fragment, percent-
encoded path, or repeated slash, and a bounded `/games/<safe-item-path>` path.
Missing or invalid URLs fail closed. The backend never guesses a slug/URL from the
ID and never substitutes the IGDB home page.

## Credential lifecycle and LLM boundary

The live path requires the existing settings `GMI_IGDB_CLIENT_ID`,
`GMI_IGDB_CLIENT_SECRET`, `GMI_RESEARCH_REPORT_PROVIDER=openai`,
`GMI_RESEARCH_REPORT_OPENAI_MODEL`, and `OPENAI_API_KEY`. It adds no setting.
Research-report OpenAI configuration is preflighted before any Twitch/IGDB call;
missing or mock configuration therefore produces zero Twitch, IGDB, and OpenAI
calls.

The successful order is request validation → OpenAI configuration preflight →
one token acquisition → one token validation → one exact-ID Games request →
strict in-memory typed projection → successful token revocation/discard →
deterministic structured-fact projection → one summary/storyline-only extractor
call → owner/locator/budget validation and deterministic-first merge → trusted fact
validation → one flat primary-fact-selector call → claim/section/citation
validation → one current response. The call ledger is exactly 1/1/1/1 for token, validation,
Games, and revocation, followed by exactly two OpenAI calls. Cleanup completes
before the extractor. There are no retries, tools, web search, provider storage,
model-memory completion, or fallback. Both OpenAI stages use the same explicit
model, `store=False`, and `max_retries=0`.

G8A.2 gives this selected-profile path a separate configured extractor schema and
prompt version. Every model-produced draft must cite exactly one declared
summary/storyline segment through exactly one `SourceReference`; the prompt forbids
combining segments or presenting cross-source corroboration, comparison, consensus,
contradiction, or inference. A valid provider-private draft is converted explicitly
to the unchanged generic `FactDraft` before owner/locator/budget validation. A
multi-reference or otherwise invalid structured result maps to the safe provider
error `The fact-extraction output did not satisfy the required structured
contract.` after the one extraction attempt. There is no repair/retry, selector
call, trusted fact ID, or partial report publication on that path.

G8A.3 separately aligns the G4 summary's existing owner quotas with the selected
provider boundary. The private schema and selected input expose one required
`product_positioning` slot and one required `core_experience` slot, each capped at
one; storyline retains one core-experience slot. Empty arrays represent an absent
or unsupported segment. Exact source ID and locator binding is checked before the
fixed summary-positioning, summary-core, storyline-core flatten order. The 15-draft
plan and downstream validator remain unchanged, and two same-type summary drafts
now fail at structured parsing rather than later owner counting.

G4 owns one active-run guard. The source lifecycle has an independent cleanup-
uncertainty latch: uncertain cleanup blocks only G4 until backend restart and
overrides a pending source/projection error. Cancellation retains cleanup-before-
publication behavior. It does not change the independent C1 identity guard/latch.

## Source, evidence, and report semantics

G8A retains the exact pre-G8A canonical content text, digest, source ID, and safe
excerpt while adding a private process-local typed wrapper. That wrapper contains
only the approved bounded typed projection, typed limitation events, and declared
summary/storyline segments; it retains no raw response and enters no public shape.

The strict projection directly creates one `ResearchObject`, one `SourceRecord`,
and one non-persistent `ValidatedSourceMaterial`; it does not pretend to be a
`checked_in_fixture` packet. The research object uses upstream title, source
`IGDB`, the decimal exact ID, strict upstream canonical URL, request revision,
and Python-owned deterministic ID.

The sole Source Record uses family `identity_official_metadata` and type
`igdb_game_profile`, but its visible attribution and reuse note explicitly say
that IGDB is a third-party game-database source, not an official developer or
publisher statement, that deterministic facts use the typed bounded projection,
that optional extraction sees only summary/storyline and may add at most three
drafts, and that the report has one-source profile scope. Its provider source ID
is the decimal IGDB ID; retrieval time is aware UTC; published,
language, platform, and region are null; digest/ID ownership remains deterministic
Python; and validation outcome is `validated`.

`run_research_report_from_validated_materials()` is the one shared G1 core. G8A
adds private deterministic projection, owner/locator/type/budget validation, and
a deterministic-first merge before the existing trusted fact boundary. It still
owns extractor invocation, trusted `fact-*` IDs, fact validation, synthesis,
trusted `claim-*` IDs, the fixed twelve sections and statuses, top findings,
claim evidence audit, citation validation, report ID/time, Markdown, and
`automatic_research_report_v1` JSON. A one-source report may mark unsupported
sections unavailable rather than inventing content. G4 adds no second pipeline,
provider role, public schema, fact type, section, ID format, or renderer. G8A.2
later adds only the selected-profile private extractor schema and prompt described
above.

The original checked-in path remains `run_research_report_example()`: it loads its
unchanged packet and fixture/OpenAI example providers, then delegates to the same
generic core. Its checked-in IDs, fixtures, fixture provider metadata, CLI,
Markdown/JSON bytes, G2 response, and browser downloads remain exact. The fixture
provider continues to read the exact checked-in FactExtractionContent and retains
legacy free-text locators. Selected G4 fact/claim/top-finding/audit relationships
and Markdown/JSON bytes migrate deterministically under
`tests/fixtures/research_reports/g8a_selected_igdb_migration_manifest.json`. G1.1
later advanced the shared OpenAI report-synthesis prompt/version to v2 for the
primary-count contract; G1.2 advanced that shared synthesizer to v3 with its
provider-only section-status shape for both paths. G1.2.1 subsequently changes
only that provider schema from explicit-discriminator `oneOf` composition to a
plain nested `anyOf` union.

G8A.2 does not change that generic checked-in extractor or the public
`FactExtractionResult`; those remain multi-reference-capable. It changes no G4
request, source projection, preset, call budget, public schema, response, frontend,
or retention behavior.

Current-analysis schema `3c.3` and its separate mock/default/provider behavior are
unchanged.

## React result and recovery contract

G7 places the selected-game panel directly on the `Research a game` primary
route. Entry and confirmation never auto-run. Continue focuses the scope heading
without a request. The panel displays title, IGDB ID, exact-ID IGDB source, possible
profile/release/platform/core-experience coverage, current-response-only retention,
and the explicit absence of collected player feedback, competitor context, market
context, and recent announcements. Duplicate in-flight submission is disabled.

The checked-in catalogue is no longer present on the primary surface; it is lazy
only under Advanced → Examples and technical demos → Automatic report technical
demo. Selected and checked-in results still form a strict discriminated union and
share the single `AutomaticResearchReportResult` presenter, twelve-section
navigation, top-finding round trips, focus-managed claim → fact → source inspector,
tabs, and exact browser-local Markdown/JSON downloads. Each surface displays only
its compatible result. A selected-result filename is safely derived from validated
title and IGDB ID.

Any successful run replaces the current result, selects Report, and closes/clears
the inspector. A failed retry for the same selection preserves the prior valid
result, tab, and inspector while displaying the safe error. Selection revision
change aborts/invalidates an old selected run, ignores a late response, and clears
only a selected result bound to the old revision; an unrelated checked-in result
survives but is not presented on the selected surface. Ordinary primary/Advanced
round trips preserve valid state. These interactions issue no extra request and
mutate no URL, history, local/session storage, or IndexedDB. G7 changes no G4
backend, request, response, provider, source, report, download, or retention
contract.

## Errors, privacy, and retention

Safe envelope categories distinguish invalid input/title binding, missing IGDB or
OpenAI configuration, busy, authentication, timeout, rate limiting, upstream/
response validation, cleanup uncertainty, provider execution, citation validation,
invalid export, and generic unexpected failure. Failures publish no partial data,
source, or report and trigger no silent fallback.

The service retains no raw Twitch/IGDB/OpenAI response, token, credentials, source
snapshot, report history, Project Record, or browser storage. Public output contains
only the bounded Source Record, validated facts/claims/citations, report, and run
metadata. No stack, secret, raw request, local path, or hidden reasoning crosses
the response/log/export boundary.

## Verification authority

Automated verification is offline and uses injected fake transports/providers only.
It covers the fixed query/allowlist, strict projection and URL matrix, text/list/
body bounds, deterministic content, exact credential order and cleanup, guard/latch,
selected-title/revision binding, shared-core compatibility, strict API projection,
exact sixteen-route inventory, React selection lifecycle, strict TypeScript guards,
unified result/focus/download behavior, and failure/recovery. Browser acceptance
uses fake local FastAPI/Vite only and includes 320/390/640 CSS-pixel widths plus the
separate required real-Chrome 200% check. No `.env` or real credential is read and
no live Twitch, IGDB, or OpenAI request is part of verification.

## Phase 6G-G1.1 shared-synthesizer relationship

`Phase 6G-G1.1 — Automatic-Report Primary-Claim Synthesis Contract Alignment
Hardening` changed only the shared optional OpenAI report synthesizer used after
G4 source cleanup. At G1.1 delivery, G4 used
`openai-research-report-synthesizer-v2`, whose instruction and internal
structured-output description state the existing report-wide 1–5 primary-claim
invariant; Python still validates it without post-hoc
promotion, demotion, truncation, reordering, or rewriting.

G4 still performs one exact-ID source lifecycle, cleanup before OpenAI, one
extraction, and one synthesis with zero retry or fallback. Its IGDB query, fields,
transport, token lifecycle, source projection, guards/latch, API, schemas, sections,
IDs, frontend, and current-response-only retention are unchanged. This offline fake-
only contract correction is not live-provider acceptance: G4 remains experimental,
G4.2.2 remains **Fail**, and G4.2.3.1 remains invalid and outside accepted
authority. It makes no D1 or C1 reinterpretation; D1 remains Valid Fail and C1
remains experimental/optional.

## Phase 6G-G1.2 shared-synthesizer relationship

`Phase 6G-G1.2 — Automatic-Report Section-Status Synthesis Contract Alignment
Hardening` changes only the shared optional OpenAI report synthesizer used after
G4 source cleanup. At G1.2 delivery, G4 reused
`openai-research-report-synthesizer-v3` and its provider-only
status-discriminated section shape: `available` requires a nonempty summary and
at least one claim, while every unavailable status requires a nonempty limitation
and zero claims. Parsed output is still converted into the existing public report
draft and passes every authoritative Python validator; invalid section output
fails closed before any report, Markdown, JSON, or partial claim publication,
without post-hoc repair.

G4 retains one exact-ID source, the unchanged query, fields, transport, bounds,
URL projection, guards/latch, and Twitch token lifecycle, cleanup before OpenAI,
one extraction, one synthesis, zero retry or fallback, and production
`store=False`. The temporary `store=True` manual diagnostic that supplied the
structural defect input grants no retention authority; no real request, response,
IDs, prose, or provider log is retained here.

This offline synthetic contract correction is not a live-provider checkpoint or
provider acceptance. G4 remains experimental, G4.2.2 remains **Fail**, and
G4.2.3.1 remains invalid and outside accepted authority. It changes no API,
schema, source, frontend, persistence, privacy, or retention contract and makes
no D1 or C1 reinterpretation; D1 remains Valid Fail and C1 remains
experimental/optional.

## Phase 6G-G1.2.1 shared-schema relationship

`Phase 6G-G1.2.1 — OpenAI Section-Union Structured-Schema Compatibility
Correction` changed only the shared provider-only v3 synthesis schema that G4
used at that delivery after source cleanup. It removes the explicit Pydantic
discriminator so the
unchanged, mutually exclusive available/unavailable status literals produce a
supported two-branch nested `anyOf`; the schema root remains an object. The v3
prompt, branch fields and bounds, explicit conversion to the public report draft,
and every authoritative Python validator remain unchanged, with no post-hoc
rewriting.

G4 still performs one selected exact-ID IGDB source lifecycle with the unchanged
query, fields, transport, URL projection, guards/latch, and Twitch token cleanup,
followed by one extraction and one synthesis with zero retry or fallback and
production `store=False`. G1.2.1 changes no source record, API operation, envelope,
schema, frontend, persistence, privacy, or retention contract and adds no second
source.

The correction is verified only with offline synthetic dependencies. It is not a
live provider checkpoint or an IGDB source correction. G4 remains experimental,
G4.2.2 remains **Fail**, G4.2.3.1 remains invalid and outside accepted authority,
D1 remains Valid Fail, and C1 remains experimental/optional.

## Phase 6G-G1.3 shared primary-selection relationship

`Phase 6G-G1.3 — Structurally Bounded Primary-Claim Selection Contract` changes
only the shared optional OpenAI synthesis contract that G4 invokes after the
unchanged IGDB cleanup boundary. G4 now reuses
`openai-research-report-synthesizer-v4`. Each provider-only claim carries a
current-call temporary `claim_key` instead of `importance`, and the required
whole-report `primary_claim_keys` array is structurally bounded to 1–5 items. The
model owns the explicit selection; Python only fails closed on duplicate or unknown
key relationships and deterministically projects exact selector membership to the
unchanged public primary/supporting field.

Temporary keys are not trusted claim IDs and are discarded before public
`ReportSynthesisContent`, claim canonicalization, report rendering, JSON, API, or
React. Selector order does not reorder report claims or top findings. Python does
not rank, truncate, demote, repair, or auto-select. The unchanged generic 1–5
Python validator remains defensive authority for fixture and injected providers.

G1.3 changes no G4 source, exact-ID query, fields, transport, bounds, URL
projection, guards/latch, Twitch token lifecycle, cleanup-before-OpenAI ordering,
Source Record, operation, envelope, frontend, persistence, privacy, or retention
contract. G4 remains one source, one extraction, one synthesis, `store=False`, zero
retry, zero fallback, and no temporary-key retention. Verification is synthetic
and offline: this slice is not a live checkpoint or IGDB source hardening, and it
establishes no provider acceptance. G4 remains experimental, G4.2.2 remains
**Fail**, G4.2.3.1 remains invalid and outside accepted authority, D1 remains Valid
Fail, and C1 remains experimental/optional.

## Phase 6G-G1.5 shared semantic-support relationship

`Phase 6G-G1.5 — Deterministic Claim-to-Fact and Grounded Section Narrative
Runtime Hardening` changes only the shared post-extraction synthesis contract and
public-content projection that G4 reuses. The exact-ID IGDB query, fields,
transport, bounds, URL projection, guards/latch, Twitch token lifecycle, cleanup-
before-OpenAI ordering, Source Record, operation, request/envelope, selection
lifecycle, persistence, privacy, and retention contracts remain unchanged.

After cleanup, G4's second OpenAI call now uses
`openai-research-report-synthesizer-v5` and returns the same private prose-free
`ReportSynthesisPlan` as the fixture path: exactly eleven ordered section plans,
coverage-consistent status, one supplied validated fact ID per temporary-key claim,
and 1–5 ordinary primary selectors. The shared Python projector receives fixed G4
coverage. `player_feedback_themes`, `competitor_comparison`, and
`recent_developments` are `not_collected`; all other sections are collected but may
be insufficient unless a matrix-compatible publishable fact exists. Atomic source
failure still fails the operation and is never converted to a partial report.

The one-source G4 path cannot publish `analysis_inference` because inference needs
at least two distinct source IDs, no blocking conflict, exact fact text, correct
section mapping, and supporting importance. Observation and quotation-summary
claims use exact fact statements/classes and one fact ID. Python owns controlled
titles, first-claim summaries, fixed unavailable limitations, and supporting
executive-summary duplicates. Top findings remain ordinary primary claims.

Public field shape remains exactly `automatic_research_report_v1` /
`general_game_report_v1`, and the API remains the sole sixteenth operation. Claim
IDs, audit IDs, Markdown, JSON, and current-response download bytes may migrate
because deterministic public content changes; source/fact identity rules do not.
The trace proves relationship resolution and exact claim-to-fact projection, not
source truth, credibility, freshness, or provider-wide factual accuracy. The prior
successful manual publication remains a single-case live smoke with identified
semantic-support limitations, not provider acceptance or a G4 pass. G4 remains
experimental; G4.2.2 remains **Fail**, G4.2.3.1 remains invalid and outside
accepted authority, and G5 remains withdrawn and unexecuted.

## Phase 6G-G1.5.1 shared deterministic-allocation relationship

`Phase 6G-G1.5.1 — Deterministic Section Allocation and Provider Fact-Selection
Contract Correction` changes only the generic post-extraction core that G4 reuses.
The exact-ID IGDB request/query/fields, strict source projection, URL, guards/latch,
Twitch token lifecycle, cleanup-before-OpenAI ordering, Source Record, sole
sixteenth operation, request/envelope, selection lifecycle, current-response
retention, persistence, privacy, and frontend contracts remain unchanged.

After cleanup and extraction, Python—not the second provider call—publishes every
bounded lawful fact exactly once, maps each validated fact type to its sole section,
and derives structural status from facts plus fixed G4 coverage. G4 still marks
player feedback, competitor comparison, and recent developments `not_collected`;
other empty sections are `insufficient_evidence` unless conflict blocks their
relevant facts. `available` means only that a lawful publishable claim exists, not
that one IGDB profile is complete, adequate, credible, fresh, representative,
useful, or high quality.

G4's second call now uses `openai-research-report-synthesizer-v6` and receives only
research identity/title/revision plus eligible primary candidates. Each candidate
contains fact ID, deterministic section, subject, exact statement, observation or
quotation-summary classification, distinct-source count, and optional limitation.
It receives no source IDs/records/body/URL, coverage, section contract, public
claim, or report structure and returns only 1–5 `primary_fact_ids`. A one-source G4
run still cannot publish or select inference. The selector cannot repair an
extractor omission or misclassification and cannot change section allocation or
status.

Python retains exact fact-text claims, fixed titles and limitations, first-claim
summaries, supporting executive duplicates, trusted IDs, citation audit, and
fail-closed publication. There is still exactly one extraction plus one selection
call, `store=False`, zero retry/repair/fallback, and no third call. Public schemas,
source/fact/claim/Top/audit identity, substantive checked-in output, and operation
count remain exact; provider metadata and checked-in sample bytes migrate. This
correction is offline/synthetic verification, not source-truth, provider-wide,
human-validation, or G4 acceptance. G4 remains experimental; G4.2.2 remains Fail,
G4.2.3.1 remains invalid/outside authority, and G5 remains withdrawn.
## Phase 6G-G4.1.1 verification relationship

G4.1.1 changes only the repository's offline test and verification contract. Root
pytest setup removes the seven provider-selector/model/credential variables before
test-module collection, blocks outbound DNS/socket paths and real OpenAI client
construction, and preserves only the private authenticated loopback socket pair
required by Windows event loops for in-process ASGI tests. Fixture, fake-OpenAI,
current-analysis mock, API, and selected-IGDB tests explicitly own mock settings or
injected fakes. A dynamically resolved, repository-external, GUID-scoped temp root
must pass write/read/delete and child-cleanup probes before pytest or mypy use, and
only that slice-owned root may be cleaned up afterward.

This hardening does not change G4 production code, settings semantics, the live
OpenAI factory, the IGDB query or fields, the exact sixteen-operation API, schemas,
prompts, report sections/statuses, source/evidence semantics, or current-response
retention. It performs no real provider call and supplies no provider- or product-
quality evidence. G4.2 remained separately approval-gated and was not created or
executed by G4.1.1.

## Phase 6G-G4.2.2 real-provider checkpoint relationship

The separately approved [G4.2.2 frozen protocol](selected_igdb_automatic_report_real_provider_checkpoint_g4_2_2_protocol.md)
and [result authority](../../history/records/acceptance/selected_igdb_automatic_report_real_provider_checkpoint_g4_2_2_result.md)
exercise this unchanged contract as one single-operator, single-case, one-source,
one-run, non-human, and non-representative product proxy. Its fresh Stage A found
exactly one exact-equal public candidate, completed token cleanup, and received
explicit operator confirmation without substitution. Stage B completed its one
token/validate/exact-ID Games/revoke lifecycle with HTTP 2xx results and confirmed
revocation, but the current exact-ID response failed the shipped strict source
projection. The checkpoint therefore closed **Fail** with exact trigger
`stage_b_source_response_invalid`.

The failure was closed before source publication and before OpenAI: fact extraction
and report synthesis each remained at zero calls, and no Source Record, report,
fact, claim, citation, section result, or usefulness score was produced. This
checkpoint establishes neither report quality nor provider-wide completeness and
does not authorize relaxed projection, query/field changes, remediation, retry,
replacement, or rerun. It changes no G4 runtime/API/schema/source/provider/prompt/
retention contract; exactly sixteen operations remain.

## Explicit non-goals

G4 adds no second live source family, Wikidata detail, Steam Store/Reviews/News
promotion, developer/publisher website fetch, arbitrary URL/web search, crawler,
ratings/popularity, similar games, automatic competitor selection, cross-provider
aggregation, identity persistence, automatic confirmation, queue/background job,
Refine flow, report persistence/history/latest-five retention, Project Record
storage, Manual Intake redesign, schema migration, deployment, or D1 rerun/
reinterpretation.
