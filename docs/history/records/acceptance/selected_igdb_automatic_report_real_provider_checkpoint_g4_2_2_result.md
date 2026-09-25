# Phase 6G-G4.2.2 Real-Provider Checkpoint Result

## Outcome

**Fail — the Stage B exact-ID response failed the shipped strict source projection.**

The exact terminal trigger is `stage_b_source_response_invalid`. Stage A produced
exactly one NFC-plus-casefold-equal public candidate and the single operator
explicitly confirmed it without substitution. Stage B completed its sole
credential lifecycle with trusted HTTP 2xx results and confirmed revocation, but
the current exact-ID Games response did not pass the shipped G4 source projection.
The route failed closed before publication and before either OpenAI stage.

This is single-operator real-provider product-proxy evidence with all five required
limitations: single-case, one-source, one-run, non-human, and non-representative.
It is not human-user validation, production acceptance, provider-wide validation,
market-research validation, or causal productivity evidence. It does not measure
report quality because no report was produced.

## Frozen authority

| Authority | Identity |
| --- | --- |
| Contract | `selected_igdb_automatic_report_g4_2_2_result_v1` |
| Run | `phase6g-g4-2-2-20260803T050309349Z` |
| Pushed `main` | `54636488e16fd5b03c41d72ac8566f01fa3ec913` |
| Pushed-main tree | `d3bc196270d25c00f71af608169e59276e4ba829` |
| G4 material | `1d6fddbc04497406f7ff0688e95d2ab01853bfcb` |
| G4 material tree | `c0cb1bd85b7344fa5ffe5fcb283adc4717817abe` |
| G4.1.1 material | `9635258493fa1324e7d11d95e3a7456203f1bd22` |
| G4.1.1 material tree | `7d2b35d9c85bbeb8fa4d5824e556973ea4a216fe` |
| API authority | exactly 16 method/path operations |
| Provider/model | `openai` / `gpt-4.1-2025-04-14` |
| Fact-extractor prompt SHA-256 | `931951898d2d299e9c3487c021f4015136702690278038834d46b2508fead169` |
| Report-synthesizer prompt SHA-256 | `8428e567f7cff8fc4dbec14c443a0bbc89fa4320ea2962a51b25a9cd84e55eac` |

The frozen [checkpoint protocol](../../../contracts/sources/selected_igdb_automatic_report_real_provider_checkpoint_g4_2_2_protocol.md)
is the byte-for-byte repository copy of the external protocol. Its SHA-256 is
`c6003a52eb7b1d2dbdc346b8165954c2615179d200d0ac543f2e07016a45c303`.
The seed, runner, and pre-live authority SHA-256 values are respectively
`fcf50e60b57f874e58c95fdd52598b873fb5600d9b6c38a6e4ddcf8de2080579`,
`cbc3ce879627dcc555ddc1b576195814f410172d7228ae3417aacfb1c060b3b6`, and
`67261fda65e8544040131ed2b5c9b0e7945e33f9e307eac5c745738abc27bdbe`.
All frozen hashes and Git authority were rechecked before Stage B.

Relevant Git blobs remained:

- G4 contract: `e3a7d0a1bb72e4fcf0bb68b4e5c9f8562d7ffb22`
- FastAPI app: `0d8bb3ce9bc94b497256338b09e8f4114ce19d05`
- selected-report service: `68784220d2db2602973a34a5e9c7c804618e6725`
- IGDB source: `23d72a762bdbd01aa262a5a4e570e54a16dd6fae`
- OpenAI factory: `c254d36164a247772c38bf56f5bc663500d6ee05`
- OpenAI provider: `3811ab53d3f3f26e4c926ecd7749b130dc79db51`

## Zero-call predecessors

Two historical predecessor replacements remained pre-run Hold with zero live
calls. G4.2 lacked the required Windows bootstrap environment in Process B.
G4.2.1 inherited the normal environment but requested the nonexistent
`OpenAIResearchReportProvider` before entering its controlled B0 `main()`. Neither
created a run ID, frozen live authority, candidate, report, accepted evidence,
product-quality conclusion, or repository write.

A later local Process A evidence attempt also ended pre-run Hold because its
controller did not retain nonzero collected/passed counts. Its dedicated root was
deleted and it made zero Twitch, IGDB, or OpenAI calls. This fresh replacement
reused none of those scripts, artifacts, hashes, results, IDs, or observations.

## Offline, bootstrap, and official gates

The fresh scrubbed Process A focused gate collected and passed 57 tests, and the
full gate collected and passed 849 tests. Both exit codes were 0; warnings,
network-guard triggers, and real-OpenAI-construction triggers were all 0. All seven
provider settings were absent before collection, `.env` was absent, and the
repository remained clean.

The newly authored B0 script passed its sole compile-only gate with empty stdout
and stderr, no retained compile cache, and zero worktree `.pyc` outside `.venv`.
Its inherited-environment execution emitted exactly one safe JSON object, used no
network client or provider operation, and verified these exact current symbols:

- `AppSettings`
- `create_app`
- `IdentityResolverService`
- `HttpxIgdbIdentityTransport`
- `IgdbGameProfileSourceService`
- `SelectedIgdbResearchReportService`
- `create_openai_research_report_providers`
- `OpenAIStructuredFactExtractor`
- `OpenAIResearchReportSynthesizer`

The five approved provider-setting presence booleans were all true. The typed
provider and model were `openai` and `gpt-4.1-2025-04-14`. The separate frozen
runner also passed its sole compile-only gate with empty stdout/stderr and no
retained external cache.

Official IGDB, Twitch, and OpenAI primary documentation was re-reviewed before B0
and before any live call. The review covered authentication, token validation and
revocation, Games and exact-ID querying, current requested fields, request limits,
attribution and reuse, the exact model snapshot, Responses API, Structured
Outputs, `store=False`, key guidance, and rate/access wording. The safe review
record detected no material contract change.

## Live call ledger

| Stage | Token | Validate | Games | Revoke | Extract | Synthesize |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A — identity selection | 1 | 1 | 1 | 1 | 0 | 0 |
| B — exact-ID report source | 1 | 1 | 1 | 1 | 0 | 0 |
| Total | 2 | 2 | 2 | 2 | 0 | 0 |

All eight upstream identity calls returned HTTP 2xx. Both revocations recorded
`cleanup_success = true`. Stage A completed in 7,271.848 ms. Stage B completed in
6,460.710 ms and returned a 194-byte safe error envelope. The global 10-call
budget was not exceeded; no retry, pagination, redirect, fallback, second source,
second case, concurrency, or process restart occurred.

The Stage B order reached token acquisition, validation, the sole exact-ID Games
request, strict projection, and confirmed revocation. Projection failed, so the
cleanup-before-LLM boundary held and the OpenAI fact-extraction and report-
synthesis counts remained exactly zero.

## Report, support-audit, and usefulness metrics

No Source Record, report, fact, claim, citation, rendered Markdown, JSON report,
or current report response was published. Consequently:

- fact count and claim count are unavailable rather than accepted zeros;
- fact/claim support-audit rows are 0 because there was nothing publishable to
  audit;
- the twelve-section status contract was not evaluated against a report;
- the four usefulness booleans and total were not scored;
- no report-quality, usefulness, citation-integrity, or section-coverage
  conclusion is established.

The negative result is narrower: this one current real exact-ID response could not
pass the delivered strict G4 source projection. The checkpoint does not identify
or authorize a compatibility fix, provider-field change, relaxed validation,
retry, replacement case, or rerun.

## Privacy, retention, and cleanup

The ASGI/HTTP and OpenAI clients closed, both tokens had confirmed revocation, and
`review-temp` was deleted. The retained files contain no credential value, token,
header, raw Twitch/IGDB/OpenAI request or response, OpenAI instruction/input/output,
source content, report prose, environment dump, private machine path, screenshot,
or hidden reasoning. `.env` was not accessed, the environment was not enumerated,
and no Project Record, report history, browser state, source snapshot, or
persistence entry was created.

The repository-external artifact inventory contains 14 retained files. Their
exact byte counts and SHA-256 values are:

| Artifact | Bytes | SHA-256 |
| --- | ---: | --- |
| `aggregate_result_v1.json` | 1,764 | `fbeae278ba6284888e779e6502eb78a422f87a5af1b8e6d00e997bf99369a8dd` |
| `artifact_inventory_v1.json` | 4,237 | `f26aedffc26b793c49b61b0881f3c905244a880e7b2c5d7c7a7ccf2aa7a9132f` |
| `bootstrap_probe_v1.json` | 1,019 | `d1cbb9d0da40019c2ebd2dee483557c73517d9457248f4d2a6f253af7257f6b3` |
| `call_ledger_v1.json` | 2,894 | `2d02797a38384c5a47891f38f6d462f32acd31cc59ef42402890db3370ab7184` |
| `case_metrics_v1.json` | 601 | `f3acf10e5fe5eace456a6a33c7a9453f992d4464e2dadc1166a10bb5ba27b722` |
| `checkpoint_runner_v1.py` | 40,308 | `cbc3ce879627dcc555ddc1b576195814f410172d7228ae3417aacfb1c060b3b6` |
| `cleanup_audit_v1.json` | 496 | `b5765999739a36c3b5527cec6fdada273df8e463f102046abd275a3175556e91` |
| `live_authority_v1.json` | 1,260 | `37676713720f9b92c834bf098bf04c61011685f70c09b183875963dee708fcd9` |
| `official_review_v1.json` | 731 | `7765a4027ef5aef3840f707960e214af87e702dd061f50a7505db844faa9566d` |
| `offline_gate_v1.json` | 620 | `78b02d64ef4eb5e94cb2af5743a5686154f471481a2072dd9416d3f2f4d73ea2` |
| `prelive_authority_v1.json` | 2,870 | `67261fda65e8544040131ed2b5c9b0e7945e33f9e307eac5c745738abc27bdbe` |
| `protocol_v1.md` | 10,395 | `c6003a52eb7b1d2dbdc346b8165954c2615179d200d0ac543f2e07016a45c303` |
| `seed_manifest_v1.json` | 503 | `fcf50e60b57f874e58c95fdd52598b873fb5600d9b6c38a6e4ddcf8de2080579` |
| `selection_manifest_v1.json` | 489 | `8590f2b17300b8b5ddb5dbb8b7627c055a628cf82ec3f7a13e0dbaa5ef1e0b14` |

The inventory lists the other 13 retained artifacts because a file cannot contain
its own stable byte/hash row. Its own identity is recorded above from independent
post-finalization read-back.

## Product and repository consequence

G4.2.2 closes as a safe, auditable **Fail**, not a Hold, Invalid, Pass, or Mixed.
It adds no runtime capability and does not change the exact sixteen-operation API,
public schema `3c.3`, automatic-report schema, source/query/field contract, prompts,
model, evidence semantics, retention, or current-response boundaries. D1 remains
**Valid Fail — quality thresholds failed**, and C1 remains experimental or an
optional bounded helper rather than the primary happy path.

A diagnostic, projection-compatibility investigation, remediation, provider-field
change, replacement attempt, rerun, or broader provider decision requires a
separately approved product-direction slice. The next eligible decision is a
read-only review of whether this single-case projection failure justifies a narrow
compatibility diagnostic; it is not automatic approval to alter production or
consume another live attempt.

This material closure is documentation-only. Post-documentation runtime and
frontend gates are omitted—not passed. Material commit and direct-fast-forward
push facts are intentionally recorded only after verified delivery through the
compact two-file status correction. No pull request, tag, or GitHub Release is
part of this checkpoint.
