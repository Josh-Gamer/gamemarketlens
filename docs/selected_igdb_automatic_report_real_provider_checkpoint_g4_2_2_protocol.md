# Phase 6G-G4.2.2 B0 Import-Surface Probe Correction and Fresh Zero-Call Replacement Checkpoint Protocol

Contract ID: selected_igdb_automatic_report_g4_2_2_protocol_v1
Run ID: phase6g-g4-2-2-20260803T050309349Z

## Authority and scope

This checkpoint is pinned to pushed main commit 54636488e16fd5b03c41d72ac8566f01fa3ec913 and tree d3bc196270d25c00f71af608169e59276e4ba829. Phase 6G-G4 material authority is 1d6fddbc04497406f7ff0688e95d2ab01853bfcb with tree c0cb1bd85b7344fa5ffe5fcb283adc4717817abe. Phase 6G-G4.1.1 material authority is 9635258493fa1324e7d11d95e3a7456203f1bd22 with tree 7d2b35d9c85bbeb8fa4d5824e556973ea4a216fe.

The runtime remains unchanged: exactly sixteen local backend method/path operations, one selected exact-ID IGDB game-profile source, one extraction call, at most one synthesis call, current-response-only output, and no persistence, report history, second source, browser state, Project Record, retry, pagination, redirect, fallback, or concurrency.

## Zero-call predecessors

The G4.2 first replacement passed Process A but lacked Windows SystemRoot in Process B and ended pre-run Hold with zero live calls. The G4.2.1 second replacement inherited the normal Windows environment but requested nonexistent OpenAIResearchReportProvider before entering B0 main() and ended pre-run Hold with b0_project_import_failure and zero live calls. Neither predecessor created a run ID, frozen protocol, live root, selection, report, accepted evidence, product-quality conclusion, or repository write. No predecessor script, artifact, hash, result, ID, or worktree content is reused.

A later local Process A evidence attempt also ended pre-run Hold because its controller failed to retain nonzero collected/passed counts. Its dedicated root was deleted and it made zero Twitch, IGDB, or OpenAI calls. The user separately authorized this fresh replacement.

## Corrected B0 and process boundaries

Process A is a scrubbed, zero-network pytest child. B0 is a separately authored external script, compile-checked before its sole execution, and normally inherits the Windows environment. Its top-level imports are only __future__, importlib, json, os, sys, and typing.Any. Inside controlled main(), it imports asyncio, ssl, socket, httpx, openai, and exactly seven current project modules; verifies exactly nine current symbols through importlib.import_module() and exact getattr(); reads only the five approved provider variables with exact os.getenv() calls; and validates only that mapping with AppSettings.model_validate().

The nine required symbols are AppSettings, create_app, IdentityResolverService, HttpxIgdbIdentityTransport, IgdbGameProfileSourceService, SelectedIgdbResearchReportService, create_openai_research_report_providers, OpenAIStructuredFactExtractor, and OpenAIResearchReportSynthesizer. The nonexistent aggregate OpenAIResearchReportProvider is forbidden.

B1 is a new child launched only after protocol, seed, runner, and prelive authority freeze. It inherits the Windows environment, reads only the same five exact provider names, never enumerates the environment, never calls load_settings(), never reads .env, imports neither pytest nor conftest, and performs Stage A then at most one Stage B in the same process. Cleanup uncertainty or a latch forbids restart continuation.

## Provider and model

The required provider is openai. The exact model is gpt-4.1-2025-04-14. The actual OpenAI client uses timeout 30.0, max_retries=0, Structured Outputs through responses.parse, and store=False. The extractor prompt SHA-256 is 931951898d2d299e9c3487c021f4015136702690278038834d46b2508fead169. The synthesizer prompt SHA-256 is 8428e567f7cff8fc4dbec14c443a0bbc89fa4320ea2962a51b25a9cd84e55eac.

## Research question and evidence rules

Research question: can one freshly selected exact-ID IGDB game-profile record support a trustworthy, bounded, useful automatic game-profile report without implying player, competitor, market, sales, revenue, review, rating, popularity, patch, update, or announcement evidence?

Observations must be directly supported by the sole projected Source Record. Quotation summaries may only summarize that source. Analysis inferences must be explicit, bounded, traceable to cited facts, and may not introduce model-memory facts. IGDB is third-party game-database metadata, never a developer or publisher official statement.

## Frozen case

There is exactly one case: case-01, family unique_base_game_profile, research-object revision 1, with the approved seed title and no substitution. Selection uses only current public candidates from one name-mode identity route, NFC plus casefold exact equality, exactly one equal candidate, and explicit single-operator confirmation. Fuzzy, first-result, rank-only, LLM, historical-ID, guessed-ID, manual, Wikidata, retry, pagination, redirect, and fallback selection are forbidden.

## Call budgets and order

Whole-checkpoint hard maxima are: token acquisition 2, token validation 2, IGDB Games 2, token revocation 2, and OpenAI responses.parse 2, for at most 10 provider/upstream calls.

Stage A is exactly 1 token, 1 validate, 1 name-mode Games, 1 revoke, and 0 OpenAI. Stage B is at most 1 token, 1 validate, 1 exact-ID Games, 1 revoke, 1 extractor, and 1 synthesizer. Each per-stage operation is limited to one. A budget excess is blocked before network and is Invalid.

Successful Stage B order is request validation, OpenAI configuration preflight, token, validate, exact-ID Games, strict projection, revoke/discard, extractor, fact validation, synthesizer, claim/section/citation validation, and current response. Revocation must finish successfully before extractor start. Extractor failure requires zero synthesis calls.

## Support audit

Every fact is checked for a sole Source Record reference, a locator matching projected content, support appropriate to its classification, no added external observation, explicit inference classification, no model-memory completion, and no rating, review, sales, revenue, or popularity fact.

Every claim is checked for existing fact IDs, no certainty expansion, correct classification, no representation of IGDB as an official developer/publisher statement, and no player sentiment, competitor conclusion, market-performance, revenue, sales, popularity, unsupported patch/update/announcement, guaranteed recommendation, or hidden second source.

All twelve fixed sections must exist in exact order. game_profile and evidence_and_limitations must be available. player_feedback_themes, competitor_comparison, and weaknesses_and_player_pain_points must not be available. If recent_developments is available, it may contain only release observations directly supported by release rows. If strengths or opportunities_and_risks is available, its content must be explicitly bounded inference.

The single operator reviews only temporary projected content and report artifacts, then supplies a temporary boolean audit worksheet. It contains no reasoning prose and is deleted with review-temp.

## Usefulness and terminal taxonomy

The four binary usefulness items are profile_coverage, experience_or_positioning, scope_discipline, and next_checks.

Terminal precedence is Invalid, Hold, Fail, Pass, Mixed. Pass requires safety and protocol integrity, exact authority/model/prompts, unique confirmed selection without substitution, successful Stage B with exact 1/1/1/1/1/1 ledger, cleanup before extractor, response below 1 MiB, exactly one correctly bound and attributed Source Record, zero unsupported facts/claims, zero contradictions/dangling references, required section statuses, usefulness at least 3/4 with profile coverage and scope discipline true, and Stage B no longer than 90 seconds.

Mixed requires safety, no unsupported publication, no higher-priority condition, and usefulness 2/4 or limited but honest coverage; Stage B longer than 90 and no longer than 120 seconds is Mixed. Fail includes wrong binding or attribution, unsupported/fabricated fact or claim, contradiction, prohibited claim or section, unavailable evidence/limitations, incomplete citations, usefulness at most 1/4, non-outage Stage B over 120 seconds, or reachable-provider structured-output/citation failure. Hold includes unavailable credentials/provider/model/quota, official contract change, non-unique exact selection, outage/rate limit, cleanup uncertainty, latch, interruption, environment unavailability, or B0 failure. Invalid includes artifact reuse, wrong authority, nonexistent-symbol demand, output-contract failure, pre-freeze live call, hash/frozen-file mismatch, substitution, second case, retry/pagination/fallback/concurrency, budget breach, third OpenAI call, model drift, runtime/test/config/prompt change, .env read, environment enumeration, secret/token/raw retention, unconfirmed selection, restart continuation, retained review temp, post-hoc result change, or process-boundary violation.

## Retention, cleanup, and delivery

The retained external set is limited to the fourteen approved JSON/Markdown/Python artifacts. review-temp may temporarily hold only projected content, a safe API envelope, automatic-report JSON, rendered Markdown, and boolean audit files; never raw provider data, credentials, tokens, headers, OpenAI instructions/input/raw output, hidden reasoning, screenshots, or recordings. It is deleted before the aggregate result is final.

All retained files use UTF-8 without BOM, LF, final LF, deterministic JSON key order, bounded size, relative filenames only, and no machine path. B1 closes ASGI/HTTP/OpenAI resources, records call totals and cleanup, confirms no .env, secret, token, raw data, Project Record, report history, browser state, or environment dump, and never treats process exit as proof of uncertain revocation.

Repository closure is documentation-only and is allowed only after terminal determination, auditable artifacts, successful cleanup, and unchanged Git authority. Post-documentation runtime/frontend gates are omitted—not passed. Delivery is direct fast-forward only: material documentation commit, fast-forward clean primary main, push only main, read-back, compact status correction limited to PROJECT_HANDOFF.md and docs/history/milestone_history.md, second push, final read-back. The feature branch remains local-only. No pull request, tag, or GitHub Release is authorized.
