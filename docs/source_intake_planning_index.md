# Source intake planning index

## Purpose and status

- [Phase 6A-A0 — External Source Acquisition Direction and Official Steam News
  Pilot Contract Planning](contracts/sources/external_source_acquisition_steam_news_pilot_planning.md)
  is the completed `docs-only / planning-only / decision-only` source-intake
  decision that selected the pilot contract.
- Phase 6A-A1 — Bounded Official Steam News Candidate Intake MVP is the completed
  experimental implementation of that contract: one fixed public method, the
  sole eleventh API operation, process-memory-only non-evidence Source Candidates,
  and metadata-only competitor Candidate draft creation. A1.2 made that existing
  operation technically stable without adding a user story. The first valid
  six-game checkpoint is **Result B — Mixed / Narrow Convenience Only** at
  moderate-high confidence, supported only by Codex-operated real-data product-
  proxy evidence. Retain A1 as-is; hold Steam News expansion pending human
  validation.
- [Phase 6G-G0 — Game-Name-to-Automatic-Research-Report North-Star Rebaseline](contracts/product/game_name_to_automatic_research_report_north_star_rebaseline_planning.md)
  is the current authority for the future product north star. It selects a
  bounded automatic evidence-backed report direction with controlled source
  families, `src-*` → `fact-*` → `claim-*` evidence, bounded LLM fact
  extraction/report synthesis roles, optional refinement, and latest-five recent-
  report history. G0 itself remains planning authority and approves no crawler,
  Reviews, Store, generic web research, live source adapter, or history runtime.
- [Phase 6G-G1 — Generalized Evidence and LLM-Synthesized Automatic Report
  Foundation MVP](contracts/reports/generalized_evidence_llm_automatic_report_foundation_contract.md)
  now implements only the registry-owned checked-in-packet, fixed-report Python
  and CLI foundation. Its six source-family values classify synthetic fixture
  material; they add no live source family, connector, request, endpoint, source
  candidate, current-analysis evidence, or history. Fixture providers are the
  offline default; optional OpenAI is limited to one extraction and one synthesis
  call over the same checked-in packet.
- [Phase 6G-G4 — Selected IGDB Game-Profile Source-to-Automatic-Report
  MVP](contracts/sources/selected_igdb_game_profile_automatic_report_contract.md) is the first bounded
  live automatic-report source: after explicit IGDB confirmation and a separate
  Generate action, one exact-ID profile is strictly projected into one third-party
  Source Record and passed to the same G1 fact/claim/citation core through the
  configured two-call OpenAI path. It is current-response-only and adds no second
  source, player reviews, competitor/market/recent-announcement research, history,
  persistence, schema migration, or D1 reinterpretation.
- [Phase 6G-G10A — Bounded Player-Feedback Evidence Dimension Source Method and
  Trust Contract Planning](contracts/sources/phase_6g_g10a_bounded_player_feedback_evidence_dimension_source_method_and_trust_contract.md)
  selects **Outcome 1 — Valve's documented Steam User Reviews Get List method**
  as the historical base method authority. The later
  [Phase 6G-G10A.1 bilingual amendment](contracts/sources/phase_6g_g10a_1_bounded_english_and_simplified_chinese_steam_review_language_sampling.md)
  remains the language/sampling planning authority read with G10A. It freezes
  four independently bounded `filter=recent` strata—`english` positive/negative
  and `schinese` positive/negative—with at most 20 received and four projected per
  stratum, sixteen model-visible reviews total, no quota borrowing, language-pair
  atomicity, partial-language coverage, language-aware deterministic text gates,
  preset-specific multi-reference support, aggregate paraphrase-only publication,
  and no nationality/region/market inference. The implemented
  [Phase 6G-G10B bounded bilingual player-feedback source MVP](contracts/sources/phase_6g_g10b_steam_user_reviews_bounded_bilingual_player_feedback_source_mvp_contract.md)
  realizes that exact frozen method through the sole nineteenth direct report
  operation and sole twentieth capability-isolated browser-continuation operation.
  It remains current-response-only, exposes aggregate English paraphrases and
  count-only coverage, makes no representative-market claim, retains no raw review
  or report history, and has no live-provider acceptance. G9B and G9B.2 remain
  separate unchanged capabilities. `tchinese`, other languages, broader review
  sampling, persistence, history, refinement, credentials, new browser permissions,
  tags, and Releases remain separately gated.
- [Phase 6G-G9A — First Official Product Source Method
  Selection](contracts/sources/phase_6g_g9a_first_official_product_source_method_selection.md)
  formalizes the planning-only method choice, and its separately approved
  [G9A.1 frozen protocol](contracts/sources/phase_6g_g9a_1_steam_api_and_store_html_bounded_acquisition_checkpoint_protocol.md)
  plus [sanitized result](history/records/acceptance/phase_6g_g9a_1_steam_api_and_store_html_bounded_acquisition_checkpoint_result.md)
  close the fixed-Hades, fixed-AppID diagnostic as **Partial**. The final
  recordable execution strictly projected the one-time official API player-count
  response, while the bounded Store HTML body failed the frozen parser with
  `source_structure_changed`. This is not accepted evidence or provider-quality
  proof. The later one-request, structure-only [G9A.2 frozen
  protocol](contracts/sources/phase_6g_g9a_2_steam_store_html_structure_contract_diagnosis_protocol.md)
  and [sanitized result](history/records/acceptance/phase_6g_g9a_2_steam_store_html_structure_contract_diagnosis_result.md)
  close as **Outcome C — Diagnostic invalid or environment-blocked**, execution
  status **Invalid**: the sole request received HTTP `200` / `text/html` but
  ended as `protocol_internal_failure` before a complete bounded body read or
  parser-stage observation. It retained no raw content and supplies no Steam-side
  structure conclusion. The later [G9A.2.1 harness integrity
  authority](phase_6g_g9a_2_1_steam_store_diagnostic_harness_integrity_correction.md)
  is tooling-only / offline-only and made zero live requests. It closes as
  **Outcome 1 — Diagnostic harness integrity contract accepted**, making only a
  separately approved G9A.2.2 final replacement execution eligible. G9A.2.1
  performs no parser correction, so G9A.3 remains not eligible; G9B remains
  unapproved. The earlier uncommitted G9A.2.2 attempt remains **Invalid** and is
  not repository authority; its sidecar signal was not reused. The user's
  explicit one-time override then authorized the independent [G9A.2.2.1 frozen
  protocol](contracts/sources/phase_6g_g9a_2_2_1_steam_store_html_pre_staged_protocol_correction_and_one_time_replay.md),
  which passed its staged static gate and became an immutable protocol-only
  commit before the request, and the [sanitized
  result](history/records/acceptance/phase_6g_g9a_2_2_1_steam_store_html_pre_staged_protocol_correction_and_one_time.md).
  Its exact one-request replay closes as **Outcome A — Single bounded structural
  mismatch identified** with first failure `visible_title_duplicate`. Phase
  6G-G9A.3 is separately eligible only, not approved; G9B remains unapproved.
  Terms and reuse remain unresolved, and no further replacement is authorized
  after this terminal attempt. Exactly sixteen operations and the one-source G4
  report remain unchanged. SteamDB remains manual-reference or permission-only
  with no automated scraping. Other sites remain separate future provider-
  specific reviews. Historical B2 is the held name-lookup HTML concept; G9A.1
  was a distinct fixed-AppID one-page diagnostic, G9A.2 was a distinct fixed-
  AppID one-request structure diagnosis, and G9A.2.1/G9A.2.2.1 add no generic
  Steam runtime, crawler, product parser, source adapter, persistence, or multi-
  site authority. The separately approved [G9A.3 frozen
  protocol](contracts/sources/phase_6g_g9a_3_duplicate_equivalent_visible_title_contract_and_three_observation_acceptance.md)
  corrects only the non-production visible-title contract so one or two nonempty
  exact-Hades containers represent one logical title, while zero, empty, mixed,
  nonexact, or more-than-two shapes still fail closed. Its [sanitized
  result](history/records/acceptance/phase_6g_g9a_3_duplicate_equivalent_visible_title_contract_and_three_observation.md)
  closes as **Pass — duplicate-equivalent visible-title contract accepted for the
  fixed Hades page under three bounded observations** after three pre-planned,
  independent, sequential requests whose adjacent sidecar starts were 114.362 and
  61.103 seconds apart. This is fixed-Hades-only technical parser evidence, not
  provider-wide reliability, permission, production readiness, or a source
  adapter. G9B remains unapproved; automation/reuse terms remain unresolved;
  SteamDB remains manual-reference / permission-only; and every other site
  remains separately gated.
- [Phase 6B-B0 — Game-Name-First Product North Star and Autonomous Research
  Boundary Planning](contracts/product/game_name_first_product_north_star_autonomous_research_boundary_planning.md)
  is retained as historical authority for the guided-autonomy decomposition,
  review checkpoints, original identity-first rationale, baseline, and time-
  scoped boundaries. Its identity-source feasibility stop gate was completed by
  the later B3 external input and B4 formalization. A1 remains optional, Steam
  News expansion remains held pending human validation, and no Reviews, crawler,
  Store, or additional source runtime is approved.
- Phase 6E-E1 historically introduced volatile analyst-confirmed title/objective
  setup and approved-only handoff beside fresh Files. E5 preserves its privacy,
  non-evidence, file-only fallback, and Preview-before-Run boundaries while
  separating confirmed identity from the current research objective.
- [Phase 6E-E2/E3 — Wikidata Identity Fallback Authority and Runtime Contract](contracts/sources/wikidata_identity_fallback_feasibility_and_runtime_contract.md)
  remains the historical authority for E2's web-only input and E3's richer fake-
  only three-call contract. E5 supersedes that rich initial-discovery shape.
- [Phase 6E-E5 — Provider-Neutral Progressive Multi-Source Identity Search MVP](contracts/reports/provider_neutral_progressive_identity_search_contract.md)
  remains historical authority for its bounded provider-specific identity services
  and pre-cutover React fan-out. G11D now owns ordinary Search through one aggregate
  POST and one provider-neutral selection. The services still use the fixed IGDB
  and one-call `wbsearchentities` projections; identity remains volatile,
  non-evidence, and excluded from analysis, persistence, and schema.
- [Phase 6G-G11A — Provider-Neutral Game Match Aggregation and Selected-Identity
  Foundation](contracts/reports/phase_6g_g11a_provider_neutral_game_match_aggregation_selected_identity_foundation_contract.md)
  owns deterministic record-preserving aggregation and volatile selection.
  [G11D](contracts/sources/phase_6g_g11d_provider_neutral_primary_route_cutover_and_steam_binding_continuity_contract.md)
  now uses that same owner on ordinary `Research a game`; it changes no provider
  request, collection method, evidence, agent/LLM call, persistence, or history.
- [Phase 6B-B4 — IGDB Identity-Only Resolver Runtime Approval](contracts/sources/igdb_identity_only_resolver_runtime_approval_planning.md)
  remains the historical identity-source approval authority. It first records B3
  as a web-only external decision input and formalized **Outcome 1 — Approve a
  Bounded Future Implementation Slice** at moderate-high confidence. Phase 6C-C1
  is the separately approved implementation follow-through: the provider-neutral
  `POST /api/game-identities/resolve` sole twelfth operation, one explicit IGDB
  adapter, Manual Intake ownership, backend-only `GMI_IGDB_CLIENT_ID` /
  `GMI_IGDB_CLIENT_SECRET`, Model D token cleanup, volatile candidates, and
  mandatory explicit confirmation. It creates no source acquisition, accepted
  evidence, analysis, identity persistence, schema/provider/analyzer change,
  generic framework, catalogue/index/cache, or background job. Automated proof is
  synthetic/fake-transport only. The later completed D1 real-data checkpoint does
  not validate C1 as the primary happy path; it supports only an experimental or
  optional bounded-helper role.
- [Phase 6D-D0 — Bounded IGDB Real-Data Product Checkpoint Protocol
  Planning](contracts/sources/igdb_real_data_product_checkpoint_protocol_planning.md) remains the
  canonical historical protocol. It selected **Outcome 1 — Approve a Separately
  Gated Future Checkpoint-Execution Slice** at moderate-high confidence and froze
  the 48-name plus 12-exact-ID design, preselected 12-case operator subset,
  external inventory/hash, exact call budget, credential governance, projected-
  metrics-only retention, and Pass / Mixed / Fail / Hold / Invalid taxonomy.
  [Phase 6D-D1](history/records/acceptance/igdb_real_data_product_checkpoint_result.md) was later separately
  approved and completed as **Valid Fail — quality thresholds failed**. C1
  remains the shipped bounded identity resolver but only an experimental or
  optional helper, not the primary happy path. R1 and R2 then diagnosed two
  distinct nested-response compatibility paths without rerunning D1: release-date
  receive/public-cap coupling and a non-target localization reference whose
  optional `name` key was absent. C1.4 shipped only those two bounded corrections.
  D1.2 subsequently closed the exact `exact-01` / `name-21` acceptance gate as
  **Result A — Both compatibility corrections accepted**. The two-case gate is
  closed; D1 remains unchanged, and no full D1 rerun is approved.

  [Phase 6D-D1.3](contracts/sources/igdb_identity_taxonomy_contract_decision.md) later formalized
  **Alternative B+ — Conservative product-semantic unknown with explicit
  provider-conflict ambiguity notes** at moderate-high confidence. Provider-
  native `Main Game` or generic `Game` cannot silently establish product-facing
  base; taxonomy-ambiguous, shape-valid candidates remain available as `unknown`
  with distinct deterministic reasons; confirmation remains identity-only; and
  name/exact-ID semantic parity plus unchanged unrelated ordering are mandatory.

  D1.3 itself added no source acquisition, provider expansion, query change,
  endpoint, accepted evidence, persistence, automatic fallback, or additional
  source family. Phase 6D-D1.4 later implemented the separately approved bounded
  taxonomy projection and local-rerank parity hardening: backend fixed notes own
  public taxonomy, a discarded private provider-native rank preserves frozen
  ordering, and React preserves backend ambiguity notes during local hint
  revisions.

  Phase 6D-D1.5.1 then closed only those taxonomy projection and React parity
  tracks as **Pass — Taxonomy post-hardening contract accepted**. Fresh attempt
  `phase6d-d1-5-1-20260730T030220709Z` produced the 32,784-byte v2 artifact with
  SHA-256 `db46b98e70d46bce4495211ba8d36eebb0993719fc4cc8eff00295bcfdf12ddc`:
  21/21 cases passed and were observed, zero were incomplete, 16/16 taxonomy
  projections and exact primary notes matched, all silent-conversion/private-
  leak counts were zero, the query/fields and twelve operations stayed fixed,
  the fake Model D ledger was 2/2/2/2, and privacy and cleanup passed with zero
  live calls, credential reads, repository writes, or v1 reuse. This is a
  bounded technical-contract closure, not real-quality, search-coverage,
  released-status-completeness, provider-completeness, or D1 acceptance.

  The separate [Phase 6D-D1.6 released-status decision](contracts/sources/igdb_identity_released_status_contract_decision.md)
  selects explicit-current-status authority plus a conservative released-only
  fallback at medium confidence. Phase 6D-D1.7 subsequently implements only that
  bounded status contract: exact case-sensitive mapping, absent/null-only
  released fallback from all validated received release rows, one service-owned
  frozen UTC instant, the exact inference note, and removal of the forbidden
  status-derived backend/React sort-key component. It adds no source family,
  query, field, endpoint, operation, provider, evidence, persistence, privacy,
  retention, or export capability. D1 remains **Valid Fail — quality thresholds
  failed** with unchanged metrics, thresholds, and denominators; C1 remains
  experimental or optional; no D1 rerun or recalculation occurred. Search
  coverage, provider completeness, and adjacent tracks remain separately gated.

  The canonical [Phase 6D-D1.8 closure and historical Phase 6D-D1.9 v1
  protocol/current closure](contracts/sources/igdb_released_status_checkpoint_closure_and_real_provider_protocol.md)
  records D1.8 as **Pass — Released-status synthetic contract accepted** only for
  the bounded synthetic/fake technical contract. The later separately approved
  D1.9 v1 real-provider status attempt remains **Invalid — protocol or evidence
  integrity breach** and supplies no accepted real-provider status or provider-
  quality conclusion. Phase 6D-D1.9.3 through D1.9.8 established the separate
  [fresh-attempt v2 protocol history](contracts/sources/igdb_released_status_fresh_attempt_v2_protocol.md),
  and the separately approved D1.9.9 attempt occurred. D1.9.10 rejected its self-
  reported Hold and closed it as **Invalid — protocol or evidence integrity
  breach** because historical product-family exclusion failed; D1.9.11 records
  that terminal authority. This closure creates no source-intake capability,
  connector, crawler, source acquisition, accepted-evidence path, persistence, or
  automatic provider fallback. The v2 artifacts and observations are invalid-
  attempt-only, diagnostic eligibility is not established, and no diagnostic,
  continuation, replacement attempt, remediation, rerun, or further provider work
  is approved.

  D0, D1, R1/R2, C1.4, D1.2, D1.3, D1.4, D1.5.1, D1.6, D1.7, D1.8, and D1.9 add
  no new source family.
- [Phase 6B-B2 — Steam Store HTML Name-Lookup Experimental Spike Contract
  Planning](contracts/sources/steam_store_html_name_lookup_experimental_spike_contract_planning.md)
  remains the historical held-Steam-route `docs-only / planning-only /
  experimental-contract-only` entry. It selects **Outcome 2 — Hold Steam HTML
  Runtime Experiment** at moderate-high confidence after official Steam/Valve
  terms and robots research. The disabled conceptual route is bounded HTML
  scraping, not an official API or current source-acquisition runtime. No Steam
  Store name-search, app-page, Reviews, community, or candidate API request
  occurred; no account, cookie, credential, parser, crawler, endpoint, evidence,
  provider, cache, catalogue, index, persistence, or background job was added.
  IGDB remains the strongest current formal cross-platform candidate, manual
  AppID and Manual Intake remain fallback, and current Steam News A1 is separate
  and unchanged.
- Phase 4B-D1 docs-only consolidation.
- Phase 4B-D3 reaffirms this file as the preferred compact source-intake entry
  point for reviewer docs and future Project Sources use.
- Phase 4C-A0 historically selected
  `docs/source_connector_preapproval_steam_store.md` as the Steam/store source
  connector pre-approval planning path.
- Phase 4C-A2 records a docs-only scope-boundary / runtime-gate audit after
  Phase 4C-A0 and Phase 4C-A1. Steam/store planning is paused at the source
  connector pre-approval level for now.
- Phase 4C-A3 records docs-only backend/API boundary planning. It does not
  unfreeze source-intake planning and does not approve connectors, URL fetching,
  source freshness tracking, source scoring, backend source ingestion, schema
  changes, or runtime behavior.
- Phase 4C-A4 records docs-only reviewer/demo/portfolio polish after A3. It
  does not unfreeze source-intake planning, approve connectors, or change
  runtime behavior.
- Phase 4C-B0 records the final Phase 4C-A4 authority sync and selects Source
  Intake / Evidence Review Layer as the next productization planning track
  after A4. It does not unpause runtime connector implementation or change
  runtime behavior.
- Phase 4C-B1 adds docs-only Source Candidate Lifecycle / Evidence Review
  Planning. It clarifies that source candidates are not accepted evidence and
  defines the original broader review-state and mapping concepts.
- Phase 4C-B2 adds docs-only Assisted Manual Source Intake / Review Workbench
  Planning. It defines the broader assisted-workbench concept without itself
  implementing runtime behavior.
- Phase 5A-A6 later selected the bounded Manual Intake candidate file-import
  contract. Phase 5A-A7 then completed, verified, fast-forward merged, and pushed
  that React-local import at material implementation
  `1ee3de4b5955a085e7612bd130a7d1c282266a02`; the current runtime baseline now
  includes bounded competitor CSV and feedback TXT/CSV import into unapproved
  Candidate rows.
- Phase 4C-C2 hardens Streamlit/CLI local project record wording and tests over
  existing metadata-only persistence surfaces. It does not change source-intake
  behavior or approve source candidates as runtime data.
- This file is a compact ChatGPT Project Sources entry point for
  source-intake and source-family feasibility planning.
- Outside the completed A1 fixed Steam News source-acquisition method, C1's
  separate identity-only twelfth operation, E3's separately explicit Wikidata
  identity-only thirteenth operation, and G11A's non-collecting aggregate identity-
  match twenty-first operation, this index records no additional collection,
  connector, crawler, candidate-URL following/validation, freshness, scoring,
  diagnostics, report/schema, backend/API, deployment, or tag behavior.
- Detailed source-family docs remain authoritative for deep review,
  source-specific implementation prompts, and future approval gates.

## How to use this file in ChatGPT Project Sources

- Use it when the web ChatGPT Project Sources budget cannot include every
  detailed planning doc.
- Upload it with `PROJECT_HANDOFF.md`, `AGENTS.md`, `README.md`, and
  `docs/architecture.md`.
- Use
  `docs/game_name_to_automatic_research_report_north_star_rebaseline_planning.md`
  for the current future product-direction discussion. Use B0 only when the
  historical guided-autonomy decomposition, review checkpoints, or original
  identity-first rationale is specifically needed.
- Add the relevant detailed source-family doc only when the next slice needs
  deep source-specific context.
- Do not upload the entire `docs/` folder by default.
- Phase 6A-A1 is the sole implemented runtime exception to the earlier
  planning-only source-intake baseline. Use its A0 contract for exact source,
  lifecycle, safety, and product-checkpoint boundaries; do not infer approval for
  another connector or endpoint.
- After Phase 4C-B1, use
  `docs/source_candidate_lifecycle_evidence_review_planning.md` for the
  candidate-to-evidence review boundary before opening deeper source-family docs.
- After Phase 4C-B2, use
  `docs/assisted_manual_source_intake_review_workbench_planning.md` for the
  broader assisted manual workbench concept and its implemented bounded subsets.
- For the implemented A7 import contract, use
  `docs/manual_intake_candidate_file_import_planning.md`; it is the authority for
  parser, mapping, File-reading, privacy, lifecycle, and acceptance boundaries.
- Backend/API boundary planning is now documented in
  `docs/backend_api_boundary_planning.md` as future service-wrapper planning
  only. It does not approve source connectors, URL fetching, source freshness
  tracking, source scoring, backend source ingestion, schema changes, or runtime
  implementation.
- Backend/API planning must stay separate from FastAPI, Docker, auth,
  deployment, source connector implementation, Streamlit load/rerun, CLI
  load/rerun, schema changes, and runtime implementation.
- Demo / reviewer / portfolio polish must not claim capabilities that are not
  implemented.

## Current runtime baseline

- Bounded, offline, manually supplied inputs.
- Hades and Trails checked-in example packs.
- Custom competitor CSV with optional `source_type` metadata.
- Player-feedback TXT or CSV with optional source metadata.
- Optional user-supplied project context fields.
- Current-analysis mock remains the default; its optional OpenAI path remains
  limited to the competitor-summary boundary.
- Current-analysis Markdown plus JSON export use public schema `3c.3`.
- G1 separately accepts only its registry-owned checked-in synthetic packet,
  projects validated `src-*` Source Records, facts, and claims in process, and
  emits current-run `automatic_research_report_v1` Markdown/JSON through CLI.
  Complete source bodies are not exported, and no G1 packet/source/report is
  persisted.
- Current exports include `analysis_trace`, `executive_snapshot`,
  `evidence_audit`, and `source_register`.
- Phase 4B-C2 adds CLI-only, explicit opt-in local persistence for completed
  `custom` runs plus `projects list`, `projects show`, and `projects delete`.
- Phase 4C-C1 adds Streamlit Custom upload-only, explicit-root local project
  record save/list/view/delete metadata for completed runs.
- Phase 4C-C2 aligns Streamlit/CLI local-records terminology and tests for
  display-safe metadata, reference-only inputs, no copied raw inputs, no
  generated snapshots, and no load/rerun behavior.
- React Manual Intake provides E5 progressive identity search over fixed C1 IGDB
  and one-call Wikidata routes, a zero-call manual path, separately controlled
  research objective, bounded ephemeral review/mapping, atomic batch entry,
  process-memory find, A7 import, and the A1 Steam News panel. F3 adds one volatile,
  whole-workspace association keyed by a monotonic local confirmation epoch:
  candidate work survives identity changes, same-title reconfirmation still needs
  explicit association, and Unbound/stale work cannot silently inherit the current
  title/objective. The analyst can explicitly reassociate, continue with approved
  Files and empty title/question, or Reset. The association is not verification or
  evidence and, with identity/objective/epoch, remains excluded from the unchanged
  single browser-local draft v1. Custom still requires a fresh successful Preview.
- The local FastAPI wrapper has exactly twenty-three operations: D1's run-scoped
  decision-context read is the tenth, A1 Steam News Source Candidate fetch is the
  eleventh, C1 IGDB identity resolution is the twelfth, Wikidata identity
  resolution is the thirteenth, G2's checked-in automatic-report catalogue and run
  are the fourteenth and fifteenth, G4's selected exact-ID IGDB game-profile
  report is the sixteenth, direct G9B is the seventeenth, and G9B.2's strict
  user-page begin/submit/cancel route is the eighteenth, G10B's direct bilingual
  player-feedback run is the nineteenth, its capability-isolated browser route is
  the twentieth, G11A aggregate identity matching is the twenty-first, G11B's
  selected exact-QID Wikidata profile report is the twenty-second, and G11C's
  combined/partial profile report is the twenty-third. E5, G3,
  G4.2.5, G9B.1, and G9B.1.1 add no operation.
- General live research still does not exist. In current analysis, A1 is the
  bounded Steam News non-evidence Source Candidate fetch. Selected-game automatic
  reports dispatch existing IGDB-only G4, Wikidata-only G11B, or combined/partial
  G11C profiles; exact-IGDB-member selection may separately use bounded G10B Steam
  player feedback. G9B remains a distinct compatibility/API path. The G1 foundation
  and G2 checked-in examples use no live source. These bounded paths add no crawler, generic scraper,
  arbitrary URL fetch, automatic source expansion or fallback, player-review,
  competitor, market, or recent-announcement research, provider reconciliation,
  source scoring or freshness, broad multi-source orchestration, or report history
  or persistence. G11B adds one exact-QID `wbgetentities` profile source; G11C
  independently reacquires IGDB and Wikidata for combined/partial publication.
- Identity-provider paths remain fixed to C1 IGDB and one-call Wikidata. Accepted
  current-analysis evidence remains normalized `cmp-*` / `fb-*`; G4/G9B Source
  Records do not change that contract. Deployment, current-analysis schema `3c.3`,
  and the automatic-report schemas remain unchanged. Historical G9B.1 planned,
  but did not implement, same-AppID age-gate classification and a manual-file
  handoff. G9B.1.1 remains the planning authority that selected a Chrome/Edge-first
  WebExtension, explicit active-tab user action, and React-mediated capsule
  transfer. G9B.2 implements that exact bounded continuation with no new source
  family, accepted-evidence scope, public schema, persistence, history, provider
  call budget, manual HTML fallback, Firefox/Safari package, or deployment.
  G9B.2.1 preserves candidate/subtree parser parity, and G9B.2.2 completes the
  remaining Python-exact attribute-whitespace observation parity without changing
  those boundaries. G9B.3.1 separately corrects the shared About parser's one-
  marker-plus-content-heading false negative with no source, operation, permission,
  provider-call, schema, or retention expansion.

## Source candidate / accepted evidence boundary

- `docs/source_candidate_lifecycle_evidence_review_planning.md` is the Phase
  4C-B1 docs-only planning layer for candidate material before it can become
  accepted evidence.
- A source candidate is raw or analyst-collected material that may be useful but
  is not yet accepted evidence.
- Accepted evidence still means material that has entered the current approved
  input path, been normalized, and received a stable `cmp-*` or `fb-*` evidence
  ID.
- Human review state may exist as a separately approved bounded React-local
  mapping state, but it remains non-evidence and is not a backend enum, public
  schema field, database record, source score, validation score, or dataset
  readiness signal.
- Mapping remains explicit and human-controlled. Manual Intake serializes only
  complete approved rows into the current competitor CSV / feedback TXT/CSV
  handoff; A7 import creates only unapproved Candidates.
- Current `source_register` remains supplied source metadata grouped on already
  normalized `cmp-*` / `fb-*` evidence; it is not a candidate registry.
- Current `evidence_audit` remains citation coverage for already validated
  analysis outputs; it is not input quality scoring, upload diagnostics,
  validation scoring, source credibility scoring, source ranking, acceptance
  scoring, or dataset readiness scoring.
- Phase 4C-B2 remains the broader assisted-workbench planning authority.
  Separately implemented bounded subsets provide ephemeral Candidate cards,
  review decisions, approved-only mapping, find, one explicit draft, and A7
  import; none creates accepted evidence, source-register rows, evidence-audit
  rows, report sections, or JSON export fields.

## Foundation docs map

- `docs/generalized_evidence_llm_automatic_report_foundation_contract.md`:
  current G1 runtime contract for checked-in packet classification, trusted
  source/fact/claim relationships, fixed reports, providers, CLI, and explicit
  no-live-source/no-history boundaries.
- `docs/phase_6g_g9b_1_steam_age_gate_redirect_classification_and_compatibility_decision.md`:
  historical G9B.1 decision-time authority for same-AppID age-gate redirect
  classification, human-completed challenge meaning, evidence limits, and
  prohibited automation/account/payment behavior. Its manual-file-only preferred
  handoff is superseded; its safety, privacy, provider-risk, and non-capability
  boundaries remain preserved.
- `docs/phase_6g_g9b_1_1_browser_assisted_steam_page_handoff_authority_amendment.md`:
  current G9B.1.1 planning authority for a Chrome/Edge-first cross-browser
  WebExtension, explicit active-tab user action, parser-preserving capsule,
  React-mediated transfer, short-lived pairing, strict future JSON route, and
  manual HTML as an optional separately gated fallback. It adds no implemented
  category, browser permission, extension, route, provider, evidence,
  persistence, history, or operation; its historical planned wording remains
  decision-time text.
- `docs/phase_6g_g9b_2_chrome_edge_webextension_assisted_user_completed_steam_product_page_handoff_contract.md`:
  current shipped runtime authority for the exact redirect classifier, process-
  memory grant/pairing, strict eighteenth operation, Chrome/Edge Manifest V3
  package, React-mediated inert capsule, browser-assisted provenance, and offline-
  only acceptance boundary.
- `docs/phase_6g_g9b_2_1_webextension_parser_candidate_parity_and_ignored_subtree_exclusion_correction.md`
  and `docs/phase_6g_g9b_2_2_python_exact_attribute_whitespace_candidate_observation_parity_correction.md`:
  sequential bounded capture corrections for candidate order/multiplicity,
  parser-ignored subtrees, and exact Python attribute-whitespace semantics. Current
  G9B.2 semantic closure requires both; neither adds an operation, permission,
  source, schema, provider request, persistence, or history.
- `docs/phase4_data_source_strategy.md`: canonical planning bridge from the
  manual research packet workflow to future source categories, collection
  modes, lifecycle, compliance boundaries, and connector prerequisites.
- `docs/source_connector_contract.md`: planning-level contract and collection
  policy for candidate connector/review fields, collection modes, human review
  states, exclusion states, evidence mapping, and future implementation
  prerequisites.
- `docs/source_connector_readiness_checklist.md`: source-specific readiness
  questions for scope, compliance, collection mode, human review, evidence
  mapping, export/schema impact, tests, documentation, and approval outcomes.
- `docs/source_compliance_casebook.md`: reusable decision patterns, compliance
  casebook examples, and a future source-family feasibility template.
- `docs/source_intake_productization_decision_checkpoint.md`: Phase 4C-B0
  docs-only A4 authority sync and Source Intake / Evidence Review Layer
  productization decision checkpoint.
- `docs/source_candidate_lifecycle_evidence_review_planning.md`: Phase 4C-B1
  docs-only source-candidate lifecycle and evidence review planning. It defines
  candidate provenance, compliance / boundary review, conceptual human review
  states, exclusion / deferral reasons, and manual mapping policy before any
  material can become accepted `cmp-*` / `fb-*` evidence.
- `docs/assisted_manual_source_intake_review_workbench_planning.md`: Phase
  4C-B2 docs-only assisted manual source intake / review workbench planning. It
  defines the broader concept and records separately implemented bounded subsets.
- `docs/manual_intake_candidate_file_import_planning.md`: historical A6 contract
  decision and current A7 implementation authority for bounded Manual Intake
  competitor CSV and feedback TXT/CSV Candidate import.

The older source-intake documents remain planning references, not runtime
configs, validators, source scoring systems, connectors, crawlers, or blanket
implementation approval. The A7 file-import plan is current contract authority
for its separately approved, bounded implementation only.

## Current A1 implementation and historical pre-approval path

- [Phase 6A-A0](contracts/sources/external_source_acquisition_steam_news_pilot_planning.md) records
  the completed **Conditional Go** planning decision and A1 contract.
- Phase 6A-A1 implements only that bounded contract: an explicit fixed public
  Steam News request, one eleventh operation, safe volatile Source Candidates,
  and metadata-only unapproved competitor Candidate draft creation.
- `docs/source_connector_preapproval_steam_store.md` remains historical authority
  for the Phase 4C-A0 public Steam/store-page pre-approval. Phase 4C-A2 paused
  that path at pre-approval; Store HTML and undocumented endpoints are not the
  selected pilot or a fallback.
- Steam Reviews require separate UGC-specific planning. A generic crawler is
  rejected for the first pilot; SteamKit, partner APIs, SteamDB, and automatic
  competitor discovery remain deferred or out of scope as recorded in A0.
- Source-acquisition runtime impact remains limited to A1. C1 later implements a
  separate identity-only path with no report/schema, provider/analyzer, accepted-
  evidence, Project Records, D1, persistence, deployment, tag, or Release change.
  The A1 checkpoint closed as Result B: retain it as one optional bounded adapter
  and hold Steam News expansion pending human validation. B0 historically
  formalized the game-name-first direction; B3/B4 completed its identity
  feasibility gate, and C1 implements only the resulting bounded confirmation
  step. G0 owns the future automatic-report north star; G1 later adds only its
  checked-in offline report foundation and changes none of these live source or
  identity runtime facts.

## Source-family decision summary

### Steam / store app pages

- Current runtime: G9B owns one exact, explicitly bound AppID/title Steam Store
  product-page GET inside the separate seventeenth limited-report operation. It
  follows no redirect, accepts no Cookie, retries zero times, projects only the
  strict allowlisted product-page structure, retains no raw HTML, and grants no
  provider permission or broad Store support.
- Current redirect behavior: direct G9B changes only the exact same-AppID age-
  check redirect matching G9B.2's pure classifier to `source_age_gate_required`
  and a five-minute grant. Every other `3xx` remains `source_redirect_rejected`;
  no redirect/body/Cookie/OpenAI stage or partial report follows.
- Historical G9B.1 selected an external-browser plus manual HTML-only direction.
  G9B.1.1 preserves its user-completed challenge, no-automation, no-Cookie/
  session/account/payment, privacy, provider-risk, and evidence boundaries while
  superseding that preferred handoff.
- Current G9B.2 compatibility runtime is a Chrome/Edge-first shared Chromium
  WebExtension with one explicit active-tab Send action, parser-preserving inert
  capsule, exact paired-GMI-React-tab transfer, memory-only pairing secret in
  React/backend, and strict JSON begin/submit/cancel stages on the sole eighteenth
  route. G9B.2.1 and G9B.2.2 together make its candidate/subtree and attribute-
  whitespace observations match the production Python parser without changing the
  capsule protocol. G9B.3.1 then corrects that shared parser to project later
  nonempty About content headings after the exact first-nonempty marker. Firefox
  and Safari packages and store distribution remain
  separately gated.
- Redirect eligibility is limited to statuses `301`, `302`, `303`, `307`, and
  `308` plus singleton bounded ASCII `Location`, exact host and safe URL, exact
  `/agecheck/app/{same_appid}/` path, and submitted-AppID equality. Only then does
  `source_age_gate_required` / `409` apply; every other `3xx` remains
  `source_redirect_rejected`, and no redirect, Cookie, body, OpenAI stage, or
  partial report follows.
- The extension has only `activeTab` and `scripting`, plus optional
  `http://127.0.0.1:5173/*` permission for the exact paired frontend. It has no
  persistent Steam host permission, `tabs`, Cookie, history, storage, network-
  observation, Native Messaging, persistent content script, or background
  capture authority.
- Manual HTML-only handoff is an optional, separately approval-gated product
  fallback. It is not primary, mandatory, or a G9B.2 closure criterion, and no
  manual-file runtime is approved here.
- Excluded behavior remains logged-in/account-state collection, Cookie/session/
  header/profile import or replay, Steam credentials, Steam Guard, payment or
  one-time-code data, automated age forms, fabricated birth dates, CAPTCHA
  solving/classification, embedded or automated browsers, proxy/region switching,
  undocumented endpoints, third-party fallback, and persisted raw page material.
- Regional or account/payment-linked age assurance remains unsupported with no
  automatic continuation. Human completion and technical capture success do not
  establish provider permission.
- Compliance questions remain open: Steam/Valve terms, Store automation and
  reuse, privacy and personalization, copyright/excerpt reuse, retention,
  attribution, regional rules, and provider permission.
- G9B.2 is shipped only as a bounded local Windows 11 Chrome/Edge development
  continuation with an isolated offline acceptance harness. It imports no Cookie,
  session, account, payment, or browser storage; retains no raw capsule; and grants
  no provider permission or live-provider acceptance. Manual HTML, Firefox, Safari,
  extension-store distribution, deployment, auth, multi-user/distributed pairing,
  and real-provider acceptance remain separately permissioned and unimplemented.

### SteamDB / third-party Steam-derived sources

- Current decision: accepted for feasibility planning only, with compliance
  review before runtime consideration. Third-party estimates require rescoping
  before any estimate-to-evidence mapping; paid dashboards require license /
  paid-data review; SteamSpy-style high-caveat estimates are deferred by
  default.
- Plausible evidence value: directional app metadata, derived store metadata,
  player-chart or concurrency observations as activity proxies, ranking or
  discovery context, price/history-like observations as time-bounded context,
  update/history-like observations as review context, third-party estimates as
  caveated context, and paid benchmark signals only after license/export
  review.
- Allowed planning material: publicly visible third-party Steam-derived pages
  or dashboards that can be manually reviewed, bounded source-labeled
  observations, and clearly labeled analyst notes.
- Excluded material: account-gated dashboards without license permission,
  private account data, paywalled material without license review, login-gated
  material, API scraping, automated crawling, full copied datasets, bulk review
  bodies, personal data, credentials, and material requiring bypassed controls.
- Likely mapping: source-backed store/catalog facts may map to competitor
  evidence after review; third-party estimates, paid benchmarks, concurrency
  observations, and review-derived rankings usually remain analyst notes or
  caveated context rather than observed market facts.
- Compliance questions: source-specific terms, robots rules, API/license terms,
  paid dashboard terms, reuse constraints, retention limits, attribution,
  dynamic values, estimate methodology, and no false precision.
- Future implementation gates: separate approval, source-specific compliance
  and license review where applicable, fake-client or fixture tests, explicit
  export/schema review, and docs updates.
- Explicit non-goals: no SteamDB support, third-party source support, crawler
  execution, source connectors, URL fetching/validation, source freshness
  tracking, source scoring, market sizing, revenue truth, report changes,
  JSON/schema changes, backend/API behavior, deployment, or tags.

### Official Steam API / SteamKit candidates

- Current decision: official Steam API candidates are accepted for feasibility
  planning only, require compliance review before runtime consideration, and
  require schema-version discussion before field/export changes. SteamKit or
  SDK/network-interoperability candidates are deferred or require rescoping
  unless a clearly authorized path exists.
- Plausible evidence value: structured official metadata, public app IDs,
  documented API field context, endpoint family names, allowed-field notes,
  rate-limit or terms caveats, and API-backed provenance where a future
  approved connector records them safely.
- Allowed planning material: documented official API metadata, official docs,
  public terms/policy/support/developer documentation, endpoint or API family
  names, clearly documented fields, public app IDs, and human-reviewed
  observations.
- Excluded material: private account data, partner-only data without explicit
  authorization, credentials, cookies, tokens, API keys, login/session data,
  purchase/billing/finance/payment data, user private data, bypassed controls,
  undocumented scraping, reverse engineering, full datasets, and retained API
  payload dumps.
- Likely mapping: source-backed official app metadata or allowed fields may map
  to competitor evidence after human review and conversion into current
  competitor CSV shape or a future approved equivalent. Feedback evidence is
  not a primary path unless a future approved API path exposes allowed bounded
  review excerpts with clear reuse rights.
- Compliance questions: official API terms, Steam/Valve terms, Steamworks or
  SDK terms, authentication and API key rules, rate limits, allowed fields,
  retention, attribution, privacy, reuse constraints, secrets handling, and
  no-bypass boundaries.
- Future implementation gates: separate runtime approval, compliance review,
  authentication/secrets design, offline fake-client or fixture tests, explicit
  CLI/Streamlit/report/schema decisions, and docs updates.
- Explicit non-goals: no official Steam API support, SteamKit support, API key
  handling, SDK dependencies, network behavior, source connectors, URL
  fetching/validation, source freshness tracking, source scoring, report
  changes, JSON/schema changes, backend/API behavior, deployment, or tags.

## Reusable decision patterns

- `Accept for feasibility planning only`: permits a docs-only source-specific
  planning slice; does not permit runtime collection, connectors, crawlers,
  URL fetching/validation, scoring, persistence, or schema changes.
- `Require compliance review before runtime consideration`: use when terms,
  robots rules, rate limits, privacy, quote reuse, retention, or access rules
  need explicit review before any implementation.
- `Require license / paid-data review`: use for paid dashboards, licensed
  datasets, paid reports, seat-restricted products, and commercial data
  vendors before any reuse, retention, or export discussion.
- `Require schema-version discussion before proceeding`: use when a proposal
  would change JSON export shape, normalized evidence fields, report sections,
  source-register meaning, evidence-audit meaning, analysis-trace meaning, or
  provider metadata.
- `Require rescoping`: use when source material, collection mode, compliance
  boundary, or mapping is too broad for safe review.
- `Defer`: use when value is plausible but compliance, access, retention,
  mapping, data quality, export impact, or testability is unclear.
- `Reject as out of scope`: use when material requires private/account-gated
  access, bypassed controls, sensitive personal data, unclear provenance,
  unsupported reuse, or capabilities outside the approved project boundary.

## Minimum Project Sources sets

Default new project web conversation:

- `PROJECT_HANDOFF.md`
- `AGENTS.md`
- `README.md`
- `docs/architecture.md`
- `docs/post_c3_persistence_productization_decision.md`
- `docs/source_intake_planning_index.md`
- `docs/game_name_to_automatic_research_report_north_star_rebaseline_planning.md`

Source-intake / connector planning:

- Default set above.
- `docs/source_intake_productization_decision_checkpoint.md` when the next
  source-intake/productization track is the discussion topic.
- `docs/game_name_first_product_north_star_autonomous_research_boundary_planning.md`
  only when B0's historical guided-autonomy decomposition, review checkpoints,
  or original rationale is the discussion topic.
- `docs/assisted_manual_source_intake_review_workbench_planning.md` when the
  assisted manual review workbench concept or B2 boundary is the discussion
  topic.
- `docs/source_connector_preapproval_steam_store.md` when the selected
  Steam/store pre-approval path is the discussion topic.
- `docs/source_connector_readiness_checklist.md`
- Relevant detailed source-family doc for the proposed track.

Steam/store source-family work:

- Default set above.
- `docs/source_connector_preapproval_steam_store.md`
- `docs/source_connector_readiness_checklist.md`
- `docs/source_family_steam_store_feasibility.md`

SteamDB / third-party source-family work:

- Default set above.
- `docs/source_connector_readiness_checklist.md`
- `docs/source_family_steamdb_third_party_feasibility.md`

Official Steam API / SteamKit work:

- Default set above.
- `docs/source_connector_readiness_checklist.md`
- `docs/source_family_steam_official_api_steamkit_feasibility.md`

Persistence/productization work:

- Default set above.
- `docs/local_project_persistence_ux_contract.md` and/or
  `docs/local_persistence_storage_design_decision.md`, depending on whether
  the next track is UX/product behavior or storage design.

Backend/API boundary planning:

- Default set above.
- `docs/backend_api_boundary_planning.md`

Report/export/acceptance work:

- Default set above.
- `docs/phase3_acceptance_framework.md`
- Optionally `docs/sample_report.md` when report structure matters.

Demo/reviewer polish:

- Default set above.
- `docs/demo_walkthrough.md`
- Screenshot asset only when the conversation needs visual reviewer context.

## Original docs retention policy

- Do not delete the detailed source-intake or source-family docs.
- This index is the preferred compact entry point after D1/D3, not a replacement
  for deep review.
- Detailed docs remain the source of truth for source-specific implementation
  prompts, future approval gates, compliance questions, mapping constraints,
  and documentation impact.
- When the next slice needs deep source-specific context, upload the relevant
  detailed doc in addition to this index.
- Do not expand Steam News or another source family beyond A1 unless human
  validation first supports that expansion and the user separately approves a
  bounded slice. G0 does not approve a crawler, Reviews, Store, generic web
  research, a source adapter, or any additional runtime. B0 is retained as
  historical planning authority and likewise grants no current runtime approval.

## Explicit non-goals

Phase 4B-D1, Phase 4B-D3, Phase 4C-A0, Phase 4C-A2, Phase 4C-A3, Phase
4C-A4, Phase 4C-B0, Phase 4C-B1, Phase 4C-B2, and this index do not add or
approve:

- Runtime source collection.
- Broader assisted manual workbench behavior beyond separately implemented
  bounded subsets.
- Source adapters or connectors.
- Crawler or scraper execution.
- Steam support.
- SteamDB support.
- Third-party source support.
- Official Steam API support.
- SteamKit support.
- API key handling.
- SDK dependencies.
- Network behavior.
- URL fetching.
- URL validation.
- Source freshness tracking.
- Source credibility scoring.
- Source ranking.
- Input quality scoring.
- Upload diagnostics.
- Validation scoring.
- Acceptance scoring.
- Dataset readiness scoring.
- Packet import.
- Packet parsing.
- Packet validation.
- Provider expansion.
- Analyzer changes.
- Report output changes.
- Markdown report changes.
- Public JSON export shape changes.
- JSON schema changes.
- Storage behavior changes.
- Streamlit load/rerun or broader persistence beyond the C1 metadata panel.
- CLI load/rerun beyond the C2 metadata commands.
- Backend/API behavior.
- Backend source ingestion.
- Backend routes.
- Concrete API endpoints.
- API request/response schemas.
- FastAPI.
- Docker.
- Deployment.
- Background jobs.
- Multi-user auth.
- Copied raw input retention.
- Generated export snapshot retention.
- Runtime/upload templates.
- Screenshots.
- Example packs.
- Tags.

Phase 4C-C2 changes only existing local-records UX wording/tests and does not
unfreeze source-intake planning or add source-candidate runtime behavior.
