# Phase 6G-G12.4B — Single-Use Same-Scope Regeneration Intent and Browser Re-Handoff

## Classification and authority

Phase 6G-G12.4B is a cross-layer bounded runtime capability. It adds backend-owned regeneration authority, a metadata-v2-only public action, one process-memory single-use intent, five direct report-family dispatches, two browser-assisted re-handoff dispatches, and a React Recent reports workflow. It adds no source family, report schema, arbitrary refinement, persistence model, retention expansion, deployment, authentication, or multi-user behavior.

The starting pushed-main authority is commit `c22e67b09cc821b490d60150281df7999dd55245`, tree `164598980699fda70ad993ad3eb88cc46167e7ee`, with sole parent `9254f1e8f5f7b4af3f718bfe037bc30ab3585ce6`. That baseline has 26 FastAPI method/path operations, 26 health capabilities, public report identifiers `3c.3`, `automatic_research_report_v1`, `general_game_report_v1`, and `selected_igdb_wikidata_research_report_v1`, plus G12.1–G12.3 latest-five history and G12.4A metadata/lineage v2 foundations. The fixed v0.9 annotated tag and GitHub Release remain unchanged and do not gain this post-v0.9 capability.

G12.4A remains the authority for seven strict private regeneration descriptors, descriptor-only scope hashing, exact metadata-v1 readability, metadata/lineage v2 on new saves, active-parent requirements, and exact operation/family/descriptor/scope matching. G12.4B makes that private foundation actionable without exposing descriptor bodies or hashes.

## Predecessor and manual-acceptance alignment

The committed G10B.1.6C.1 weak-machine timing allowances were explicitly authorized during execution. The existing 5,000 ms catalogue and bounded lazy-navigation query waits, 10,000 ms owning-test budget, earlier bounded 15,000 ms Custom Analysis wait, and relevant 60,000 ms integration describe budget are lawful existing authority. G12.4B preserves them without adding a timeout, wait, retry, worker, pool, file-parallelism, skip, assertion reduction, or global configuration change. G10B.1.6C.1 is cleanly closed; G10B.1.6C.1.1 is neither required nor implemented.

The retained sanitized manual evidence is limited to one user-controlled browser-assisted run: six Source Records were present; the English and Simplified-Chinese pairs were collected; Simplified-Chinese positive and negative facts were published; one cross-language fact was published and eligible for primary selection; one type-correct mismatched Simplified-Chinese negative item was omitted item-locally; review fact trust filtering also occurred; and lawful surviving facts remained publishable. Raw review text and reviewer identity were not retained. This closes the observed missing-Simplified-Chinese-review problem for that run only. It is a single user-controlled, non-provider-wide, non-representative, non-independent run—not all-game bilingual acceptance or general source-quality proof.

## Exact user story

The user opens one active eligible metadata-v2 report from Saved work → Recent reports and activates **Regenerate same scope**. After an explicit fresh-work confirmation, the backend revalidates the active v2 parent, reads the private descriptor, and creates one bounded, expiring, single-use regeneration intent. Direct families reacquire every source freshly; browser-assisted families instead create one brand-new explicit WebExtension handoff. Successful generation creates a new report ID. Successful history capture creates one metadata-v2, lineage-v2 `rerun_same_scope` child. The parent remains immutable, the fresh response is immediately reviewable as a distinct current response, and saved history changes are shown only after an explicit Refresh.

The user cannot edit identity, title, source family, requested language, provider membership, Steam binding, source count, analyst question, or refinement note through this flow.

## Eligibility

History detail adds exactly one safe top-level field:

```json
{
  "regeneration_eligibility": {
    "status": "available | legacy_unavailable | cleanup_pending",
    "execution_kind": "direct | browser_assisted | null"
  }
}
```

Metadata v2 with no cleanup pending is `available`; its execution kind is backend-derived from the private descriptor and report family. Metadata v1 is proactively `legacy_unavailable`. Cleanup pending overrides both versions and disables intent creation until an explicit later refresh observes normal history reconciliation. History list responses remain unchanged.

The public projection never exposes a descriptor class or body, metadata version, scope hash, browser private context, pairing token, or storage path.

## Single-use intent lifecycle

One app-instance-owned coordinator is thread-safe, clock-injectable, random-source-injectable for tests, and free of filesystem, network, provider, or model I/O. Each identifier is 32 cryptographically random bytes encoded as 43 URL-safe base64 characters without padding. Identifiers are non-representable and remain only in bounded process memory and a React ref until use.

The fixed lifecycle is:

- 10-minute TTL;
- at most 32 active intents process-wide;
- at most one active intent for each parent report;
- bounded, expiry-cleaned replay tombstones with a total bounded ledger;
- `active`, `consumed`, `expired`, and `cancelled` terminal semantics;
- process restart invalidates every intent;
- no reactivation, reconstruction, retry, polling, queue, or cross-process sharing.

An intent privately binds the parent report ID, exact generation operation, exact report family, exact descriptor, descriptor-derived scope hash, execution kind, optional browser capability, issued time, and expiry. Execution re-reads the active parent and requires equality of the parent, operation, family, descriptor object, scope hash, execution kind, and applicable browser capability. Hash equality alone is insufficient. A wrong endpoint or capability fails without consuming an otherwise valid intent; a correct execution consumes it atomically before the first source/provider/model call.

Intent creation performs only history validation, private descriptor retrieval and equality checks, in-memory allocation, and safe response projection. It performs no source/provider/model call, report generation, history write, Project Records write, or browser pairing.

## API and capability delta

G12.4B adds exactly four query-free, strict, `Cache-Control: no-store` operations:

```text
POST /api/research-reports/history/{report_id}/regeneration-intents
POST /api/research-reports/regeneration-intents/run
POST /api/research-reports/regeneration-intents/igdb-steam-store-profile/user-page
POST /api/research-reports/regeneration-intents/igdb-steam-store-player-feedback/user-page
```

It adds exactly four health capabilities:

```text
research_report_regeneration_intent_create
research_report_regeneration_direct_run
research_report_regeneration_steam_store_browser_rehandoff
research_report_regeneration_player_feedback_browser_rehandoff
```

The final inventory is exactly 30 FastAPI method/path operations and 30 health capabilities. Existing selected-report routes and response operation discriminants remain unchanged.

## Direct reconstruction and dispatch

Deterministic Python is the sole inverse reconstruction owner for all seven descriptors. Rebuilding a request and then rebuilding its descriptor must produce exact descriptor object equality; combined provider-member order, selected identity, requested language, Steam binding, title, and research-object revision remain exact.

The direct endpoint dispatches only these existing report families after atomic intent consumption and current parent revalidation:

```text
IGDB game profile
Wikidata game profile
IGDB + Wikidata conflict-aware profile
IGDB + Steam Store direct profile
IGDB + Steam player-feedback direct report
```

Each path reuses its existing source acquisition, projection, provider preflight, report core, validation, result projection, warning order, age assurance, and shared report-run guard. A direct age-gate failure remains direct; it does not fall back to browser assistance or create an ordinary-route pairing.

## Browser re-handoff

The two browser families consume the intent through their dedicated capability endpoint and create a new pairing, token, nonce, expiry, and browser-capture context. They never reuse the parent run’s pairing or captured page. Four state domains remain isolated: ordinary Steam Store, ordinary player feedback, regeneration Steam Store, and regeneration player feedback. No pairing crosses domains or capabilities.

The backend privately retains the parent and exact regeneration binding next to the new pairing. Submit accepts only the existing strict WebExtension capsule fields plus the fresh pairing proof; it accepts no regeneration intent ID. Parent deletion or descriptor drift before capture fails stale with zero report work. Parent deletion after generation has begun may still return the valid current response, but history capture becomes `save_failed`, the existing capture warning remains last, and no rootless child is saved. Cancel and expiry are terminal and replay-safe.

## History, lineage, and source variability

A durable regenerated child is a new immutable four-file bundle under the unchanged global latest-five policy. It uses metadata version 2, lineage version 2, `refinement_kind = rerun_same_scope`, the original active parent ID, `generation_number = parent + 1`, and the same descriptor-derived scope hash. The parent is never rewritten or reactivated. History capture failure never destroys the valid current response.

Prior outcomes are not scope. A combined parent that previously produced only one available member still regenerates the original ordered two-member request. Player-feedback parents with 2, 4, or 6 Source Records regenerate the same IGDB + Steam + fixed English/Simplified-Chinese request. Collected/unavailable pair outcomes, item omissions, trust filtering, warnings, failures, claims, prose, provider responses, timestamps, and prior report IDs are not copied into the request; fresh availability and content may differ.

## React Recent reports workflow

The nested-lazy Recent reports detail owns the action and regeneration modules. Opening Saved work or the Recent reports overview performs no regeneration request. An available v2 detail explains the exact saved scope, fresh reacquisition, possible availability/content change, configured provider/model path and possible cost, new report ID, and immutable parent. Legacy and cleanup-pending details provide proactive request-free guidance.

The confirmation dialog states all fresh-work consequences. Cancel sends no request, changes no regeneration state, and restores the exact opener. Confirm creates exactly one intent and disables duplicate submission. Explicit states cover intent creation, direct execution, browser preparation, extension wait, capture receipt, browser generation, completion, failure, expiry, replay, stale parent, unavailable parent, and cancellation. There is no automatic retry or polling.

A successful response is rendered through the existing `AutomaticResearchReportResult` owner with the unique `saved-report-regeneration-current` prefix and a distinct current-response label. Report, Evidence, Markdown, JSON, claim inspection, section navigation, top-finding round trips, capture status, and current-response downloads remain available. Completion scrolls the stable result surface once and focuses its heading once. A failed same-parent retry retains a compatible prior current result; selecting another parent clears it. A settled result may survive explicit history Refresh even if the old parent is evicted, and no child is automatically read or opened.

Browser intent and pairing secrets remain refs. The hidden marker contains only the existing safe pairing fields. Exact source, origin, protocol, nonce, AppID, and revision message validation remains authoritative. The workflow mutates no URL, browser history, localStorage, sessionStorage, IndexedDB, or service-worker storage.

## Privacy and retention

No public response, history bundle, marker, error, log, UI, screenshot, report, Project Record, or browser storage receives a private descriptor, scope hash, intent secret, pairing token, raw page, raw review, reviewer identity, provider/model payload, credential, environment value, or storage root. Existing report privacy and current-response retention boundaries remain unchanged.

## Verification authority

Delivery requires credential-free, offline verification: Ruff format/lint; strict mypy; focused and full pytest under clean and exact seven-variable-hostile environments; exact 30/30 inventory; canonical offline CLI clean/hostile runs; schema, hash, v1/v2, privacy, and static checks; frontend typecheck, focused owners, all automatic-report owners, one canonical default-parallel full Vitest run, build, and programmatic chunk ownership inspection; unchanged WebExtension typecheck/test/build/test-build and reproduction; synthetic loopback browser acceptance; and user-assisted real Chrome at exactly 200% with observed zoom/DPR/CSS geometry, clean console, exact network ledger, focus, reflow, and storage invariants.

Native Windows Save As, live providers, provider consoles, live credentials, Docker, deployment, authentication, multi-user operation, external security scanning, performance/load testing, and a user-controlled live regeneration are omitted—not passed.

## Non-goals and delivery

G12.4B adds no arbitrary refinement, source expansion, schema migration, v1 upgrade, new history root, new retention rule, bulk regeneration, comparison, scheduling, persistence for intents or pairings, background cleanup, fallback, retry, queue, WebExtension production protocol/permission change, dependency/lock change, or G12.5 capability.

The approved delivery path is direct fast-forward only: local feature branch → material commit → fast-forward local `main` → first push → compact `PROJECT_HANDOFF.md` and milestone-history status correction → second push → native Git and GitHub read-back. No pull request or remote feature branch is created. No tag or GitHub Release action is part of the slice.
