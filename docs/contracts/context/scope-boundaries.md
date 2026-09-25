# Scope Boundaries — Complete Segment

Retained contract/reference paragraphs from PROJECT_PHASE_CONTEXT.md lines 845–1127 at `59c3ae5e5e6b532471ec951025f677d2f2bf13e7`. Phase acceptance and then-current capability statements remain dated checkpoints. Current facts are in [the runtime baseline](../../project/runtime-baseline.md); this relocation grants no execution and removes no applicable constraint.

## Stable scope boundaries

The durable runtime baseline is:

- bounded, manually supplied competitor CSV and player-feedback TXT/CSV;
- checked-in Hades and Trails example packs;
- React as the primary product and reviewer surface;
- CLI as the shortest credential-free headless proof over shared services;
- a local-only FastAPI wrapper with exactly thirty current method/path operations;
  D1's explicit run-scoped decision-context read is the sole tenth operation,
  A1's bounded Steam News candidate fetch is the sole eleventh operation, C1's
  bounded IGDB identity-only resolver is the sole twelfth operation, E3's bounded
  Wikidata identity helper is the sole thirteenth operation, and G2's registry-only
  automatic-report catalogue and explicit run are the sole fourteenth and
  fifteenth operations, G4's selected exact-ID IGDB game-profile run is the sole
  sixteenth operation, G9B's explicit exact-ID IGDB plus exact-AppID Steam Store
  limited-report run is the sole seventeenth operation, and G9B.2's strict
  user-page begin/submit/cancel route is the sole eighteenth operation; G10B's
  explicit direct bilingual player-feedback run is the sole nineteenth and its
  capability-isolated user-page route is the sole twentieth operation, and G11A's
  provider-neutral game-match resolve is the sole twenty-first operation; G11B's
  selected exact-QID Wikidata profile report is the sole twenty-second operation,
  and G11C's selected exact-ID IGDB plus exact-QID Wikidata conflict-aware report
  is the sole twenty-third operation; G12.2's automatic-report history list/read/
  delete routes are operations twenty-four through twenty-six, and G12.4B's
  same-scope regeneration intent, direct dispatch, Steam Store browser re-handoff,
  and player-feedback browser re-handoff are operations twenty-seven through
  thirty;
- one explicit, fixed, public `ISteamNews/GetNewsForApp/v2/` source request for
  1–5 user-supplied AppIDs, with fixed count/maxlength, fail-closed validation,
  bounded concurrency/time/bytes, no redirects/retries/auth/pagination, and
  process-memory-only non-evidence Source Candidates;
- one explicit backend-only IGDB identity path using fixed Twitch token/validate/
  revoke calls and one fixed IGDB `games` query, with Model D cleanup-before-
  publish, a process-memory uncertainty latch, one-active-lookup guard, at most
  five volatile candidates, and mandatory local confirmation; its status
  projection uses the D1.7 exact case-sensitive allowlist and conservative
  released-only fallback against one service-owned frozen UTC instant, validates
  all received release rows while retaining the unchanged twelve-row public cap,
  and supplies no backend or React status-derived ordering signal; it retains no
  token, raw response, candidate, or confirmed identity and creates no source
  candidate, evidence, or analysis input;
- one credential-free Wikidata identity path using exactly one fixed
  `wbsearchentities` Action API request per explicit local resolve, one independent
  one-active-lookup guard, a 131,072-byte decompressed response cap, strict direct
  label/optional-description projection, stable first-QID deduplication, at most
  five volatile lightweight candidates, CC0 attribution, and mandatory local
  confirmation; it has no full-claims or related-label stage, retains no raw
  response, candidate, or confirmation, and creates no source candidate, evidence,
  analysis input, report field, or persistence;
- one independent selected-game IGDB profile source/report path: configured OpenAI
  preflight before any source request; one token/validate/exact-ID Games/revoke
  lifecycle; strict allowlisted projection and upstream `/games/...` URL; one
  active-run guard plus a separate source guard/cleanup latch; one third-party
  `identity_official_metadata` / `igdb_game_profile` Source Record; and the same
  generic automatic-report core after cleanup. It uses exactly one extraction and
  one synthesis call and publishes one current response. It retains no raw body,
  token, source snapshot, Project Record, or browser storage; G12 may separately
  capture the eligible final public report in automatic-report history;
- one separate selected-game IGDB + Steam Store limited-report path: it accepts
  only the current confirmed IGDB selection plus an explicitly reviewed local
  Steam AppID/expected-title binding; preflights the configured report provider;
  reacquires and cleans up one exact-ID IGDB profile; then performs one fixed
  `GET https://store.steampowered.com/app/{appid}/` with no query and bounded
  transport and strict title parity; publishes exactly two Source Records in
  IGDB-then-Steam order; and invokes the generic core once with one extraction
  and one selection call. It requires at least one publishable Steam Store fact,
  fails atomically, retains no HTML/response/source snapshot/binding/report, and
  adds no search, auto-match, fallback, Project Record, broad multi-source
  orchestration, or representative market evidence. G12 may separately capture
  the eligible final public report in automatic-report history;
- one app-instance-only browser handoff continuation: only an exact eligible
  same-AppID age-check redirect creates a five-minute composite grant; explicit
  begin consumes it into one ten-minute single-use digest-backed pairing; and the
  sole eighteenth strict JSON operation mediates begin, WebExtension submit, and
  cancel. One shared Chrome/Edge Manifest V3 package uses only `activeTab`,
  `scripting`, and optional `http://127.0.0.1:5173/*`; popup open does nothing,
  explicit Send captures only the top-frame final paired English product page,
  transfers one inert bounded capsule through the exact paired React tab, and
  calls no backend itself. Production Python remains final identity/structure/text
  authority before the unchanged two-source report core. No redirect is followed,
  no challenge is automated, no Cookie/session/account state is imported, and no
  raw capsule, source snapshot, report, Project Record, browser storage, or history
  is retained.
  The fixed loopback acceptance adapter exists only in the untracked test build;
- one explicit bounded bilingual player-feedback continuation: after exact IGDB
  and Steam Store validation, the backend attempts fixed recent English positive,
  English negative, Simplified-Chinese positive, and Simplified-Chinese negative
  review strata, at most twenty received and four projected per stratum. Each
  language pair is atomic; successful reports contain exactly 2, 4, or 6 ordered
  Source Records and publish count-only coverage plus aggregate English
  paraphrases. The private 32-draft preset allows multi-reference review facts;
  deterministic support, source, prefix, prohibited-wording, PII/NFKC, and
  quotation-overlap checks reject the complete extraction before the unchanged
  selector. Raw review text, author/account identity, and browser capsules are
  not retained, and language is not a nationality, region, or market proxy;
- a local React + TypeScript workspace whose default is one continuous
  `Research a game` path. One explicit Search sends one aggregate request,
  preserves the original IGDB/Wikidata provider records, presents provider-
  neutral matches, and requires explicit selection. Its always-visible native
  `Search & metadata language` selector offers only English (`en`, default) and
  Simplified Chinese (`zh-Hans`); platform, region, and release/edition remain
  under `Advanced search hints`. Search and selection do not acquire a profile,
  create evidence, or generate a report. The selected identity dispatches the
  existing IGDB-only, Wikidata-only, or combined profile operation. A successful
  combined one-source partial remains publication; an exact profile-source
  identity mismatch invalidates the whole selected identity;
- an exact-IGDB-member selection may separately create one volatile Steam
  AppID/expected-title binding with zero request. The compatible profile action
  and result remain available. The separate normal Steam action uses only G10B
  and never presents Wikidata as part of that result. Binding identity mismatch
  clears only the binding; ordinary failures preserve lawful selection,
  binding, and compatible current responses. Only the exact eligible same-AppID
  age-gate outcome exposes the existing explicit Prepare/extension continuation;
- one top-level `Saved work` action opens a frontend information-architecture
  overview without making a persistence request. Its exactly two available leaves
  are `Recent reports` and `Custom Analysis records`. Recent reports first requests
  the global latest-five list only after explicit leaf entry; an explicit report
  open reads immutable history, exact stored Markdown/JSON downloads are local,
  and confirmed delete affects only that record. An active eligible metadata-v2
  detail may create one single-use same-scope intent, dispatch the exact saved
  direct request or a fresh isolated browser re-handoff, publish one current
  response, and save a new immutable lineage child. Reopen makes no provider/
  source/model request and creates no current report. The overview makes no
  history request. `AutomaticReportHistoryService` and
  `AutomaticReportHistoryStorage` own the explicit report-history filesystem
  root. The `Custom Analysis records` leaf reuses the
  unchanged technical Project Records API/storage contract and requests
  `/api/projects` only after explicit entry. Saved work does not merge storage
  models, and automatic-report history must not be implemented through
  `/api/projects`, `ProjectPersistenceService`, or a hidden localStorage,
  sessionStorage, or IndexedDB fallback. The history root/path, manifests, hashes,
  byte counts, transactions, raw provider/review/browser material, and private
  errors are never presented;
- one secondary `Advanced tools` action opens exactly five tools: `Game identity
  diagnostics`, `Exact-ID IGDB compatibility`, `Manual research`, `Custom
  analysis`, and `Examples and technical demos`.
  Diagnostics is read-only and request-free; exact-ID compatibility is isolated
  from ordinary selection. Initial mount requests health only. The analysis and
  automatic-report catalogues load only from their own explicit leaves, Custom
  Analysis records and Recent reports mount only after their independent Saved
  work leaves are entered, and Manual Intake draft
  discovery remains owned by Manual research. Ordinary navigation, language
  editing, selection, binding review, inspector use, and downloads add no URL,
  history, or browser-storage state;
- one strict automatic-report current-response owner and shared presenter keep
  compatible checked-in, profile, and Steam results isolated while preserving
  concise visible scope and critical limitations, actual nested Source Record
  count, all five non-scoring status counts, the exact responsive twelve-section
  index, deterministic Top-finding and inspector focus round trips, Report /
  Evidence / Markdown / JSON tabs, and exact browser-local downloads. Secondary
  source, sampling, retention, provenance, no-fallback, and truth/credibility/
  freshness qualifications remain available in native disclosures;
- Advanced Manual research retains the search-first Manual Intake workbench for
  analyst-supplied material, not ordinary provider search. The zero-request
  entered-title fallback remains under `Can't find the right game?` and opens
  Manual research; the optional research objective, candidate forms, mapping
  review, Steam News Source Candidates, and browser-draft recovery feed only the
  existing Custom Analysis workflow. The workbench retains bounded atomic
  competitor and feedback batch entry, bounded explicit candidate file import,
  review-state filtering, card-density controls, selected review actions,
  bounded process-memory find, and independent bounded process-memory sorting.
  Manual Intake owns its confirmed manual scope and optional research objective
  separately from one volatile whole-workspace candidate association. A
  workspace-owned monotonic confirmation epoch—not title or panel revision—owns
  association identity. The first candidate commit in an empty workspace
  associates with the then-current manual confirmation; candidate work and any
  prior association are preserved across identity changes, while a nonempty
  unbound/stale workspace never binds automatically. A new confirmation,
  including the same title, requires a fresh explicit association before
  title/objective-bearing handoff. The analyst may instead continue with the
  same fresh approved Files and empty title/business question, or Reset Manual
  Intake. Objective editing never invalidates a current association.
  Association is an analyst-controlled page-session scope decision, not game,
  source, mapping, or evidence verification. Identity, objective, confirmation
  epoch, association, and provider metadata remain outside browser draft v1,
  Custom requests, Project Records, D1, accepted evidence, current-analysis
  reports/exports, and the decision brief. Ordinary selected-game provider IDs
  and revisions likewise never use the Manual Intake association or handoff.
  Title and objective are user-supplied scope, not accepted evidence or
  external verification. `CompletedResultPanel` owns the authoritative current-
  response Structured Review shortlist and volatile decision triage over
  opportunities, risks, and recommendation candidates, plus the disclosure-
  gated `decision_brief_v1` Markdown download generated only from one valid
  current response and its live triage;
- React generally does not read externally selected File contents. The sole
  exception is an explicit, bounded, Manual Intake-only local candidate import
  action used to create non-evidence Candidate rows. Custom Analysis continues
  not to read File contents;
- exactly one optional, explicitly user-saved, browser-local Manual Intake draft
  for limited recovery and continuity, with the current in-memory workspace
  remaining authoritative;
- successful Custom run save is metadata-only by default; React may explicitly
  opt into one immutable snapshot-scoped private decision-context projection as
  part of the initial save of a new record;
- ordinary Project Records list/show remains display-safe; sensitive decision
  context is fetched only through explicit `Open saved decision`, and the
  historical view is read-only;
- CLI persistence remains explicit-root and metadata-only; D1 does
  not reuse or widen the separate C1 Manual Intake browser draft;
- project-record persistence retains no raw uploads or full generated
  Markdown/JSON report snapshots;
- deterministic mock provider by default for current analysis, with its optional
  OpenAI path still limited to competitor-summary generation;
- an independent G1 automatic-report path over registry-owned checked-in packets,
  with deterministic fixture providers by default and optional OpenAI limited to
  one fact-extraction plus one primary-fact-selection call, no retries or fallback.
  Extraction remains the sole model-owned source-to-fact semantic classification
  boundary. Shared Python publishes every bounded lawful ordinary fact exactly once
  in validated tuple order, maps validated `fact_type` through the fixed matrix to
  its sole lawful section, derives structural status from publishable facts,
  conflict-blocked relevant facts, and registry/G4 coverage, and constructs exact
  fact-text/classification claims, fixed titles, first-claim summaries, fixed
  unavailable limitations, supporting-only eligible multi-source inference,
  1–5 provider-selected ordinary primary findings, and derived supporting executive
  duplicates. The second stage returns only 1–5 `primary_fact_ids` and cannot change
  ordinary inclusion, section allocation, or status. Section `available` means only
  that a lawful publishable claim exists; it is not adequacy, completeness, quality,
  credibility, freshness, representativeness, or usefulness. The relationship trace
  does not independently verify source truth, credibility, freshness, or provider-
  wide accuracy;
- G2 example-only FastAPI and React delivery over the checked-in G1 wrapper: a
  lazy catalogue, one explicit current-response run, strict Report / Evidence /
  Markdown / JSON review, a non-scoring five-state section summary, exact twelve-
  section and top-finding focus navigation, immediate claim → fact → source
  inspection with deterministic opener/fallback focus, and exact browser-local
  downloads with no storage or history. G4 adds one selected-game panel and strict
  result union over that same presenter. Its explicit Generate action reacquires
  one bounded exact-ID IGDB profile, revokes/discards the request token, then uses
  the existing OpenAI extractor/synthesizer once each. Same-selection failure
  preserves a prior result; selection change aborts/invalidates only stale selected
  work. G9B adds only a separate explicitly bound IGDB + Steam Store limited run;
  its confirmation makes no request, composite changes abort/clear stale work,
  same-object failure preserves the prior composite result, and source disclosure
  distinguishes both records without implying representative market evidence.
  Result-tab changes close the inspector before changing the visible panel;
- isolated `automatic_research_report_v1` / `general_game_report_v1` Markdown and
  JSON current-run outputs with fixed sections and Python-owned `src-*` / `fact-*`
  / `claim-*` IDs. Checked-in G2 examples remain current-response-only; seven
  eligible selected-game families may separately capture final public artifacts
  through automatic-report history and never through Project Records;
- public Markdown/JSON export schema `3c.3` for the unchanged current analysis;
- normalized `cmp-*` / `fb-*` accepted evidence for current analysis;
- `source_register` as supplied source-metadata grouping;
- `evidence_audit` as citation coverage;
- explicit-root local project-record surfaces that are metadata-only by default,
  with only the optional private D1 projection above.

Unless a future slice explicitly approves them, the following remain outside
the current product boundary:

- source-acquisition connectors or URL fetching beyond A1's single fixed public
  Steam News method; identity providers, arbitrary identity URLs, or upstream
  calls beyond C1's four fixed Twitch/IGDB requests and E5's one fixed Wikidata
  `wbsearchentities` request per explicit resolve; crawlers, scraping, candidate-
  URL following/validation, freshness, source scoring/ranking, or live research;
- arbitrary React project creation or editing, project rename/edit workflows,
  append-to-existing-project behavior, multi-run durable history or browsing,
  decision edit/resave/revision/history, current-vs-historical comparison,
  cross-run identity or semantic matching, replay, CLI load/rerun, saved-file
  recovery, automatic analysis/rerun from stored metadata, React C6-style
  re-link/rerun beyond the current display-safe context handoff, or full project
  management;
- broader browser persistence beyond the implemented single Manual Intake draft,
  multiple or named drafts, autosave, draft history or migration, IndexedDB,
  backend-owned draft persistence, cross-device sync, or Project Records draft
  reuse;
- copied raw input or raw source snapshot retention, Custom input/result,
  general generated snapshot or full report archive/export snapshot retention,
  or full local path retention/display;
- backend/API expansion beyond the current thirty operations, generated clients,
  auth, Docker, deployment, background jobs, multi-user features, or stronger
  collaborative/distributed concurrency;
- provider expansion beyond the current competitor-summary and G1 extraction/
  synthesis stages, analyzer changes, accepted-evidence expansion, or report,
  public JSON, or schema changes beyond the current isolated contracts;
- input-quality, upload-diagnostic, validation, acceptance, source, or dataset
  readiness scoring;
- full strategy recommendations, GTM strategy, localization advice, market
  sizing, revenue forecasting, or launch guidance.

Current phase and approval details belong in `PROJECT_HANDOFF.md`, not here.

<!-- End of retained source segment. -->
