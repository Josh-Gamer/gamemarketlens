# Game Market Intelligence Agent

## Product overview

### Future product direction

> Enter a game name and receive a trustworthy, traceable, downloadable game
> research report that can be refined when needed.

[Phase 6G-G0](docs/game_name_to_automatic_research_report_north_star_rebaseline_planning.md)
is the canonical planning authority for this future default journey:

```text
Select game
→ Generate report
→ Inspect evidence
→ Download or reopen
→ Refine only when needed
```

The direction uses controlled source adapters, bounded structured fact extraction,
generalized `src-*` → `fact-*` → `claim-*` relationships, report synthesis, and
a latest-five recent-report history. Deterministic code remains in charge of
network and credential bounds, identity revisions, IDs, schema and citation
validation, conflicts, publication, retention, eviction, and deletion.

[Phase 6G-G11 — Provider-Neutral Game Match Aggregation and Report-Eligible
Selection Planning](docs/provider_neutral_game_match_aggregation_and_report_eligible_selection_planning.md)
defines the staged game-first identity layer. [Phase 6G-G11A](docs/phase_6g_g11a_provider_neutral_game_match_aggregation_selected_identity_foundation_contract.md)
ships its isolated technical preview: backend-owned deterministic aggregation
retains every IGDB/Wikidata provider record, while React can explicitly own one
volatile provider-neutral selected identity. The current G7.1 search remains the
primary route. [Phase 6G-G11B](docs/phase_6g_g11b_exact_qid_wikidata_profile_source_wikidata_only_report_mvp_contract.md)
adds only an explicit Wikidata-only action inside that technical preview: one
fresh exact-QID `wbgetentities` source, deterministic allowlisted projection,
one source-local current-response report, and the shared evidence/download
presenter. Selection itself remains request-free. G11B adds no combined report,
primary-route cutover, persistence, or history. [Phase 6G-G11B.1](docs/phase_6g_g11b_1_bounded_wikidata_linked_item_label_resolution_readability_hardening.md)
hardens readability inside that same source: one optional labels-only batch
resolves at most the first 32 stable unique linked QIDs using requested-language
then English labels. Exact QIDs and entity URLs always remain, unresolved values
fall back to QID-only text, and label-stage failure does not invalidate the
  primary source. This is still one community-maintained Wikidata Source Record.
  [Phase 6G-G11C](docs/phase_6g_g11c_combined_igdb_wikidata_conflict_aware_report_foundation_contract.md)
  separately adds one explicit Advanced-tools combined action with fresh exact-ID
  IGDB and exact-QID Wikidata Source Records, truthful one-source partial coverage,
  and conservative visible differences. [Phase 6G-G11C.1](docs/phase_6g_g11c_1_technical_preview_report_handoff_and_selection_invalidation_closure.md)
  completes the same technical-preview handoff for eligible IGDB-only selections by
  reusing the existing G4 operation and shared result presenter. Only a current
  combined `source_identity_mismatch` invalidates the volatile match and requires a
  new Resolve/Select; ordinary report/source failures preserve it.
  [Phase 6G-G11D](docs/phase_6g_g11d_provider_neutral_primary_route_cutover_and_steam_binding_continuity_contract.md)
  cuts this provider-neutral aggregation and selection owner over to the ordinary
  `Research a game` route. Eligible IGDB-only, Wikidata-only, and combined
  selections dispatch their existing report operation from one primary workspace.
  An exact IGDB member can separately create one volatile Steam compatibility
  binding for the existing Steam-backed report family; Wikidata-only selection
  remains truthfully ineligible. Manual research receives only explicit
  title/scope-revision handoff, while Advanced diagnostics and exact-ID IGDB
  compatibility remain isolated from ordinary state. Inventory remains exactly
  twenty-three operations and twenty-two health capabilities.

`Phase 6G-G1 — Generalized Evidence and LLM-Synthesized Automatic Report
Foundation MVP` ships the checked-in-packet, fixed-report foundation: strict
generalized evidence contracts, deterministic fixture providers, an optional
bounded two-call OpenAI extraction/synthesis path, and explicit CLI current-run
Markdown/JSON files. `Phase 6G-G1.5 — Deterministic Claim-to-Fact and Grounded
Section Narrative Runtime Hardening` keeps those two stages but changes synthesis
to a provider-neutral private plan of fact references and primary membership.
Shared Python alone publishes exact fact-text claims, classifications, fixed
section-local titles, summaries, unavailable limitations, and the derived
executive summary. Eligible inference is multi-source and supporting-only. This
hardens claim-to-fact semantic identity; it does not independently establish
source truth, credibility, freshness, or provider-wide accuracy. `Phase 6G-G1.5.1
— Deterministic Section Allocation and Provider Fact-Selection Contract
Correction` keeps that safety boundary but removes provider-owned section allocation
and status recomputation. Python now publishes every lawful bounded ordinary fact
exactly once, maps validated fact types to one section, derives structural status
from facts plus coverage, and asks the second stage only for 1–5 primary fact IDs.
Section `available` therefore means at least one lawful publishable claim exists; it
is not a completeness, quality, credibility, freshness, or usefulness score.
`Phase 6G-G2 — Checked-In Automatic Report Preview,
Evidence Review, and Download MVP` reuses that unchanged service through two
registry-only FastAPI operations and one React destination. G2 does not acquire
live sources, start from a game name, persist reports, or implement report
history. `Phase 6G-G2.1 — Automatic Report Navigation, Evidence-Inspector Focus,
and Comprehension Hardening` adds only frontend-local status comprehension,
bidirectional focus navigation, and safer inspector focus/closure over that same
current response. `Phase 6G-G3 — IGDB Existing-Response Candidate Disambiguation
Presentation Hardening` is a partial Route 2B implementation: it improves only
existing-response IGDB candidate cards and adds no request, query, response,
confirmation, evidence, or persistence contract. `Phase 6G-G4 — Selected IGDB
Game-Profile Source-to-Automatic-Report MVP` is the first selected-game, live-
source, current-response automatic game-profile report over one exact-ID IGDB
source. It is a partial Route 3 implementation, not the end-to-end multi-source
Route 4 journey; recent-report history remains unimplemented. Phase 6G-G8A —
Deterministic Structured-Fact Projection and Text-Only Extraction Runtime
Foundation keeps that source and public result shape while moving approved IGDB
structured fields into fixed Python-owned fact slots. Only bounded summary and
storyline segments enter the one extraction stage; typed projection limitations
become deterministic limitation facts, and the second model stage remains a flat
1–5 primary-fact selector. G2 fixture IDs and bytes remain exact. Selected G4
fact/claim IDs and rendered bytes migrate deterministically under a checked-in
test manifest. G8A adds no source, API operation, schema, frontend behavior,
history, refinement, or persistence.

`Phase 6G-G8A.2 — Selected Profile-Report Single-Segment Fact Extraction
Contract Alignment` corrects only the configured OpenAI extractor used by G4,
G9B, and G9B.2. Those selected-profile paths now validate every model-produced
draft against a provider-private exact-one `source_references` schema before
converting it to the unchanged generic `FactDraft`; the checked-in G1/G2 path
retains its existing multi-reference-capable generic extractor. Invalid merged
segment or cross-source output fails once with a safe provider error, with no
repair call, selection call, or partial report publication.

`Phase 6G-G8A.3 — Selected-Profile Fact-Type Owner-Slot Extraction Contract
Alignment` closes the separate quota-visibility gap left after G8A.2. The G4 and
G9B/G9B.2 selected extractors now use preset-specific required slot arrays whose
`maxItems`, fact type, classification, source reference, and locator ownership
match the existing Python owner budgets. G4 summary is structurally limited to one
positioning plus one core-experience draft; Steam About is limited to two plus one.
Invalid same-type overflow fails after the sole extraction attempt with no repair,
selector call, truncation, or partial report.

`Phase 6G-G9B — Explicit Steam AppID Binding and IGDB + Steam Store Two-Source
Limited Research Report MVP` adds one optional analyst-reviewed Steam AppID/
expected-title binding and one separate current-response report operation. It
reacquires the confirmed exact-ID IGDB profile, then performs one fixed bounded
Steam Store product-page GET, requires exact title parity, publishes two ordered
Source Records under an 18-draft preset, and reuses the same one extraction plus
one primary-selection call. This limited report is commercial/platform metadata,
not representative market research; it adds no Steam search, discovery, auto-
match, fallback, persistence, history, or general multi-source orchestration.

`Phase 6G-G9B.2 — Chrome/Edge WebExtension-Assisted User-Completed Steam
Product-Page Handoff MVP` adds the one exact same-AppID age-check redirect outcome
that direct G9B may classify without following it, plus a process-memory grant and
single-use pairing. After an explicit **Prepare browser handoff** action, the local
Chromium Manifest V3 extension can transfer one allowlisted parser capsule from an
explicitly chosen final Steam product page through the paired React tab and the
sole user-page API operation. The user completes every provider step manually;
GMI imports no Cookie, session, account, or payment state, retains no raw capture,
and performs no challenge automation. G9B.2.1 preserves canonical/OG candidate
order and multiplicity and keeps parser-ignored subtrees out of title, short-
description, and About text. G9B.2.2 makes marker and candidate emptiness plus
canonical-`rel` edge stripping match Python `str.strip()` exactly, including the
`U+FEFF` and Python-only-whitespace differences. Neither correction expands
permissions, API, pairing, React, report, privacy, or retention behavior.
G9B.3.1 then corrects the shared Python parser's separate About-heading false
negative: it requires exactly one first-nonempty `About This Game` marker and
projects later nonempty content headings in DOM order while empty headings remain
inert. Missing, duplicate, or pre-marker content headings still fail closed.
This local Chrome/Edge development path is not live-provider acceptance, a manual-
HTML fallback, or a generic connector.

[Phase 6G-G10A — Bounded Player-Feedback Evidence Dimension Source Method and
Trust Contract Planning](docs/phase_6g_g10a_bounded_player_feedback_evidence_dimension_source_method_and_trust_contract_planning.md)
retains Valve's documented Steam User Reviews Get List method as the historical
base authority. The later
[Phase 6G-G10A.1 — Bounded English and Simplified-Chinese Steam Review Language,
Sampling, and Trust Contract Amendment](docs/phase_6g_g10a_1_bounded_english_and_simplified_chinese_steam_review_language_sampling_and_trust_contract_amendment.md)
is the planning authority read with that base: four fixed,
non-paginated `english`/`schinese` positive/negative strata, at most four eligible
unique reviews per stratum and sixteen model-visible reviews total, without quota
borrowing. Output remains aggregate English paraphrase only; language is not
nationality, residence, sales region, or market representation. The implemented
[Phase 6G-G10B bilingual player-feedback source MVP](docs/phase_6g_g10b_steam_user_reviews_bounded_bilingual_player_feedback_source_mvp_contract.md)
realizes that frozen method in two new capability-isolated operations. It acquires
four bounded recent English/Simplified-Chinese recommendation strata only after an
explicit action, publishes aggregate English paraphrases with count-only coverage,
and remains current-response-only, non-persistent, non-representative, and without
live-provider acceptance. G9B, G9B.2, and the shared WebExtension remain separate
and unchanged.

### Current shipped product

The current product turns bounded, manually supplied competitor and player-
feedback inputs into a decision-ready, evidence-backed brief. It is a portfolio-
grade workflow for game publishing and market analysis, not a generic chatbot or
live research agent.

The current React workflow opens on one continuous **Research a game** path. One
explicit **Search games** action discovers volatile identity candidates through
independent Wikidata and configured IGDB helpers; the analyst must confirm a title
before proceeding. IGDB cards derive a UTC first-release year from the existing
response and expose current version/parent context, ordered alternative/localized
titles, match reasons, and ambiguity notes without another request. Identity
discovery does not start research, create evidence, analyze inputs, or generate a
report. Provider-wide **About Wikidata** and **About IGDB** links are separate from
candidate record links: Wikidata cards link to the exact QID, while an IGDB card
links only to a strictly derived `https://www.igdb.com/games/<slug>` URL and shows
neutral unavailable text when its response has no linkable slug. The secondary
**Can't find the right game?** disclosure retains the zero-request entered-title
fallback and routes it to Advanced → Manual research. Wikidata selection currently
does the same; neither path enables the automatic report. After an IGDB
confirmation, **Continue to profile report** moves focus to
a visible one-source scope without a request. With no Steam binding,
**Generate profile report** retains the existing one-source behavior. The analyst
may instead enter a known Steam AppID and expected store title, then review and
confirm that binding with zero request. Confirmation switches the normal primary
action to one **Generate report** control. That action always invokes the existing
G10B path: it reacquires the exact-ID IGDB profile, cleans up the token, fetches the
fixed no-query Steam Store product page with `en-US` request language, validates
exact title parity, and attempts four fixed bounded recent English and Simplified-
Chinese review strata before the shared report stages. A valid current response
can therefore contain two, four, or six ordered Source Records; unavailable review
language pairs remain explicit coverage and never trigger a G9B fallback. An exact
same-AppID Steam age-check redirect is never followed. It instead preserves the
confirmed binding and any compatible prior result, then offers the existing G10B
browser handoff: **Prepare browser handoff** creates a volatile pairing,
**Open Steam page for manual verification** opens only the clean AppID URL, and the
extension's separate **Send current Steam page to GMI** action transfers a bounded
capsule after the user has completed every displayed provider step.
Configured selected-profile research-report OpenAI extracts only source-local
facts with exactly one declared-segment reference per draft and the exact current
per-fact-type owner-slot quotas, the second call selects primary fact IDs without
prose, and shared Python
constructs the current response. The shared presenter shows all twelve sections,
a non-scoring
five-state status summary, exact section/top-finding focus round trips, an
immediate focus-managed claim → fact → source inspector, and browser-local
Markdown/JSON downloads. Its Evidence view distinguishes IGDB and Steam Store
records and states that relationship resolution does not independently verify
source truth, credibility, freshness, or provider-wide factual accuracy. The
Steam-bound result remains bounded and non-representative, not competitor, market,
recent-announcement, representative-market, or general multi-source research.
G9B's limited two-source operation and G9B.2 continuation remain backend/API and
regression-compatible internal capabilities, not peer primary React actions.

A secondary **Advanced tools** action opens **Manual research**, **Custom
analysis**, **Saved analysis records**, and **Examples and technical demos**.
Manual research prepares analyst-supplied material only for Custom Analysis; it
does not refine the automatic profile report. Saved analysis records is not
automatic-report history. The checked-in synthetic automatic-report foundation
now appears only under **Automatic report technical demo**. Initial mount requests
health only; each example catalogue and Project Records remains lazy until its
own explicit leaf or tool is opened. No shell navigation writes URL, history, or
browser storage, and neither report path creates a Project Record or report
history.

Analysts may prepare competitor and feedback candidates, optionally save one
explicit same-origin browser draft, hand off only complete Approved for mapping
rows, and run the resulting fresh in-memory Files through the ordinary Custom
Analysis preview and analysis path. Mapping approval controls CSV inclusion only;
backend normalization still owns evidence creation. File-only handoff remains
valid.

After a successful Custom run, the same local workspace can save one new
metadata-only Project Record or explicitly include the current shortlist,
dispositions, analyst notes, generated item context, and only their referenced
normalized evidence. Project Records fetches that sensitive plaintext JSON only
after **Open saved decision** and renders it as historical, read-only context.
Within that already-open context, a component-local, process-memory-only find uses
trimmed case-insensitive substring matching to filter saved decision and referenced
evidence cards independently, reports card counts, and pairs a non-sticky four-
section index with deterministic heading and Back focus. Find, Clear, index, and
Back add zero requests and write no URL, history, or storage state; they do not
highlight, sort, rank, edit, rerun, or restore live triage. This is not general
Project Records search or run history, and it changes no API, storage, schema,
provider, analyzer, or evidence contract. Fresh files and a new successful Preview
remain mandatory for new analysis. Raw uploads, copied inputs, full local paths,
full report exports, and durable general run history are not retained. The
separate Manual Intake browser draft retains candidate fields, review states, and
analyst notes only after explicit page-session consent and is never reused for
decision continuity.

The runtime is offline-default. It normalizes supplied records into stable
evidence IDs, derives deterministic analysis signals, validates citations, and
returns inspectable Markdown and JSON through thin delivery layers over shared
Python services. Streamlit is the stable credential-free demo and reference
analysis surface; the React `Research a game` primary route plus its secondary
four-tool `Advanced tools` area is the broader current analyst workspace
and the primary product-evolution surface. CLI remains
the headless shared-service proof. FastAPI remains a local twenty-three-operation
delivery wrapper. The implementation stays a modular monolith rather than
introducing separate analysis logic or evidence semantics.

Phase 4 is complete at the v0.7 Analyst Intake and Continuity checkpoint.
Phase 5 now includes `Phase 5A-A1 — React Design System Foundation`, `Phase
5A-A2 — Bounded Competitor Batch Entry`, `Phase 5A-A3A — Manual Intake
Candidate Cards Migration`, the frontend-only `Phase 5A-A3B — Manual Intake
Workspace Chrome and Review Controls Migration`, `Phase 5A-A4 — Manual Intake
Selected Review Actions`, `Phase 5A-A5 — Manual Intake Bounded Candidate Find`,
`Phase 5C-C1 — Manual Intake Saved Browser Draft MVP`, and `Phase 5A-A7 — Manual
Intake Bounded Candidate File Import MVP`, completed, fast-forward merged, and
pushed on post-v0.7 current `main` at material implementation
`1ee3de4b5955a085e7612bd130a7d1c282266a02`. C1 remains exactly one explicit
browser-local draft; A7 adds no backend, API, Project Records reuse, evidence,
provider, analyzer, or report/export change. `Phase 5A-A8 — Manual Intake Bounded
Candidate Sorting` is complete, fast-forward merged, and pushed on current `main`
at material implementation
`b481774eacf3d2456753adbc718b08c97b4e94e3`. Validation results and limitations
are recorded in `PROJECT_HANDOFF.md`. A8 adds only independent bounded
process-memory sorting; the backend, API, Project Records reuse, schema, provider,
analyzer, evidence, report/export, storage, privacy, and retention boundaries
remain unchanged.

Phase 6A-A1 — Bounded Official Steam News Candidate Intake MVP is the implemented
experimental source-acquisition slice. Phase 6A-A1.2 hardens its existing response
compatibility without adding a user story or operation: safe upstream excerpts
are validated against an internal 2,048-scalar / 8,192-byte receive ceiling before
deterministic exact-prefix projection to the unchanged public 1,200-scalar /
4,800-byte limit. Valid foreign-AppID items are omitted, matching candidates keep
their original response ordinals, and one count-only `source_partial` warning
reports omissions and projection; all-mismatch and invalid matching responses
remain fail-closed. The request remains `count=5` and `maxlength=1200`, and Source
Candidates remain process-memory-only non-evidence. Schema `3c.3`, reports/exports,
providers, analyzers, C1, Project Records, D1, persistence, privacy, and retention
do not expand.

The first valid completed six-game product proxy closed as **Result B — Mixed /
Narrow Convenience Only** at moderate-high confidence: A1 completed 2 of 3 tasks,
reduced the frozen median search-actions-plus-context-switch metric by exactly
30%, and favored A1 in 2 of 3 matched candidate-creation pairs. This is
Codex-operated real-data product-proxy evidence, not human-user validation or a
claim that general research time fell by 30%; source relevance and provenance
strength remained inconsistent.

The current Steam News implementation is retained as-is as one optional bounded
official-source adapter. Expansion is held pending human validation, which has
not occurred. Manual Intake remains the fallback, correction, private-input, and
analyst-override path rather than the final primary happy path.

The earlier
[Phase 6B-B0](docs/game_name_first_product_north_star_autonomous_research_boundary_planning.md)
is retained as historical authority for guided-autonomy decomposition, review
checkpoints, original rationale, baseline, and time-scoped milestone boundaries.
Its bounded identity-source stop gate was completed by
[Phase 6B-B4](docs/igdb_identity_only_resolver_runtime_approval_planning.md),
and Phase 6C-C1 separately implemented that one bounded identity step. G0
supersedes B0 only as the future product north-star authority. Manual Intake is
still the current preparation path before Custom Analysis; its planned future
role is refinement, correction, private input, and analyst override after or
beside an automatic report, not an already-shipped redesign.

Manual Intake now owns one provider-neutral volatile identity workflow. One game-
name field and one explicit Search start Wikidata and configured IGDB
independently; each source reports its own status, and nonempty source groups
append in completion order without cross-provider merge, deduplication, ranking,
or automatic confirmation. Completion order records timing, not quality. The
manual entered-title action remains the zero-request credential-free terminal
fallback inside the secondary **Can't find the right game?** disclosure and opens
Advanced → Manual research. Preferred language, IGDB hints, and exact IGDB ID live inside
collapsed Advanced options; exact ID calls only the unchanged IGDB operation.

`POST /api/game-identities/resolve` remains the sole twelfth operation and keeps
its strict models, at-most-five rich candidate response, Model D token lifecycle,
one-active guard, uncertainty latch, cleanup-before-publish, and safe failures.
C1 remains experimental or optional rather than the primary happy-path authority;
missing `GMI_IGDB_CLIENT_ID` or `GMI_IGDB_CLIENT_SECRET` disables only that
optional operation. G3 changes only the resulting IGDB card presentation: first
release year comes from current `first_release_date`, the remaining disambiguation
fields come from the current public candidate response, and the native detail
disclosure makes zero requests or state writes. It adds no candidate-specific IGDB
link, filtering, cross-provider reconciliation, quality score, or automatic choice.
G7.1 later adds only the candidate provenance field `entity_url: string | null`
from the already-returned strict IGDB slug, the corresponding request-free record
link, and the current Manual-research-versus-report-selection action wording; the
G3 history and unchanged IGDB query/request count remain intact.

`POST /api/game-identities/wikidata/resolve` remains the sole thirteenth operation.
E5 replaces E3's rich full-claims initial discovery with exactly one fixed
`wbsearchentities` request (`limit=5`) and at most five lightweight CC0-attributed
candidates containing only QID, direct plain-text display title, optional plain-
text description, derived provenance, and explicit-confirmation state. There is
no `wbgetentities`, related-label stage, retry, pagination, claims inference,
official-site validation, or Steam AppID validation. The independent guard,
no-store response, strict bounds, and safe error/warning mappings remain.

React confirms only title, confirmation kind, and revision. Manual Intake owns
that identity separately from the optional research objective and adds a private
monotonic confirmation epoch plus one volatile whole-workspace association.
Objective edits make zero provider requests and never invalidate identity or a
current association. Candidate work and prior association context survive identity
changes. The first commit into an empty workspace associates with the identity
current at commit time; a nonempty Unbound or stale workspace never binds silently,
and even a same-title new confirmation requires explicit reassociation. Ordinary
title/objective-bearing handoff is available only for the exact current association;
`Continue file-only` explicitly sends the same approved Files with both fields
empty. Identity, objective, epoch, and association remain outside browser draft v1
and its dirty calculation. Association is an analyst-controlled page-session scope
decision, not verification or evidence. Custom still requires a fresh Review Inputs
action before Run. No QID, IGDB ID, confirmation classification, association, or
other provider metadata enters handoff, Custom requests, Project Records, D1,
accepted current-analysis evidence, current analysis/reports/exports, or the
decision brief. G4's separate automatic-report-only value contains only confirmed
IGDB ID/title/revision and never uses the association or handoff.

E3 historically shipped the rich fake-only Wikidata contract. The later E3.1
real-response diagnostic selected **Result C — No minimal hardening eligible**,
and E4 was a web-only, read-only decision input rather than a repository milestone.
The current E5 contract is documented in
[provider-neutral progressive identity search](docs/provider_neutral_progressive_identity_search_contract.md),
with the superseded E2/E3 details retained as
[historical authority](docs/wikidata_identity_fallback_feasibility_and_runtime_contract.md).
A bounded Hades acceptance cannot establish broad identity-search quality. Future
providers, reconciliation, and post-selection enrichment remain separately gated.
A1 remains the sole current-analysis Source Candidate acquisition method; G4's
one exact-ID IGDB profile remains the sole source in the one-source automatic
report, while G9B adds only the explicitly bound fixed Steam Store page as the
second source in its separate limited report. Schema `3c.3`,
mock default, OpenAI competitor-summary-only scope, deterministic analyzers, and
normalized current-run `cmp-*` / `fb-*` accepted evidence remain unchanged.
Synthetic fixtures verify deterministic contracts. The completed
[Phase 6D-D1 real-data checkpoint](docs/igdb_real_data_product_checkpoint_result.md)
then ended in **Valid Fail — quality thresholds failed**: C1 remains implemented,
but current evidence does not support it as the primary game-name-first happy
path. It remains an experimental or optional bounded helper. Exact IGDB ID, known
Steam AppID, explicit manual selection, and Manual Intake remain user-controlled
fallback and analyst-override paths. Remediation and rerun are separately gated.
Phase 6C-C1.4 hardens two diagnosed nested-response compatibility shapes:
bounded release-date receive/projection separation and optional localization-name
handling. This does not reverse D1's Valid Fail or restore C1 as the primary happy
path. Phase 6E-E2 supplied a web-only Conditional Go input, E3 historically
implemented its explicit Wikidata alternative, and E5 separately migrated only
initial discovery and React presentation. There is no automatic fallback, source
acquisition, or broad accepted live quality conclusion.

Phase 6D-D1.7 implements the bounded released-status contract selected by D1.6.
The backend accepts only the exact case-sensitive game-level statuses `Released`,
`Alpha`, `Beta`, `Early Access`, `Offline`, `Cancelled`, `Rumored`, and `Delisted`.
When game-level status is absent or JSON `null`, it may infer only `released` from
an exact dated `Full Release` row at or before one UTC instant frozen by the
identity service for the whole resolve operation. All received release rows are
strictly validated for that decision even though the unchanged public projection
still exposes at most twelve. The adapter remains deterministic and has no wall-
clock access. Backend ranking and React local reranking no longer use status;
there is no ranking expansion or unrelated ordering redesign, and the sole
ordering effect is removal of the forbidden status-derived sort-key component.

This hardening adds no endpoint, query, field, schema, provider, persistence,
evidence, analysis, report, export, or UI capability. Phase 6D-D1.8 later closed
only its bounded synthetic/fake technical contract as **Pass — Released-status
synthetic contract accepted**; that result does not establish real IGDB status
completeness. A later separately approved [Phase 6D-D1.9 v1 real-provider status
attempt](docs/igdb_released_status_checkpoint_closure_and_real_provider_protocol.md)
occurred but remains **Invalid — protocol or evidence integrity breach** because
the frozen result omitted the required protocol identity and protocol SHA-256
authority. Its observations are not an accepted checkpoint or provider-quality
result. Phase 6D-D1.9.3 formalized a separate [artifact-governed fresh-attempt
v2 protocol](docs/igdb_released_status_fresh_attempt_v2_protocol.md), D1.9.4
through D1.9.7 closed its bounded contract gaps, and D1.9.8 preceded one separately
approved D1.9.9 execution. That bounded v2 attempt occurred, but D1.9.10 rejected
its self-reported Hold and closed it as **Invalid — protocol or evidence integrity
breach** because the pre-live historical product-family exclusion failed. Its
frozen inventory and result remain immutable invalid-attempt artifacts, and its
observations are invalid-attempt-only; none establishes an accepted real-provider
quality or completeness conclusion. Diagnostic eligibility is not established,
and no continuation, replacement attempt, rerun, remediation, or further provider
work is approved. D1 remains **Valid Fail — quality thresholds failed**, C1
remains an experimental or optional bounded helper rather than the primary game-
name-first happy path, and all runtime boundaries remain unchanged.

There is no identity persistence, catalogue, index, cache, background job,
generic connector framework, backend provider aggregation, cross-provider
reconciliation, automatic provider fallback, or automatic Steam fallback. The
current multi-source behavior is bounded React fan-out over two existing routes.

## Current capabilities

### Delivery surfaces

**Streamlit** is the stable credential-free demo and reference analysis surface.
It supports the Hades bundled sample, the Trails in the Sky 1st Chapter
checked-in example pack, and bounded Custom uploads. Preserve it through any
separately approved Phase 5A/5B work, freeze feature expansion by default, and
re-evaluate it at the next major product checkpoint. This is neither a removal
decision nor a permanent-retention promise.

Custom mode provides starter templates, title and optional project context,
competitor CSV plus player-feedback TXT/CSV uploads,
display-safe preview facts, completed-result views, and current-response
Markdown/JSON downloads.

Streamlit also has an optional local records panel for completed Custom runs.
Records are written only under an explicit storage root and contain
metadata-only project/run details, reference-only input metadata, and compact
display-safe input review metadata when available. A selected record can restore
display-safe title/context fields, but Streamlit still requires fresh competitor
and feedback uploads before rerun and routes the new run through the ordinary
custom analysis service.

**CLI** provides non-interactive access to the same boundaries:

- `examples list` discovers the checked-in packs;
- `examples run <id>` runs Hades or Trails through the shared example
  registry;
- `sample` and `custom` remain available for explicit analysis runs;
- `custom-preview` returns display-safe input recognition facts without
  analysis, provider execution, report files, or persistence;
- `research-report list` lists the synthetic G1 foundation with zero provider
  calls or writes;
- `research-report run synthetic-foundation` produces one isolated current-run
  `automatic_research_report_v1` Markdown/JSON pair without history;
- opt-in completed-run persistence requires both `--save-project` and an
  explicit `--project-storage-root`;
- `projects list`, `projects show`, and `projects delete` manage only
  metadata records under that root.

CLI project load/rerun is not implemented. Saved metadata never becomes
accepted evidence or automatic analysis input.

**Local FastAPI** is a delivery wrapper, not a separate backend analysis
platform. It exposes exactly twenty-three current backend operations:

```text
GET /api/health
GET /api/examples
POST /api/examples/{example_id}/run
GET /api/research-report-examples
POST /api/research-report-examples/{example_id}/run
POST /api/research-reports/igdb-game-profile
POST /api/research-reports/wikidata-game-profile
POST /api/research-reports/igdb-wikidata-game-profile
POST /api/research-reports/igdb-steam-store-profile
POST /api/research-reports/igdb-steam-store-profile/user-page
POST /api/research-reports/igdb-steam-store-player-feedback
POST /api/research-reports/igdb-steam-store-player-feedback/user-page
POST /api/custom/preview
POST /api/custom/run
POST /api/source-candidates/steam-news/fetch
POST /api/game-identities/resolve
POST /api/game-identities/wikidata/resolve
POST /api/game-identities/matches/resolve
POST /api/projects
GET /api/projects
GET /api/projects/{project_id}
GET /api/projects/{project_id}/runs/{run_id}/decision-context
DELETE /api/projects/{project_id}
```

The wrapper reuses the example registry, custom preview/ingestion helpers,
shared analysis service, `ProjectPersistenceService`, and the shared G1 automatic-
report core. Responses use the existing safe `data` / `warnings` / `errors`
envelope. The two G2 operations expose only registry-owned example metadata and an
explicitly requested, size-bounded current response. G4's sole sixteenth operation
accepts only exact IGDB ID, selected title, and selection revision; it reacquires
one strictly allowlisted IGDB game profile and uses the OpenAI-only two-stage
research-report path after token cleanup. G9B's sole seventeenth operation accepts
only the exact five-field IGDB/Steam/composite-revision request, performs IGDB
acquisition and cleanup before one fixed bounded Steam Store page GET, requires
expected-title parity and at least one publishable Steam fact, and then invokes the
same report core exactly once. G9B.2's sole eighteenth operation is the same no-
query user-page path for strict `begin`, `submit`, and `cancel` JSON stages. Only
its paired `submit` accepts one bounded final product-page URL and parser capsule.
G10B's sole nineteenth operation adds an explicit, direct IGDB + Steam Store +
bilingual Steam Reviews run. Its sole twentieth operation is a separate player-
feedback browser-continuation route that reuses the unchanged G9B.2 capsule
boundary only for the eligible Store page. Each G10B run makes four fixed,
non-paginated Steam User Reviews requests in ordered English/Simplified-Chinese
positive/negative strata, requires pair-level atomicity, and exposes only bounded
aggregate paraphrases plus count-only coverage. The remaining report operations
accept no packet path, browser URL, upload, source text, or request provider
configuration. G11A's aggregate match resolve is the sole twenty-first operation.
G11B's sole twenty-second operation accepts exactly one selected Wikidata QID and
five selection/language fields, reacquires one fixed `wbgetentities` entity,
projects only its allowlisted structured profile plus description, and invokes the
same report core once after OpenAI preflight. All eight report operations return
no-store envelopes, and every report-producing success remains under the existing
1 MiB successful-envelope cap. The Steam News operation accepts 1–5 known AppIDs and calls only the fixed public `ISteamNews/GetNewsForApp/v2/` method with bounded
transport and fixed query limits. It validates each AppID response fail-closed and
returns only volatile non-evidence Source Candidates with `Cache-Control:
no-store`. The IGDB identity operation is also no-store and uses strict bounded
request/response contracts, Model D cleanup-before-publish, one active lookup per process, and no
retry or persistence. The credential-free Wikidata identity operation is no-store
and bounded to one fixed `wbsearchentities` call per explicit local resolve. React
invokes both routes only after one explicit name Search; neither route invokes or
falls back to the other. Project operations are
disabled unless the backend starts with an explicit `GMI_PROJECT_STORAGE_ROOT`;
the browser neither selects nor receives that root. The decision-context read is
explicit, run-scoped, read-only, and returned with `Cache-Control: no-store`.

C10A/C10A.1 multipart fields, bounded upload handling, and valid Example/Custom
success contracts remain unchanged. `POST /api/projects` remains metadata-only
when its optional continuity object is absent; when present, the backend projects
the validated schema `3c.3` export and current triage into one atomic private
manifest/run/snapshot/decision bundle. There is no history list, edit, resave,
replay, comparison, raw-input retention, full report snapshot, auth, deployment
behavior, or production API guarantee.

**React** is the current `Research a game` primary route with one secondary
`Advanced tools` area, and the primary product-evolution surface for future
separately approved work. The primary route is the default. React-first
capabilities do not require Streamlit parity unless a shared analysis contract or
accuracy issue requires it, Streamlit is the target surface, or the user approves
a parity slice. The current React workspace supports:

- a shared MUI v9 theme, semantic tokens, and external CSS Modules for the app
  primary/Advanced shell navigation, status chips, cards, buttons, safe envelope
  messages, overwrite dialog, and the representative required Title field;
- compact local backend health that remains independent from both catalogue and
  run lifecycles;
- a selected-game one-source profile panel on the primary route, bound only to
  explicit IGDB confirmation, with no automatic run; one explicit exact-ID source/
  report request; a shared strict current-result owner whose checked-in synthetic
  catalogue is isolated under the Advanced technical-demo leaf; five-state status,
  exact twelve-section and top-finding focus navigation, immediate
  focus-managed claim → fact → source inspection, and exact browser-local
  Markdown/JSON downloads without persistence or history;
- a checked-in Examples catalogue loaded once on first explicit entry, with
  preserved Hades/Trails runs and ordinary mode-round-trip continuity;
- fresh-file Custom preview/run with current successful preview gating;
- a progressively disclosed Manual Intake workbench: manual research tools expose
  the retained candidate forms and bounded competitor CSV / feedback TXT-or-CSV
  imports; mapping review exposes unchanged labels, readiness guidance, find,
  filters, independent sorts, density, selection, and ID-keyed review actions; and
  draft recovery exposes the same-origin Save, Restore, Replace, and Clear lifecycle;
- the always-visible, top-level Manual Intake provider-neutral identity workflow,
  where one game name and one explicit **Search games** action start independent
  Wikidata and configured IGDB requests, nonempty provider groups append in
  completion order, and each source reports its own state without cross-provider
  merge, deduplication, ranking, or fallback; Advanced options hold preferred
  language, IGDB hints, and exact-ID-only lookup, while a zero-request manual
  fallback remains in its secondary disclosure and opens Manual research;
  Wikidata candidate actions also open Manual research, while only an explicit
  IGDB candidate action creates the current report selection. Confirmed identity
  and optional research objective are independent volatile state, and every identity path still requires
  explicit local confirmation;
- an explicit Steam News Source Candidate panel for 1–5 known AppIDs, with
  plain-text review, Candidate/Deferred/Excluded states, explicit source-link
  opening/copying, and metadata-only competitor Candidate draft creation;
- independent competitor and feedback display sorting by Original order, Review
  state, Mapping readiness, or Primary label A–Z, with original card numbers and
  generated File order unchanged;
- aggregate handoff blockers that identify incomplete approved candidates by a
  stable-ID-backed current card number and exact missing fields, then open the
  current first missing field through a native local action;
- explicit 7/8-column tab-separated competitor batch entry with no header,
  semicolon-split multi-value fields, atomic validation, a 25-record limit, and
  unapproved Candidate defaults;
- explicit two-field tab-separated feedback batch entry with its unchanged
  atomic validation, 50-record limit, and unapproved Candidate defaults;
- deterministic approved-only in-memory `competitors.csv` and
  `player_feedback.csv` handoff into a reset Custom draft;
- shared completed-result Review, Markdown, JSON, Trace, Audit, and Sources tabs,
  with Review as the success default for Examples and Custom Analysis;
- a fail-closed structured Review over the consumed public JSON schema `3c.3`
  subset, with raw views and current-response-only downloads kept available;
- a non-sticky, component-local six-section Review index with deterministic
  heading focus and matching Back controls that preserve an open inspector
  without URL, history, or saved navigation state;
- semantic evidence-ID controls open one inline detail inspector from current-run
  `normalized_inputs` evidence only, with no network request or claim of
  validation, credibility, ranking, or freshness;
- a current-response-only **Analyst shortlist** explicitly selects opportunities,
  risks, and recommendation candidates for analyst follow-up, then records one of
  four analyst-owned dispositions and an optional note capped at 500 UTF-16 code
  units (matching JavaScript string length), with assessed/not-assessed counts
  and atomic discard controls; each selected item can move focus to its exact
  family/index source heading and return to the matching shortlist action without
  changing triage, evidence detail, raw views, downloads, or navigation state;
- an explicit **Download analyst decision brief** action that revalidates and
  deep-captures the current response plus live triage only after a per-download
  privacy disclosure, then produces fixed `decision_brief_v1` Markdown with the
  canonical decisions and unique referenced evidence; it makes no request,
  persists nothing, and leaves existing report Markdown/JSON unchanged;
- an explicit completed-run save that defaults to metadata-only and can opt into
  one immutable snapshot-scoped decision projection without moving live triage
  ownership out of `CompletedResultPanel`;
- Project Records refresh, empty/root-error states, display-safe list/show, and a
  per-run non-sensitive continuity availability flag;
- an explicit **Open saved decision** request and separate historical read-only
  renderer for shortlisted item context, decisions, notes, and referenced evidence;
- bounded local find with independent matching-card counts plus a four-section
  historical index and matching Back focus, all process-memory-only and request-free;
- display-safe context, reference labels, run metadata, and C5 review metadata;
- an explicit saved-context handoff into a new editable Custom draft that never
  injects historical decisions into live triage;
- accessible overwrite confirmation plus complete file/preview/result reset;
- explicit confirmed tombstone deletion of the storage-owned project directory;
- safe warnings/errors plus cancellation and race-safe state handling.

Phase 5A-A1 is a foundation, not a full redesign. Phase 5A-A2 uses its shared
MUI panels, inputs, buttons, and alerts for symmetric competitor/feedback batch
entry. Phase 5A-A3A migrates the candidate cards, and Phase 5A-A3B migrates the
Manual Intake workspace chrome, filters, density controls, readiness summary, and
review/handoff controls. Phase 5A-A4 keeps that ownership in the workspace while
adding controlled card checkboxes, a selected-action panel, fail-closed Approved
validation, and explicit cancel/confirm focus recovery. Repository-authored
visuals remain in external CSS Modules. Phase 5B-B1 adds the shared structured
Review surface with strict consumed-subset parsing and safe fallback. Phase
5B-B2 makes its evidence IDs semantic controls and resolves inline detail only
from normalized current-run evidence, failing closed per unresolved ID. Phase
5B-B3 adds stateless section-index and Back focus continuity. Phase 5B-B4 adds
an analyst-owned shortlist whose controlled state belongs to the completed-result
presenter. Phase 5B-B6 extends that same atomic owner with exact current-response
dispositions and optional notes only for shortlisted items: state survives raw-tab
and ordinary mode round trips for the same response and clears on response
replacement, reset, confirmed handoff, unavailable Review, or presenter
destruction. Phase 5B-B7 adds native shortlist-to-source and source-to-shortlist
focus continuity using the same authoritative family/index keys; the local action
status, scroll, and focus path add no navigation persistence or business state.
Remaining Custom, Project Records, and raw result-view presentation stays in its
existing scoped external CSS. These slices add no endpoint, schema,
storage, provider, analyzer, evidence, persistence, or report/export-contract
change.

Phase 5C-C1 adds one versioned `localStorage` value at
`gmi.manual-intake-draft`, capped at 524,288 UTF-8 bytes. Discovery never
restores automatically. Save, Restore, Replace, and Clear are explicit;
Save/Replace require page-session retention consent that discloses raw candidate
fields and analyst notes. Draft actions make zero network requests, and browser
storage may be unavailable or cleared.

Phase 5A-A5 adds a React Manual Intake local find over competitor name/source
metadata and player-feedback source metadata/feedback text. Its trimmed,
case-insensitive substring match is combined with the review-state filter using
AND semantics and derives visible cards only; original arrays, IDs, numbering,
order, decisions, readiness, blockers, and approved-only handoff remain
authoritative. The raw query stays in process memory, makes no request, is
excluded from the C1 draft and dirty calculation, survives mode switches and
Save/Replace/handoff, and clears on successful Restore or Reset. Phase 5A-A9
also clears it only when an activated aggregate handoff blocker is hidden by the
current find; a visible target preserves it.

Phase 5A-A8 adds two independent process-memory sort controls after the existing
filter and local-find derivation. Original order, Review state, Mapping readiness,
and Primary label A–Z change display order only through stable copied rows;
authoritative arrays, card numbers, draft and dirty state, blockers, generated
File order, network behavior, evidence, and backend contracts remain unchanged.
Both controls clear to Original order on successful Restore or Reset.

Phase 5A-A9 turns only aggregate handoff blockers into native local navigation
actions. Activation re-resolves the stable candidate ID against current arrays,
reuses the existing missing-field helpers and original-array number, switches to
Approved with blockers only when the filter hides the target, clears find only
when find hides it, clears visible selection once if that view changes, expands
only the target, and focuses the exact first missing control. Sort modes and all
candidate/review data remain unchanged. Missing identity, wrong family, changed
review state, completeness, or unavailable field target fails closed without a
partial view change. The action is process-memory-only and adds no storage,
network, URL, history, evidence, backend, schema, or handoff-order behavior.

The C1 value is not app-encrypted, synced, or automatically expired and remains
separate from Project Records.

React Custom uses fresh multipart uploads. A successful preview is valid only
for the current title, context, and exact File references; editing any of those
inputs makes the prior preview stale and requires preview again before run.
Manual Intake handoff always transfers fresh approved-only Files. It may copy only
a confirmed title and the current research objective into Custom title and business
question when the whole candidate workspace is associated with that exact current
confirmation epoch. Without confirmed identity it remains file-only with no new
ceremony. With current identity but Unbound/stale mappings, ordinary title-bearing
handoff is blocked until explicit association; the separate explicit file-only
action leaves both fields empty and uses the same overwrite path. Either path
clears prior Custom preview/result/download/save state and requires a new explicit
Review Inputs action; copied values remain user-supplied scope rather than evidence
or external verification. The separate saved-context
handoff copies only title, target market, platforms, genre, audience, and business
question. It clears both File controls and all prior preview/result/download
state, then requires fresh files and a new successful current preview. Historical
saved review facts stay display-only.

React generally does not read externally selected File contents. The sole
exception is an explicit, bounded, Manual Intake-only local candidate import
action used to create non-evidence Candidate rows. Custom Analysis continues not
to read File contents. Selection alone does not read; the explicit Import action
uses `File.arrayBuffer()` locally, appends atomically, and makes zero backend
requests. Manual Intake does not fetch arbitrary URLs; its sole external source-
acquisition fetch is the explicit A1 fixed public Steam News API operation. The
separate C1 identity action uses only its fixed backend Twitch/IGDB path and never
creates a Source Candidate. Source URLs are never
followed automatically. Draft actions remain network-free.
Its one shared presentation filter shows All, Candidate, Approved
for mapping, Approved with blockers, Deferred, or Excluded rows across both
candidate types with combined counts. Approved with blockers is derived only from
incomplete Approved for mapping rows; it is not a fifth review state or a score.
Filtering preserves original candidate numbers and does not change full-workbench
readiness or approved-only handoff behavior. Per-card Collapse/Expand buttons
expose compact label, original number, review state, and readiness summaries.
Separate section actions affect only cards visible under the current filter.
Filter, density/collapse, selection, target, dialog, batch-entry, and handoff state
remain process-memory-only. Candidate arrays, all candidate fields, review states,
notes, safe next-ID sequences, and draft metadata enter the one browser draft only
through explicit Save or Replace. Restore is explicit and never runs on discovery.
The selected-action panel applies one explicit target state only after confirmation.
Approved for mapping fails closed for the whole selection and lists every blocked
candidate by type, original card number, and the existing exact missing-field
labels. Those selected-review blockers remain non-interactive; A9 navigation is
limited to the aggregate handoff blocker list. Draft content remains planning
data, not evidence or analysis input.
Mapping approval controls generated-CSV inclusion only; it is not evidence
acceptance. C14/C15/C16 change no field requirement or C13 batch behavior. The
backend still owns ingestion, normalization, evidence creation, provider
execution, citation validation, analysis, and output assembly.

After a successful Custom run, React can save only title/context, display-safe
input labels, input-review facts, and safe run metadata as one new record. It
cannot recover saved files or outputs, run automatically from saved metadata,
or expose the configured storage root. No raw inputs or generated Markdown/JSON
snapshots are retained.

### Shared analysis and outputs

All delivery surfaces converge on the same application boundaries:

1. load checked-in or bounded manually supplied inputs;
2. validate title, context, and file constraints;
3. normalize competitor and feedback records;
4. assign stable accepted `cmp-*` and `fb-*` evidence IDs;
5. derive the competitor comparison matrix;
6. generate the competitor summary through the selected provider;
7. derive deterministic player themes, opportunities/risks, recommendation
   candidates, and executive snapshot;
8. validate citations before rendering or export;
9. derive `evidence_audit` and `source_register`;
10. render Markdown and serialize public JSON schema `3c.3`.

The result includes supplied project context, scope and limitations, an
executive snapshot, competitor matrix, cited competitor summary, player-feedback
themes, opportunities/risks, recommendation candidates, evidence audit, source
register, normalized evidence, safe analysis trace, and Markdown/JSON output.
The deterministic analyzers can return no supported item when the bounded input
does not satisfy a rule; the system does not fabricate a result to fill a
section.

Analysis-report downloads remain current-response-only Markdown/JSON downloads.
React additionally offers the separate fixed `decision_brief_v1` Markdown handoff
only after live shortlist/triage validation and per-download disclosure. It embeds
only shortlisted decisions and their unique referenced normalized evidence, makes
zero requests, and is not retained by the application. Streamlit, CLI, FastAPI,
and React do not retain full generated report snapshots. Optional D1 continuity
stores only shortlisted generated item context and its referenced normalized
evidence in a private projection; it never changes public exports or becomes
analysis input.

## Trust and evidence model

The trust model starts with accepted normalized evidence. Competitor records
receive stable `cmp-*` IDs and feedback records receive stable `fb-*` IDs.
Provider claims, matrix rows, player themes, opportunity/risk findings,
recommendation candidates, and executive snapshot items must cite IDs that
resolve in the current normalized evidence set. Unknown citations fail at the
application-service boundary before report rendering or JSON export.

User-supplied title and project context scope the analysis but are not observed
market evidence. Preview and saved-record review facts are also display-only:
they can show recognized file kinds, counts, columns, metadata presence,
source-label coverage, or supplied context, but they are not accepted evidence
and are not analysis input.

The public contract keeps several related concepts distinct:

- `analysis_trace` is safe reproducibility metadata for provider/model,
  prompt, analyzer versions, and timestamp; it is not evidence;
- `executive_snapshot` is deterministic analysis/inference derived from
  already validated outputs and citations;
- `evidence_audit` is citation coverage over generated outputs, not source,
  input, validation, acceptance, or readiness scoring;
- `source_register` groups supplied source metadata attached to accepted
  normalized evidence; it is not evidence by itself, credibility scoring,
  ranking, URL validation, or freshness assessment;
- Manual Intake candidates, analyst notes, and mapping review states remain
  planning facts outside the evidence and export contracts even when explicitly
  saved in the one browser-local draft; approval for mapping is not evidence
  acceptance, and only backend normalization creates `cmp-*` or `fb-*` evidence.

Mock is the default provider. It is deterministic, requires no credentials, and
makes no network call. Optional OpenAI must be explicitly configured and is
limited to competitor-summary generation over bounded normalized competitor
records. Player themes, opportunities/risks, recommendation candidates, and the
executive snapshot remain deterministic and provider-independent.

The JSON and Markdown contract remains schema `3c.3`. The runtime does not
export API keys, tokens, `.env` contents, raw provider responses, complete
private inputs, stack traces, or secret-bearing fields.

## Quick demo

For the shortest credential-free evidence proof, run the Hades sample in
Streamlit default mock mode and inspect one cited result through its `cmp-*` or
`fb-*` evidence record, limitations, and current-response Markdown/JSON output.

![Streamlit credential-free reference demo](docs/assets/streamlit-demo.png)

For a five-to-eight-minute review of the current React analyst workflow, follow
the [portfolio demo walkthrough](docs/demo_walkthrough.md). It starts with the
continuous `Research a game` path and one-source profile report, then makes
the retained intake, Custom Analysis, saved-analysis, checked-in examples, and
synthetic automatic-report proof explicitly secondary under Advanced tools.

![Current Structured Review and analyst decision workflow evidence](docs/assets/current/react-structured-review-decision-workflow.png)

This current-main image is focused evidence for the Structured Review and
analyst decision workflow. It is not a complete view of the current primary/
Advanced workspace; the shell, one-source profile report, and active Custom
Analysis workflows are verified separately in the live walkthrough.

The fixed v0.7 image remains historical Release evidence for the Manual Intake
workspace captured at that tag.

![Historical v0.7 Manual Intake workspace](docs/assets/releases/v0.7/react-manual-intake-workspace.png)

The earlier image remains the historical v0.6-era Local Analysis Workspace
checkpoint rather than a picture of the current workflow.

![Historical v0.6 React workspace](docs/assets/react-workspace.png)

Historical phase chronology lives in
[docs/history/milestone_history.md](docs/history/milestone_history.md), not in
this public overview.

## Run locally

Requires Python 3.12 or 3.13.

### Python and Streamlit

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
python -m streamlit run src/game_market_intel/ui/streamlit_app.py
```

### Local FastAPI and React

Start the local-only FastAPI delivery wrapper:

```powershell
python -m uvicorn game_market_intel.api.app:app --reload
```

To enable Project Records, set `GMI_PROJECT_STORAGE_ROOT` to an explicit local
directory in the backend process before startup. Blank or unset keeps only the
three project operations disabled; the root is never supplied by or returned
to the browser.

In a second terminal, start the React `Research a game` workspace with its
secondary Advanced tools area.
Vite serves `http://127.0.0.1:5173` and proxies `/api` to
`http://127.0.0.1:8000` by default. `VITE_GMI_BACKEND_ORIGIN` can select a
different development origin; `VITE_GMI_API_BASE` can configure an explicit
API base for a built frontend.

The G11A proof is available only at **Advanced tools → Examples and technical
demos → Game match technical preview**. Opening it performs no identity or
catalogue request. An explicit **Resolve game matches** sends one no-store
`POST /api/game-identities/matches/resolve`, after which every original provider
record remains inspectable and a selectable match can create only volatile
preview-local scope. It never continues to or generates a report.

First-time setup:

```powershell
cd frontend
npm install
```

Normal development:

```powershell
npm run dev
```

Verification uses Vitest 4.1.10. The canonical Windows full suite uses Vitest's
default parallel execution with no repository-configured worker cap. This is a
testing/tooling contract, not product runtime behavior:

```powershell
npm run typecheck
npm test -- --run
npm run build
```

### Chrome/Edge WebExtension handoff

The unpacked local extension is optional and serves only the exact G9B.2 age-gate
continuation. Keep Vite on `http://127.0.0.1:5173`, then build the extension:

```powershell
cd webextension
npm install
npm run typecheck
npm test -- --run
npm run build
npm run build:test
```

In Chrome or Microsoft Edge, enable developer mode and load
`webextension/dist/chromium` as an unpacked extension. Version `0.1.0` requests
only `activeTab` and `scripting`; exact `http://127.0.0.1:5173/*` access is an
optional host permission requested from the **Send current Steam page to GMI**
click. It has no Steam host permission, persistent content script, Cookie,
history, storage, request-observation, or broad tab permission. The
`chromium-test` build is an offline acceptance harness only and must not be used
as the production package.

The user must complete every displayed Steam challenge manually in a normal
browser. Do not provide credentials or Cookies to GMI. Account- or payment-linked
age assurance is unsupported, raw capsules are request-scoped and not retained,
and manual HTML upload is not implemented.

### CLI

The CLI is a thin delivery layer over the same examples, preview, ingestion,
analysis, and export boundaries:

```powershell
python -m game_market_intel.cli examples list
python -m game_market_intel.cli examples run hades --markdown-out hades-report.md --json-out hades-report.json
python -m game_market_intel.cli examples run trails-first-chapter --markdown-out trails-report.md --json-out trails-report.json
python -m game_market_intel.cli sample --markdown-out sample-report.md --json-out sample-report.json
python -m game_market_intel.cli custom-preview --title "Custom Hades" --competitors data\sample\competitors.csv --feedback data\sample\player_feedback.txt
python -m game_market_intel.cli custom --title "Custom Hades" --competitors data\sample\competitors.csv --feedback data\sample\player_feedback.txt --markdown-out custom-report.md --json-out custom-report.json
python -m game_market_intel.cli research-report list
python -m game_market_intel.cli research-report run synthetic-foundation --markdown-out automatic-report.md --json-out automatic-report.json
```

Optional CLI persistence is explicit-root and metadata-only. A completed
`custom` run is saved only when both `--save-project` and
`--project-storage-root <path>` are supplied; `projects list`,
`projects show`, and `projects delete` operate on that same root. CLI
load/rerun is not implemented.

## Custom input contract

Custom analysis requires a title, competitor CSV, and player-feedback TXT or
CSV. Optional context fields are target market, platforms, genre, audience, and
business question. Each upload is limited to 1 MiB and each optional context
field to 500 characters.

Streamlit provides format-only starter templates:

- `data/templates/competitors_template.csv`
- `data/templates/player_feedback_template.txt`
- `data/templates/player_feedback_template.csv`

The competitor CSV requires:

```text
name,genre,platforms,positioning,differentiators,source_label,source_url
```

It may include optional `source_type` metadata:

```text
name,genre,platforms,positioning,differentiators,source_label,source_url,source_type
```

Use semicolons within multi-value `platforms` and `differentiators` cells.
Competitor `source_label`, `source_url`, and optional `source_type` remain
supplied metadata until the accepted row is normalized into `cmp-*` evidence.
A URL is not fetched or validated, and source metadata is not credibility
scoring.

Feedback TXT uses one record per non-empty line:

```text
<source label><TAB><feedback>
```

Feedback CSV requires `source_label` and `feedback`, with optional
`source_url` and `source_type`:

```text
source_label,source_url,source_type,feedback
```

Accepted feedback rows are normalized into `fb-*` evidence. Optional source
metadata is preserved for the source register without becoming a separate
evidence ID, evidence-audit row, source score, or observed fact.

When optional project context is omitted, the current typed input boundary uses
the explicit value `Not supplied by custom upload`. The report renders context
as user-supplied scope rather than observed market evidence. Valid feedback that
does not match the fixed deterministic English rules returns an actionable
no-theme result instead of an invented theme.

### Preview and run behavior

Streamlit and CLI preview use the same custom input recognition boundary. React
Custom sends fresh multipart uploads to the local-only FastAPI delivery wrapper
for preview and run. Preview does not call a provider, run analysis, save a
record, or assemble report/export output.

Current successful preview gating is mandatory in React. The reviewed request
snapshot covers title, optional context, and the exact selected File references.
Editing title, context, competitor file, or feedback file makes the previous
preview stale. Run becomes available only after the updated request previews
successfully.

Manual Intake retains its explicit 7/8-column competitor and first-tab feedback
batch parsers. It also exposes two independent explicit file imports: competitor
`.csv` and feedback `.txt` / `.csv`, each limited to 1 MiB with strict UTF-8,
approved CSV/TXT structure, and 25/50 nonblank records. File selection alone does
not read or mutate. Import reads locally only after its action, validates the
whole File atomically, preserves order and duplicates, allocates fresh IDs at
commit, and appends expanded, unselected Candidate rows. It makes zero backend
requests and retains no File, filename, path, raw snapshot, or import history.
Only an explicit browser-draft Save/Replace may later retain the resulting mapped
candidate fields. Arbitrary non-empty Source URL text is copied but never fetched
or validated. Custom Analysis continues not to read File contents.
Approved-only generated Files then follow the same explicit fresh
Preview-before-Run path. The backend performs bounded request-local reads, owns
ingestion and analysis, and closes known uploads on endpoint-executed paths under
the existing C10A/C10A.1 contract.

Display-safe preview facts may describe:

- recognized competitor and feedback input kinds;
- record counts;
- required competitor columns present or missing;
- optional source metadata presence;
- source-label coverage counts;
- supplied and missing project context fields.

These facts are not upload diagnostics, validation scores, acceptance scores,
dataset readiness scores, source scoring, accepted evidence, analysis input,
source-candidate review, persistence, or retention. They never replace the real
ingestion and citation-validation path used by analysis.

Optional local records remain separate from preview and analysis. Streamlit and
CLI may store completed-run metadata only under an explicit root. The backend
supports the compatible metadata-only create plus an optional React D1 capture
that atomically publishes private snapshot/decision sidecars. List responses
remain non-sensitive; ordinary project detail adds only
`decision_continuity_available`; complete private context is returned only by
the explicit run-scoped read. React may create one new record only from a
successful completed Custom run or copy a guarded record's safe title/context
into a new draft. Saved review or decision data never satisfies validation or
preview gating and is never appended to multipart analysis requests.

Decision sidecars are plaintext JSON with no application-layer encryption. They
may contain sensitive analyst judgment, generated item text, referenced
normalized evidence, feedback text, and source URLs; retention lasts until
explicit project or internal run deletion, with no automatic TTL or secure-erase
guarantee, and backups or cloud-synced folders remain outside application
control. No surface copies raw input files, retains full local paths, or stores
full generated Markdown/JSON reports. New analysis still requires fresh uploads;
CLI does not provide saved-record rerun.

## Provider and output boundaries

| Mode | Default | Credentials | Network | Purpose |
| --- | --- | --- | --- | --- |
| Analysis mock | Yes | None | None | Deterministic current analysis and offline tests |
| Analysis OpenAI | No | API key and `OPENAI_MODEL` | Provider call only | Competitor-summary generation |
| Research-report fixture | Yes | None | None | Checked-in G1 extraction/synthesis proof |
| Research-report OpenAI | No | API key and explicit research-report model | Two provider calls maximum | Checked-in-packet or selected-profile fact extraction plus primary-fact selection only |

No configuration is required for mock mode. To enable OpenAI manually, copy the
example environment file and set local values:

```powershell
Copy-Item .env.example .env
```

```dotenv
GMI_PROVIDER=openai
OPENAI_API_KEY=
OPENAI_MODEL=

# Independent optional automatic-report stages; mock remains the default.
GMI_RESEARCH_REPORT_PROVIDER=mock
GMI_RESEARCH_REPORT_OPENAI_MODEL=
```

The optional identity-only operation is independent of the analysis provider.
It is unconfigured unless both backend-only placeholders are supplied locally:

```dotenv
GMI_IGDB_CLIENT_ID=
GMI_IGDB_CLIENT_SECRET=
```

Blank or missing identity values disable only `POST /api/game-identities/resolve`;
backend startup, mock/OpenAI analysis, Examples, Custom, Steam News, and Project
Records remain available under their existing contracts.

Never commit `.env` or expose credentials in screenshots, logs, reports, or
exports. OpenAI mode must be explicitly selected. Missing configuration or a
provider failure returns an actionable error and never silently falls back to
mock.

The adapter receives only bounded normalized competitor records and uses the
versioned competitor-summary prompt. Imported text is delimited and treated as
untrusted data. Structured provider output is validated before it crosses the
provider boundary. The provider does not browse, scrape, fetch URLs, rank
sources, or collect new facts.

Player themes, opportunities/risks, recommendation candidates, and the
executive snapshot remain deterministic in both modes. Provider selection does
not change their rules or accepted evidence boundary.

### Public output contract

Current Markdown and JSON outputs use public schema `3c.3`. The JSON export
contains:

- normalized game, competitor, and feedback inputs;
- optional supplied competitor and feedback source metadata;
- cited competitor summary and deterministic analysis outputs;
- recommendation candidates;
- structured `analysis_trace`;
- structured `executive_snapshot`;
- structured `evidence_audit`;
- structured `source_register`;
- safe provider metadata and generation timestamp;
- the rendered Markdown string.

`analysis_trace` records safe reproducibility metadata already visible in
Markdown. `executive_snapshot` selects bounded primary signals from validated
outputs. `evidence_audit` maps each supported output to resolved citations.
`source_register` shows which supplied source metadata contributed accepted
normalized evidence. None of these fields adds a new observed market claim.

Unknown `cmp-*` or `fb-*` citations fail before render/export. The public
contract contains no credential, token, cookie, `.env`, raw provider response,
stack trace, or secret-bearing field. Private local project records and decision
context are not embedded in Markdown or public JSON.

Markdown labels player themes, opportunities/risks, recommendation candidates,
and executive snapshot items as analysis/inference. It records dataset size and
limitations, keeps project context visibly user-supplied, and preserves the
evidence register required to inspect substantive claims.

The separate G1 output uses `automatic_research_report_v1` and
`general_game_report_v1`, fixed sections, Python-owned `src-*` / `fact-*` /
`claim-*` IDs, `top_finding_claim_ids`, and `claim_evidence_audit`. It is built
from the registry-owned checked-in packet and never changes or embeds schema
`3c.3`. G2 exposes the checked-in contract through an example-only current-
response API/React path. G4 reuses the same generic validated-material core for one
strictly projected exact-ID IGDB source, with the automatic schema and checked-in
example outputs unchanged. G9B reuses that core for the ordered IGDB plus explicitly
bound Steam Store pair, with an 18-draft budget, one required Steam fact, and no
change to the public report schema. G9B.2 uses the same direct-G9B relationships and
report core after a paired browser capsule passes the production Python validator
and parser. Its separate result discriminant carries an exact `source_handoff`
attestation, while the Source Record and rendered limitations state that access was
completed manually outside GMI, the backend did not fetch the accepted page, no
challenge or browser state was imported, and the raw capsule was not retained. All
paths use browser-local downloads and create no Project Record or history. Complete
source bodies remain process-local; the public Source Register contains safe
metadata, digest, and bounded excerpt only. See the
[G1 runtime contract](docs/generalized_evidence_llm_automatic_report_foundation_contract.md),
[G8A.2 selected-profile extraction alignment](docs/phase_6g_g8a_2_selected_profile_single_segment_fact_extraction_contract_alignment.md),
[G8A.3 selected owner-slot extraction alignment](docs/phase_6g_g8a_3_selected_profile_fact_type_owner_slot_extraction_contract_alignment.md),
[G4 selected IGDB contract](docs/selected_igdb_game_profile_automatic_report_contract.md),
[G9B IGDB + Steam Store limited-report contract](docs/phase_6g_g9b_explicit_steam_appid_binding_and_igdb_steam_store_two_source_report_contract.md),
[G9B.2 browser handoff contract](docs/phase_6g_g9b_2_chrome_edge_webextension_assisted_user_completed_steam_product_page_handoff_contract.md),
[G9B.3.1 About-heading parser correction](docs/phase_6g_g9b_3_1_steam_store_about_structural_marker_and_content_heading_parser_compatibility_correction.md),
and [synthetic sample](docs/sample_automatic_research_report.md).

## Current limitations

The bounded input set is small, manually supplied, and illustrative rather than
live or statistically representative market research. Fixed English keyword
rules produce reproducible player-feedback signals instead of measurements. The
limitations below describe the current stable boundary, not permanent rejection:
a deferred capability may become eligible after a concrete user problem,
necessary planning, and separate approval. Deep-water work such as connectors,
production API, auth/deployment, evidence expansion, or schema migration requires
dedicated planning before implementation.

Recommendation candidates and executive snapshot items are bounded
analysis/inference, not GTM strategy, localization advice, market sizing,
revenue forecasting, launch guidance, or guaranteed recommendations.

The current product does not include:

- live research, scraping, crawlers, source acquisition or arbitrary URL fetching
  beyond A1's single fixed public Steam News method, G4/G9B's exact-ID IGDB game-
  profile acquisition, G9B/G10B's one fixed explicitly bound Steam Store product-
  page GET, and G10B's four fixed bounded Steam User Reviews requests;
  identity-provider calls beyond C1's fixed Twitch authentication and
  IGDB `games` path plus E5's one fixed Wikidata `wbsearchentities` request;
  G9B.2 adds no accepted-page backend fetch and transfers only one explicitly
  user-supplied, paired, bounded local-browser capsule after the exact eligible
  age-check outcome; Steam search/discovery/auto-match/fallback, arbitrary URL
  capture, candidate-URL following, freshness, or source scoring/ranking;
- multiple or named Manual Intake drafts, autosave, automatic restore, draft history/migration/export, durable candidate registry, automatic mapping approval, arbitrary project editing, saved-file recovery, automatic saved-record rerun, run-history downloads, or full generated report snapshot retention;
- decision edit/resave/history, cross-run matching or inheritance, comparison, replay, historical or multi-record analyst decision export, or a general run-history interface;
- CLI load/rerun, automatic analysis from saved metadata, copied raw input retention, or full project management;
- backend/API behavior beyond the twenty-three current backend operations;
- auth, Docker, deployment, background jobs, generated clients, or multi-user infrastructure;
- manual HTML fallback, Firefox or Safari packaging, extension-store distribution,
  browser-session import, or deployed/distributed pairing;
- provider expansion beyond the current competitor-summary and automatic-report
  extraction/primary-selection stages, analyzer or accepted-evidence expansion,
  or public report/schema changes beyond the isolated current contracts;
- any automatic-report source beyond the exact-ID IGDB profile, exact-QID
  Wikidata profile, their bounded G11C combined/partial profile operation, the
  explicitly bound fixed Steam Store page, and G10B's bounded recent English/Simplified-
  Chinese Steam review samples; broader player-review, competitor/market/recent-
  announcement research, end-to-end game-name-to-report orchestration, automatic
  report history, latest-five retention/eviction, or report persistence/reopen.

## Reviewer links and roadmap

- [Portfolio demo walkthrough](docs/demo_walkthrough.md), [canonical schema `3c.3` sample](docs/sample_report.md), and [synthetic G1 sample](docs/sample_automatic_research_report.md)
- [Current architecture](docs/architecture.md), [G1 runtime contract](docs/generalized_evidence_llm_automatic_report_foundation_contract.md), [G9B two-source limited-report contract](docs/phase_6g_g9b_explicit_steam_appid_binding_and_igdb_steam_store_two_source_report_contract.md), [G9B.2 browser handoff contract](docs/phase_6g_g9b_2_chrome_edge_webextension_assisted_user_completed_steam_product_page_handoff_contract.md), [G9B.3.1 About-heading correction](docs/phase_6g_g9b_3_1_steam_store_about_structural_marker_and_content_heading_parser_compatibility_correction.md), and [interview positioning](docs/project-positioning.md)
- [Milestone history](docs/history/milestone_history.md)
- [Backend/API boundary planning](docs/backend_api_boundary_planning.md) and [Backend API / React contract boundary planning](docs/backend_api_react_contract_boundary_planning.md)
- [Current future product north-star planning](docs/game_name_to_automatic_research_report_north_star_rebaseline_planning.md)
- [Historical guided-autonomy and boundary-decomposition planning](docs/game_name_first_product_north_star_autonomous_research_boundary_planning.md)
- [Source-intake planning index](docs/source_intake_planning_index.md) and
  [persistence/productization checkpoint](docs/post_c3_persistence_productization_decision.md)

Roadmap work remains capability-focused and separately approved: more usable
local workflows, clearer import and review UX, and bounded continuity features
may precede higher-risk source connectors beyond the A1 pilot, broader backend/API behavior,
retention, deployment, or production infrastructure. Planning documents capture
decision boundaries and future questions; they are not current runtime
capability, implemented behavior, or blanket approval.

## Release checkpoints

`v0.5-portfolio-demo` is the historical Phase 2 portfolio release.
`v0.6-local-workspace` is the later Local Analysis Workspace Release, anchored
at `c2b5c7c3293324b69b8ee983b43271b87d8f45b7` (`docs: record Phase 4C-D2
delivery`). It checkpoints the D2-era Streamlit, CLI, local FastAPI, React
Examples and Custom Analysis, and metadata-only Project Records workspace.

`v0.7-intake-continuity` remains the fixed historical Analyst Intake and
Continuity checkpoint at peeled target
`708caad3a40cf64ba0ba70d930e79aa153af55f2`. Its GitHub Release remains Release
ID `354836133`; later Phase 5 work did not move or expand that tag.

`v0.8-evidence-to-decision` is the current annotated Release checkpoint. Its
annotated tag object is `a31416ecc23af36a00400ca8157bc08d4630fc52`, fixed
peeled target is `e9479b22df34756aa5e90702290fbe61b3efd5bb`, and GitHub
Release [`v0.8 — Evidence-to-Decision Workflow`](https://github.com/Josh-Gamer/game-market-intelligence-agent/releases/tag/v0.8-evidence-to-decision)
is Release ID `359781791`, latest, non-draft, and non-prerelease, published at
`2026-07-25T14:55:49Z`. Its live body exactly matches the canonical notes in
[the v0.8 preparation and acceptance record](docs/v0_8_evidence_to_decision_release_preparation.md).

The v0.8 tag remains fixed at the E4 material commit. The earlier E4 status
commit `4705ec6ee9429193581a3c01b43779a7b6805055` and the later post-Release
authority-sync commit advance `main` without moving the Release target. Current
pushed `main` remains the authority for present repository state. Runtime,
public schema `3c.3`, provider, analyzers, accepted evidence, privacy, retention,
and delivery-surface boundaries are unchanged by Release publication; adjacent
capabilities still require separate approval.
