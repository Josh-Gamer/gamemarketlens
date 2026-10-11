# Architecture overview

Status: current structural guide at the documentation baseline. Adopted platform/schema/session facts live in [runtime baseline](../project/runtime-baseline.md); acceptance and grants remain separate from implementation.

The Python modular monolith keeps domain/services independent of CLI, FastAPI, React and provider transports. There is one bounded report pipeline with typed source/evidence/projection/synthesis/publication owners; thin delivery surfaces do not introduce another analysis path.

| Surface | Composition / authority |
| --- | --- |
| CLI | [cli.py](../../backend/src/game_market_intel/cli.py); formal `research-report list/run` and explicit-root `projects list/show/delete`; two-path offline verifier owns credential-free report acceptance |
| Default local API | [api/app.py](../../backend/src/game_market_intel/api/app.py); filesystem report-only16/16, no implicit accounts/PG |
| Local held-data maintenance | [api/local_data_app.py](../../backend/src/game_market_intel/api/local_data_app.py); explicit-root5 operations/four capabilities for read/delete only, loopback only; legacy generation/capture and React workbench retired, formats/custody retained |
| Protected application | [bff_application_config.py](../../backend/src/game_market_intel/api/bff_application_config.py) and owned resources/database composition; finite configuration, closed defaults, owner/session authorization |
| Protected static delivery | [protected_web_app.py](../../backend/src/game_market_intel/api/protected_web_app.py), [web_bundle.py](../../backend/src/game_market_intel/api/web_bundle.py); build-bound finite public files on the same BFF |
| Existing platform entry | [render_entry.py](../../backend/src/game_market_intel/api/render_entry.py); actual platform adoption belongs to dated records, not a guessed route count |
| React | React/TypeScript/Vite with Tailwind, Base UI/shadcn-style primitives and custom GameMarketLens components; finite Home/Research/Library/Methodology/Account/Login/saved-report routes; local/protected startup profiles, same-origin transport and session epoch boundaries |
| Protected administration | Optional `/administration` route; stable user/issuer/subject grants, a separately owned restricted database pool, bounded metadata projections and audited actions; activation is independent of code deployment |
| WebExtension | Explicit active-tab Steam capsule and exact-origin permission/pairing; separate formal and offline packages |

The [private-access profile](../project/activated-feature-access.md) composes
IGDB/Wikidata discovery, owner-specific membership and immutable selection
manifests with joint research. The adopted [runtime baseline](../project/runtime-baseline.md)
owns explicit authorization and shared source accounting. Central
[account product policy](../project/test-account-product-policy.md) defaults ordinary
accounts to five shared saved-report slots and exempts the eight designated test
accounts from current and future public-account product limits. Authentication,
owner isolation, actual usage accounting and supplier/service limits remain
independent. Private access has no trial cutoff; saved reports remain until manual
deletion. Provider-local exclusions
preserve partial evidence without weakening main-game/session checks. Finite
image grants and caches retain separate custody. The compatible
[A-only SC2 trial](../project/a-only-research-trial.md) remains available when
explicitly configured; migration alone grants no membership.

Read [reports and sources](reports-and-sources.md), [identity and data](identity-and-data.md), [local development](../guides/local-development.md) and [legacy](../guides/legacy/README.md) for subsystem details. The [contract catalog](../contracts/README.md) retains detailed phase IDs and mixed implementation/evidence paragraphs without changing their authority.

## Model execution and recovery

The protected website creates one stored background model response per committed
stage permit, then retrieves that same response within bounded polling. Operation,
stage and canonical request digest correlate provider diagnostics. Finite labels
distinguish model creation from polling and identify allowlisted provider failures;
the pre-dispatch report-capacity read has separate timing/database diagnostics.
Private inputs, error messages and SQL are excluded. Unknown usage retains its
reservation. SC14 adds operator-only exact-state reconciliation of
verified usage and precise availability reasons; it grants no accounts or source
permissions. The compatible SC15 execution-evidence layer durably binds each
request before dispatch and records exact remote termination independently of
usage. Once the local operation is closed and every dispatched stage is proved
terminal, it can release execution occupancy while retaining monetary holds.
Late reviewed settlement cannot decrement a different task's slot. SC16 isolates
locally closed unknown work under separate owner, exposure and monetary bounds.
SC17 adds authenticated durable FIFO waiting, one active and one waiting request
per owner, and restart fencing. Waiting holds no database connection or monetary
reservation. Expiry refunds only undispatched stages; unknown dispatched work
retains its full hold and risk occupancy. The SC18 successor makes execution-risk
quarantine expire after60 seconds while preserving all monetary liability. Its
public repeated-unknown cooldown lasts three hours; designated long-term members
are exempt. Exact prior-attempt checks admit explicit replacement translations
and analyses after isolation without permitting old-worker writes. This changes
neither authorized platform spending nor the active-slot maximum. See
[finite admission and limits](../project/finite-model-risk-admission.md).
The queue is shared by protected root research, translation and strategy; saved
reads and PDF have independent paths. Initial report generation releases its root
model slot, confirms immutable publication, then enters the same queue for its
selected language. The server retains the original session/credential proof and
rechecks authorization; translation retains independent cost admission and
settlement. Observed socket loss after root dispatch does not cancel this bounded
continuation. The frontend reads the resulting language state without another
automatic POST; a failure preserves the root and never silently retries. This is
request-owner continuation, not process-restart recovery. See the
[initial-language record](../project/server-owned-report-language.md).
Scheduled root factories pass the durable queue flag through the bounded HTTP
admission layer. SC22 retains the separate identity FIFO and whole-acquisition
gate. SC23's [source scheduler](../project/source-acquisition-fairness.md) instead
coordinates search, preparation and report provider lifecycles in short database
transactions. It rotates eligible owners, admits at most two total/one per
provider, and leaves blocked providers outside total execution capacity. Twelve
waiting turns and six occupied turns per owner are finite safeguards. Each turn
requires its parent's remaining service budget; provider HTTP waits hold no
scheduling transaction. Source permits, byte/request accounting, late-worker
fencing and uncertain-provider quarantine remain independent of model fees.
The SC22 binary path remains available before the explicit SC23 migration.
These layers require explicit schema and operator adoption; implementation does not
change production capacity. See
[recovery evidence](../project/model-cost-recovery.md) and
[execution accounting](../project/durable-research-scheduling.md).
Actual schema adoption belongs to the runtime baseline; startup cannot migrate.
SC19 adds an operator-only, versioned [maximum-input cost calibration](../project/cost-input-calibration.md).
It uses the documented922,000-token input ceiling with unchanged conservative
rates and output limits. Old reservations/receipts remain frozen, and actual
usage settlement is independent. Atomic policy transition requires closed,
drained admission, preserves all balances and limits, and supplies idempotent
receipt readback. Installing its schema does not adopt its policy.
SC20 adds [bounded automatic cost recovery](../project/automatic-model-recovery.md):
after execution isolation, at most four committed stored-response GET leases
within24 hours may settle strictly bound terminal usage. Expiry classifies the
full unresolved hold as a risk provision while preserving its platform liability.
Late settlement is idempotent and does not affect another owner's execution slot.
Resolved events stop contributing to the ordinary cooldown trigger. The worker
uses short transactions, no connection during HTTP/waiting, deadline wakeups and
six-hour idle reconciliation. Migration preserves old rows and starts disabled;
operator enablement and production response reads need separate adoption.
Recovery does not recreate or publish failed reports.

SC21 adds [product-level coordination](../project/daily-product-admission.md).
One owner-bound request freezes its required stages, immutable source/report
bindings and operation identities before dispatch. Root and same-scope child
research include enabled strategic synthesis/review before language presentation;
standalone translation and analysis use the same journal. Verified saved output
and reopening, rather than fee settlement alone, determine full success.
Proven non-invocation, expired execution, late usage and partial publication have
separate idempotent transitions. Personal daily policy remains separate from
shared FIFO/execution and platform liabilities; public thresholds need explicit
configuration and long-term members retain their exemption.

The SC22 [queue-budget successor](../project/model-queue-deadline.md) sets a finite
330-second waiting lease and checks the current plan's remaining execution,
later queues and publication margins before dispatch. The application admits
SC21 and SC22 independently; the longer durable wait begins only after its
separate database adoption. Execution leases, two slots, fee liability and
session deadlines are unchanged. Tracked browser requests observe the product's
30-minute boundary plus a30-second response grace without resubmission.
Future workflow or session changes require their own timing assessment.

Model accounting acquires policy/configuration, shared fee and owner locks in
that order. Source operations take owner before shared trial; saved reads avoid
the shared fee lock. Ordinary/auth/pre-auth transactions have bounded database
waits. Source/model/PDF work occurs outside those accounting locks. Browser
reconnection reads the same durable request and never automatically resubmits.
SC20 retains its previous path in the compatible binary; SC21 capabilities begin
only after explicit schema adoption. Startup neither migrates nor enables them.

## Interface preferences

React language and appearance providers own public presentation preferences only.
Explicitly marked interface copy uses an exact translation catalog; interpolated
game names and report/source originals are not translated. Preference changes do
not remount the workspace or authorize private requests. Han fonts are bounded,
self-hosted CN/TW variable shards covering each pinned regional source cmap,
with actual400–700 outlines and explicit OS fallback outside that coverage.
English, Simplified and Traditional UI catalogs preserve exact key/placeholder
semantics. The existing Latin font files and English path wordmark remain unchanged. PDF v5 changes branding and structured price formatting,
not canonical originals, source permissions or report admission.

## Build and deployment boundaries

Protected application builds bind profile, finite public files, hashes and dependency graph; private descriptors/source maps/legacy entry points are not public static assets. No frontend credentials, runtime npm build or second static service is introduced. Public immutable JS/CSS cache policy and private/error no-store semantics have separate owners.

Existing main CI classifies whole pushes. Only root AGENTS/HANDOFF/PHASE_CONTEXT/README and docs/** are documentation exclusions. Workspace README changes remain business inputs; no filter/classifier was changed to disguise them. CI success only accepts the selected gates. Normal existing automation may deploy an accepted business-classified push. R6
adds finite brand/font/static graph validation and an independently authorized,
owner-bound no-store report-image bridge. It grants no manual deploy/restart,
Blueprint mutation or production image access.

## Supersession and preserved reference

The earlier architecture mixed adopted structures, proposals and execution logs. Its exact source survives in [bounded original volumes](../archive/pre-reorganization-2026-09-25/architecture/README.md). Statements such as uncomposed PostgreSQL, future BFF and Free-host preparation describe their original checkpoints. The current structural owners above and dated runtime baseline supersede those current-status interpretations only; unique contract/security/data requirements remain in the detailed contracts and [responsibility register](../project/responsibilities.md).
