# Phase 6G-G18M — Bounded Durable Research Cost Admission and Settlement

Status: R1 runtime, local/task-PG and bounded synthetic browser acceptance are
complete. Material CI and automatic-deployment outcomes require post-push read-back;
actual delivery status belongs in PROJECT_HANDOFF and milestone history.
Starting B: `67a554fef366674eff3593774e6c15c1a40a7faf`, tree
`e062e28b1e36685b164d9bffa30957cca285e19c`, sole parent
`afb5d7e7bd81e77c6355f4847391ceeb1469443e`. Native/direct/GitHub agree.

## Scope and explicit old-catalog exception

The user approved runtime, minimal migration, synthetic isolated task-PG acceptance
and direct fast-forward main-only delivery. R1 is not a docs-only freeze. Render
research remains the fixed 503; no environment flag can open it in this slice.
No real Neon migration/write, provider call, credential access, account/login/mail,
cloud configuration, manual deployment, PR, remote feature, tag or Release is allowed.

The user explicitly accepted this compatibility exception after task-PG evidence:
old `g17aj0013` application roles cannot SELECT the Alembic revision row. The new
application may preserve shell/session startup by exact old catalog/permission
matching and must refuse durable research there. The old revision row itself is
not observable and cannot be verified. This is not claimed as rejection of an
independently changed old revision row. The new `g18m0014` catalog must instead
match exact structure/permissions and the restricted revision function must return
exactly `g18m0014`; unknown/new/mixed states are rejected. No Neon grant was changed
to resolve this exception.

## Execution and persistence owners

`bff_direct_research_http` supplies the verified session owner to the existing
direct runtime. Regeneration and browser submit reuse their existing continuation
runtime and single-use/purpose/parent/AppID claims. A per-operation client facade
wraps the existing extraction/synthesis providers, preserving the report executor,
`await_owned`, worker settlement, source services and publication ownership.
`BffResearchAdmission` remains transient rate limiting only. PostgreSQL/UoW owns
cross-process budget and execution occupancy. No local/legacy/CLI cost dependency
is introduced and protected composition never falls back to those paths.

The frozen operation reserves both stages before model dispatch. Short transactions
lock global control then owner allowance and atomically preserve both invariants:
settled units + held/unknown units + new reservation <= the corresponding limit.
No database row lock spans provider IO. Every stage requires a committed one-use
permit. Unknown reserve/dispatch commit acknowledgement cannot start a model call.
There are no ledger-triggered provider retries, SDK retries, redirects, model
fallbacks or background execution. The provider/PG boundary is not exactly-once.

Verified usage settles before response parsing and report publication. Missing,
contradictory or unsupported usage retains the whole stage reservation. A durable
close fences future dispatch before releasing only still-reserved stages. A
possibly dispatched stage retains money and execution occupancy; crash, cancellation,
TTL, restart or a failed report is not refund evidence. Identical stable-operation
settlement replay can reconcile acknowledgement loss without another model request.
Author kill linearizes on the same global row and blocks new reserves/stage permits;
already granted permits or in-flight requests may still complete and settle.

## Actual call bounds

Existing fake-transport tests establish IGDB token acquisition, validation, one
query and revocation (up to 4 HTTP attempts); Wikidata search plus one optional
entity-enrichment batch (up to 2), and exact profile plus one linked-label batch
(up to 2). Steam Store is one GET. Feedback is one GET for each of the four
English/Simplified-Chinese and positive/negative strata, with no pagination.
Logical requests/HTTP attempts are separate from model calls and reports.

| User operation | Maximum backend source HTTP attempts | Model logical calls / attempts |
| --- | ---: | ---: |
| Search, IGDB plus Wikidata | 6 | 0 / 0 |
| IGDB direct or regeneration | 4 | 2 / 2 |
| Wikidata direct or regeneration | 2 | 2 / 2 |
| Combined direct or regeneration | 6 | 2 / 2 |
| Steam Store direct or regeneration | 5 | 2 / 2 |
| Steam feedback direct or regeneration | 9 | 2 / 2 |
| Steam browser begin/cancel, create intent | 0 | 0 / 0 |
| Age-gated initial Steam request | 5 | 0 / 0 |
| Browser Store submit or regeneration | 4 | 2 / 2 |
| Browser feedback submit or regeneration | 8 | 2 / 2 |

Browser capsule validation itself is local; browser navigation is not a backend
source HTTP attempt. Source failure permits zero model calls. Extraction failure
prevents synthesis; synthesis, parsing, completion authorization, publication or
response failure cannot erase a prior dispatch or settled usage. Report metadata
`provider_call_count` is not this failure ledger. Search/control have no invented
USD charge; a future paid source requires a supported policy before activation.
Existing retry, timeout, cleanup, identity, AppID and age-gate owners remain.

## Policy and catalog contract

Accounting is integer `usd_nano` in USD with explicit version, model, unit, rates,
stage output caps, request byte cap, default tier and existing-free-source policy.
Synthetic policy values are fixtures, not OpenAI prices or approved real budgets.
There is no first-login allowance, daily reset, report-deletion refund or seed.
The supported model snapshot mechanism currently names `gpt-4.1-mini-2025-04-14`;
this is not a production model choice or activation. SDK 2.54.0 is checked explicitly.
The policy reserves the entire supported model context capacity for each input,
plus that stage's bounded output. It does not infer token cost from character count.
Complete serialized request bytes include instructions, input and strict schema.
Truncation is disabled; tools/background/streaming/automatic tiers are refused.
Reasoning and cache-write categories are not supported and fail conservatively.
The bound covers the entire accepted input, including schema and provider framing.
Reserving full context plus output deliberately overstates combined context risk.
Offline checks verify closed request modes, full request bytes and reservation
arithmetic; they do not claim an exact tokenizer count. The method relies on the
documented context capacity and disabled-truncation rejection of over-context input.
Unsupported model/mode/SDK combinations are refused. See the official
[model contract](https://developers.openai.com/api/docs/models/gpt-4.1-mini) and
[Responses contract](https://developers.openai.com/api/reference/cli/resources/responses/methods/create).
The exact hosted model, version, real prices and budgets remain unconfigured.

Three internal tables hold global control, owner allowance and operation/stage state.
All use schema-owner ownership and FORCE RLS. Runtime has a policy-column read and
one bounded command function, with no direct ledger/balance writes. The restricted
author role may read the necessary ledger and call the configuration/kill function;
it cannot reset settled/held counters. Function owner, search_path, EXECUTE ACLs,
PUBLIC absence, columns, constraints, indexes, policies and bodies are checked.
No prompt, raw response, secret or complete user input is stored in the ledger.

## Migration, rollback and recovery

No startup/CI migration or positive quota seed exists. First deploy this application
against the exact old catalog with research closed. Actual Neon migration is R2,
requiring separately approved backup, migration identity, command, privilege review,
compatibility read-back and rollback procedure. A running older Render revision
remains behind its fixed 503 during overlap; activation requires the separately
approved cost-aware deployment to be established and old executors drained.

Prefer a compatible application rollback with research closed. Nonempty operation
state blocks downgrade rather than deleting spent or unknown occupancy. Report
deletion does not remove cost records. Account erasure/retention duties remain open;
this slice implements no complete lifecycle or secure-erasure claim.

After backup restore: keep research closed outside the restored database, isolate
the restore, compare its operation records with retained post-restore-point evidence,
conservatively account for all possibly dispatched requests, and obtain explicit
author approval before reopening. A lower restored spent count is not new allowance.
No automated refund/reset or enterprise recovery platform is introduced.

## Acceptance ownership and current evidence

Windows owns exact-worktree Setup/import health, focused regressions, Ruff, full
mypy src/tests and a final complete backend run. GitHub's actual material commit
owns G18L's full Linux backend, both typing targets, canonical offline CLI, frontend
`test:all`, protected build/loader and applicable extension jobs. No classifier or
Render filter is narrowed. Shared error-message changes require the synthetic
browser/focus/real-200% check; no new local certificate is authorized.

Isolated PostgreSQL 18.6 evidence is separate from ordinary offline pytest and Neon.
Initial policy tests: 32 passed. Direct services: first two focused runs each had
10 failures and 8 passes (SDK type guard, then incomplete synthetic SDK response);
corrections preserved guards/assertions, final owning-file run 18 passed.
Direct/continuation/claim regressions: 275 passed. Policy/provider boundaries:
56 passed. First full mypy found one optional-operation capture error; corrected,
392-file rerun passed. The subsequently added HTTP test exposed three imports from
modules that did not explicitly export those names; imports now use their owning
modules, and full mypy passed all 393 files. Initial Ruff formatting/lint failures
are retained, not passed.

The first task-PG matrix passed 11 groups covering old/new admission, malformed
catalog/revision/privileges, eligibility, true two-process global/owner races,
release fencing, one-use/stage order, kill, real commit-acknowledgement loss,
process termination/restart and nonempty downgrade refusal. Its synthetic ledger
is retained with new admission disabled. That initial matrix was incomplete;
the current-byte provider/publication and recovery evidence follows below.
The second task-PG passed 14 expanded groups with the current catalog: real protected
lifespans and bundle on both catalogs, concurrent budget and slot races, the earlier
fault matrix, five direct-family cost/report UoW publication and deletion paths, and
the installed SDK using a no-socket HTTP mock (one attempt each for success, timeout
and HTTP 503). Initial startup checks failed on a synthetic DSN missing localhost
sslmode and an anonymous request missing required same-origin headers. Both harness
defects were corrected without changing production admission.

Frontend `test:all` completed: 63 files, 1070 passes and five test waiting timeouts,
exit 1 in 1210.13 seconds, no Worker/RPC or unhandled error. Cost review found existing
mounted-control reuse, section caching, scoped result queries and finite state/focus
waits. Distinct workflow interactions and security checks were retained. No retry
loop or global runner setting was added. The measured failures were
40.447/61.985/67.029/60.974/5.471 seconds against 40/60/60/60/5-second budgets.
Only those local budgets changed to 80/120/120/120/15 seconds. All five focused cases
passed in 34.56 seconds with normal preflight and unchanged default workers.
The other 159 cases in that focused selection were not selected, not blanket-skipped.
Additional full frontend run: `NOT RERUN - local-wait-budget exception` (AGENTS).
This resolves those waiting failures only, not general timing stability. The protected
build and TypeScript check passed; the existing Vite chunk-size warning remains.

Complete Windows backend first ran 7045 passed/10 failed in 288.15 seconds. All ten
failures were predecessor tests still expecting the old Alembic head. Their exact
graphs/counts were extended to g18m0014 with every historical hash retained;
63 owning-file tests passed, then full Windows backend passed 7055 in 268.82 seconds.
The final edit after that full pass only sorted TYPE_CHECKING imports. Final Ruff
check passed, format check reported 424 files formatted, and full mypy passed 393.

Synthetic recovery acceptance passed separately: a closed backup contained 5720
settled units, a subsequent synthetic receipt added 440, and database-process
restart preserved every ledger row. A third isolated container restored the older
5720-unit snapshot while the source retained 6160. Both remained disabled and
application startup/barriers passed. Lower restored spend could not admit research.
The post-backup operation and backup SHA-256 were retained for manual reconciliation;
this does not accept real private-report backup/restore or automatic reopening.

Browser acceptance used a localhost fixture rendering the actual App, account
boundary, workflow and error components with an explicit synthetic transport; it
made no production TLS/Auth0 claim and created no certificate. Keyboard search,
selection and Generate navigation passed; the cost-unavailable message was visibly
confirmed. An initial external Vite import-resolution failure and an extra-field
synthetic error-envelope rejection were corrected and retained. The initial rejected
error had zero model attempts. The corrected unavailable case also had zero.
The initial turn left uncertain-result rendering and real Chrome 200% incomplete.
Automatic review rejected native tab search/window enumeration due possible unrelated
browser-state access. An exact known-window read was subsequently allowed, but
Computer Use then stopped that turn because it could not confidently establish the
current browser URL. No alternate UI surface was used after that stop.

On the user's resumed turn, fresh Chrome integration verified the task URL and
both actual English error messages. One search and two explicit research actions
produced one fake model attempt and zero real provider calls. Keyboard search,
explicit Wikidata selection and Generate focus passed. The invalid IGDB identity
fixture was rejected; Wikidata was explicitly selected without a silent fallback. A stale numeric browser
binding briefly selected the in-app browser; its new task tab was closed before
research actions and Chrome was selected explicitly. The native window rebind was
again rejected because the prior window identity lacked fresh ownership evidence.
The user then explicitly set Chrome's menu zoom to 200%. Integration verified the
long uncertain-result message wrapping completely, no horizontal overflow, and
forward/backward visible keyboard focus: CSS viewport 768 x 319, document width
760, devicePixelRatio 2.5, visualViewport.scale 1. This is user-assisted real browser
zoom, not automated native-window acceptance or CSS/pinch emulation.

Before material delivery, native fresh fetch/direct remote and GitHub still agree
on B, 0/0. Supported host Git execution resolved sandbox metadata-write and primary
ownership errors without changing safe.directory, proxy or persistent configuration.
Fresh read-only Render checks retain live afb5d7e7bd81e77c6355f4847391ceeb1469443e,
five deploy events, After CI Checks Pass, the exact five ignored paths, no included
paths, Blueprint Auto Sync No and PR previews Off. Render shows 3/500 pipeline
minutes, 4.52/750 free instance hours and USD 0 charges; GitHub Actions shows
63/3000 included minutes, 0/2 GB storage and USD 0 billable usage. These are dated
pre-push account/workspace observations. No secret or environment value was opened.

Canonical offline CLI and material CI remain owned by the actual required GitHub
run; hosted acceptance must follow its successful matching automatic deployment.
No unmodified extension or old native/Steam/download suite was rerun locally.
The three task-PG containers remain stopped; labelled volumes, synthetic role state,
backup and evidence are retained. Temporary synthetic browser servers and tabs are
closed after the bounded browser check. No cloud resource or identity is destroyed.

Material manifest: 12 production files (11 backend and frontend bffWire), one
incremental Alembic revision, 23 test files, three task-PG verification modules and
four documents (this authority, root/backend README and architecture). No dependency,
workflow, Render filter, environment or report public schema change is included.
The later status-only commit is limited to PROJECT_HANDOFF and milestone history.

## Remaining authority

R1 changes no G17AH 34-row/DA dispositions and closes no A–I or R2–R8 obligation.
R2 requires separately approved real Neon migration/backup/rollback/configuration.
R3 requires explicit real model/version/prices/budgets/eligible users/game/call scope
and activation authority. Real reports, hosted bridge, downloads/restore, registration,
verification/recovery mail, human feedback, final product acceptance and Release
scope remain on the user's R4–R8 path. Public registration is not silently deferred
out of v1.0. G17AG amended-byte full regression remains
`OMITTED BY USER — NOT PASSED`; generic proof scheduled slices remain 0 and
strict-P0 internal attempt/retry observation remains unknown/unimplemented.
Historical pre-contraction; not recalculated; not a current remaining-work countdown.

Delivery was authorized, but no executable tag or Release contract was part of this slice.
