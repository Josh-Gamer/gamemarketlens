# Phase 6G — R4: Account-Disablement Production Migration and Application Re-admission

## Scope and current outcome

Execution date: 2026-09-17 Asia/Shanghai (September 16 UTC).
This is the explicitly approved production operations slice at Release Roadmap R4,
not another lifecycle implementation or real account-disablement exercise.

**Database: COMMITTED_VERIFIED. Same-material hosted startup: confirmed.**
The sole forward upgrade and sole commit were acknowledged; independent committed
catalog, data-preservation and principal checks passed. One Render Restart service
and a separately approved single public-root wake-up GET were issued. A new boot
at 21:08:58 UTC confirmed closed / SDK 2.54.0 and application startup complete.
The GET itself returned 503 before that startup; no successful HTTP 200 is claimed.

## Authority and exact resources

Starting pushed main `8732ac13eb1816f8714eedc2930180182b0002f3`, tree
`094dc1d8ab8cb769add4e54f21e08a7b30a530b8`, sole parent/current deployed material
`ad940140f86cbcd85ae577534962f05e02ce8ab3`, material tree
`0187aac942f9a17f763a9ea275c1c43723bae900`.
Native fresh fetch, FETCH_HEAD/local main/origin/main/direct remote and GitHub
SHA/tree/parent agreed, clean assigned worktree and ahead/behind 0/0. The guard
was repeated before custody creation and immediately before the migration stage.
The assigned worktree's Python 3.13.11, editable/import ownership, dependency
health and existing Setup marker were verified without editing the Environment.

| Resource | Actual identity / observation |
| --- | --- |
| Neon project | `spring-water-72485860`, Free |
| Source branch | `br-square-heart-armkku0s`, production/default |
| Production endpoint | `ep-restless-night-arv3aoeu` |
| Database | `gmi_portfolio` |
| PostgreSQL | `18.6 (2078fcb)` from the actual connection |
| Render service | `srv-daj0dkm7bikc73aac6g0`, Free |
| Application | <https://gmi-portfolio.onrender.com> |
| Retained deployed material | `ad940140f86cbcd85ae577534962f05e02ce8ab3` |
| Retained deployment | `dep-dalebkvqj5pc73dre5g0` |

The direct database host came from the exact endpoint's supported connection UI;
no hostname suffix was guessed. Before creation, the console showed 3/10 branches,
2.44/100 CU-hours, 0.03/0.5 GB storage and 0.02/5 GB transfer. These were current
console observations, not permanent quotas or exact real-time usage; its metrics
can lag. No upgrade or payment change occurred. Read-only queries woke the source
compute, which was initially suspended and later shown active.

## One current-data custody branch

Created exactly one branch, `r4ad-pre-migration-20260916t205556z`, ID
`br-old-paper-ar7pfas0`, explicitly from `br-square-heart-armkku0s`, with **current
data and schema**, not schema-only or an older checkpoint. Console creation time
was `2026-09-16T20:57:11Z` at displayed second precision (local 04:57:11).
The console reported creation successful / forked in 1.97 seconds; it exposed no
separate creation-operation ID. No microsecond timestamp or LSN proof is claimed.

The console automatically attached one endpoint, `ep-old-wave-arq6bb0n`.
Its ownership was verified on the new branch, it was deleted once, and the final
Computes page showed no compute / Add a compute. No connection or checker was
run against this copy, and the production endpoint was not changed.

Auto-delete was explicitly set to Never to avoid adding a TTL. The author's
custody deadline is **2026-09-22T16:29:28.551199Z**, or Beijing
**2026-09-23 00:29:28.551199**. This is a finite custody obligation despite the
absence of automatic deletion. No reminder, background job or future deletion
was created. The copy remains retained; this is not a new restore drill, WORM or
independent off-site backup. It cannot recover changes after its creation.

## Execution and transaction ownership

A task-private wrapper used the unchanged delivered `backend/alembic/env.py`
caller connection and `r4ad0015_add_account_disablement.py`. The exact target was
`r4ad0015` from a transaction-verified `g18m0014`; no upgrade-head, stamp, migration
patch or substitute SQL was used. Shipped SET LOCAL ROLE transitions remained
inside that one caller-owned outer transaction.

Budgets: connection 5s, lock 2s, statement 30s, idle transaction 60s, overall write
transaction 120s. The public version table remained visible through a fixed local
search path for Alembic. No production timeout, role, password, grant or runtime
configuration was independently changed.

| Result | Observed value |
| --- | --- |
| Write-stage receipt | `2026-09-16T20:59:58.962673Z` |
| Forward upgrade attempts | **1** |
| Commit attempts / original acknowledgement | **1 / received** |
| Migration rollback attempts | **0** |
| Transaction duration / closed connection | **22.704s / confirmed** |
| Commit receipt | `2026-09-16T21:00:21.677269Z` |
| Independent final receipt | `2026-09-16T21:01:58.728173Z` |
| Final database state | **COMMITTED_VERIFIED** |

The intermediate transaction receipt used the conservative
COMMITTED_POSTCHECK_FAILED sentinel until independent checks completed; it did
not record an actual postcheck failure. The final receipt supersedes that sentinel.
There was no commit uncertainty, replay, second upgrade, downgrade, stamp or restore.

The successful process recorded 13 wrapper-owned read-only connections, all with
confirmed rollback and close, plus six shipped application-admission connections
released by their existing context contract. The earlier failed preflight added
one separately confirmed read-only rollback/close. These releases are distinct
from the real migration commit and do not make the task zero-write.

## Committed catalog and actual principals

| Check | Before | Independently committed after |
| --- | --- | --- |
| Revision | `g18m0014` | `r4ad0015` |
| Complete cost policy count | 7 | 11 |
| Disablement operations | Table absent | Table present, **0 rows** |

Original full cost fingerprint:
`c8a4779ac4b7c459b2cd6cf9138d23dcd572bb3a43245f6d392420494839e433`.
Committed full cost fingerprint:
`9ceca0d41d3f71befea4a4d3ac55244d751cee14761c2cfe2beab7355a0c447d`.
Committed disablement fingerprint:
`ae2a025f808546bfdf88a4c0151e9288177300688b1d89886a9849b435076bc8`.
Expected fingerprints came from the delivered source, never from learning the
production response. Complete snapshots validate the expected DDL/ownership/
function/ACL/policy definitions; the historical partial fingerprint was not used.

Six distinct actual login credentials were entered only in a masked local form
and retained in the task process's memory. Migration version-table ownership,
restricted attributes and exact role membership were checked. Each authenticated,
preauth and auth login independently passed shipped admission before and after;
a privileged SET ROLE connection was never substituted for them. Operator passed
old-schema identity/membership preflight and the shipped new-schema read-only
principal/catalog/exact EXECUTE admission after commit.

Web logins and PUBLIC cannot execute disable_account or inspect_account_disablement.
Effective direct account DML privileges were identical before/after: authenticated
retained only its existing external_identities column updates for normalized_email,
email_verified and last_seen_at; preauth/auth retained none. The audit reader's
actual full visibility, inactive RLS filtering and future-table read capability
were confirmed without changing roles or bypass settings. Migration credentials
were never installed in Web configuration. The input server/process exited and
its page was closed after completion; no credential file or DSN was written.

## Data-preservation evidence and limits

Fixed finite projections were hashed inside PostgreSQL; report bodies, identity
values and individual records did not leave the database for output or Git.
Original artifact octet lengths and SHA-256 were checked against their metadata,
then included in equal before/after stable aggregate digests.

| Retained category | Count | Compared scope |
| --- | ---: | --- |
| Reports | 2 | Complete safe metadata, owner, lifecycle, v1/v2 and lineage |
| Artifacts | 2 | Metadata, original BYTEA byte counts and SHA-256 |
| Users | 2 | Stable role/status and lifecycle fields |
| External identities | 2 | Stable binding projection, excluding dynamic last_seen |
| Sessions | 8 | Identity/owner, creation/absolute expiry and revocation fields |
| Cost control / owners / operations | 1 / 1 / 2 | Full finite financial/state projection |
| OIDC attempts / security audit | 23 / 118 | Necessary counts and timestamp boundaries only |

All eight stable table summaries matched. Global enabled remained false,
spent_units **2954580**, held_units **0**, active_count **0**. Owners had no held/
active state; both existing operations remained closed/slot-released and their
other finite state, including unknown state if present, was preserved. No new
account status or revocation change appeared, and the new operation table was empty.
Dynamic counts/boundaries for sessions, identities, OIDC attempts and security
audit also showed no differences in the selected projection. That does not prove
all dynamic columns or all moments equal; session token/hash, PKCE and key material
were excluded. No locks or application changes froze normal traffic for comparison.

## Hosted same-material restart

One Manual Deploy > Restart service was selected only after COMMITTED_VERIFIED.
The service was Free, Live at the exact original material/deployment, with no
unknown queued/in-progress deployment and old startup mode closed / SDK 2.54.0.
The Events page recorded **Service restarted by you**, September 17 at 05:03 local
(September 16, 21:03 UTC, displayed minute precision). The deployment ID remained
unchanged; no new deployment ID or restart-operation ID was exposed by that page.

The new process identity is boot **48d0409b3d44489892d7250a5f933521** (instance
log label g78fc), distinct from the old 7833f59022bc46c68fe66225e8558508 boot.
Filtered startup at **2026-09-16T21:08:58.083758Z** recorded **closed**, policy/
ends_at null, SDK **2.54.0**, followed by **Application startup complete**.
Together with the unique restart event, unchanged Live deployment/material and
independent database acceptance, this confirms the bounded same-material startup.
It does not invent a new Render deployment ID or claim a schema field in the log.

The explicitly approved single cookieless public-root GET at
`2026-09-16T21:08:15.689542Z` returned **HTTP 503** at `21:08:17.462914Z`, before
the observed new startup. No redirect was followed, body saved, script executed
or second request issued. This is not a successful HTTP health check; no later
HTTP 200 was tested. The startup filter was retained when switching to Live tail
for the new lines. A prior automatic approval review rejected the wake-up GET
for lacking explicit scope; it was not executed until the user separately approved
exactly one request. No alternate route bypassed the rejection.

No Deploy latest/specific/cache-clear action, environment/Secrets/configuration
change or second restart occurred. A startup log without a schema field cannot
prove a logged revision; database revision and hosted startup evidence remain
separate. No product login, Auth0, report access or research-interface request ran.

## Private wrapper checks, failures and retained evidence

The private wrapper passed **38** focused synthetic unit tests for transaction
ownership, one upgrade/commit, rollback/commit-loss distinctions, safe error
receipts, local form controls, catalog/visibility checks and unchanged privileges.
One fresh localhost PG 18.6 fixture exercised the delivered environment plus the
wrapper and independent committed catalog; actual synthetic Web logins passed
admission and effective-grant checks. Ruff F checks passed for the private entry
scripts. Full Ruff style acceptance is not claimed. Two exact task-owned PG
containers used temporary data and were removed after identity/label checks;
older test objects were not touched. Safe private scripts/receipts remain outside
Git; they are not represented as independently web-audited artifacts.

Preserved incidents, excluded from successful production evidence:

- Initial local-form rejection: no-referrer produced Origin:null. A synthetic
  Chrome reproduction confirmed it; same-origin policy fixed submission while
  strict Origin/CSRF validation and no-store remained. No rejected values logged.
- First real read-only preflight: SQLSTATE 42501 at the coarse migration stage,
  **NOT_STARTED**, one rollback and close confirmed, no upgrade/commit. A private
  to_regclass existence probe required revoked schema USAGE; restricted synthetic
  PG reproduced 42501 and confirmed a pg_catalog-only absence probe. The first
  production failing SQL was not captured, so that precise cause is not claimed.
- Private review found the catalog-only search path hid Alembic's unqualified
  public version table; the fixed finite path was validated in synthetic PG.
  Synthetic fixture setup initially lacked canonical independent memberships and
  failed g16j; a corrected disposable fixture passed. This was not production.
- Synthetic postcheck initially rejected existing authenticated column updates;
  it was corrected to compare exact pre/post effective grants, preserving the
  no-new-DML requirement. Production postcheck passed with unchanged grants.
- Hidden local GUI attempts exposed no usable window and were stopped. The
  credential-free interpreter probe's distribution lookup was corrected; Setup
  ownership and dependency health were verified. These were not passed attempts.

An initial restricted native HTTPS read failed with could-not-connect. Allowlisted
Process/User/Machine proxy and Git-specific/SSH overrides were absent, Git proxy
configuration had no matching entries at all scopes, and DNS returned an address;
DNS was not established as the cause. The supported host execution path succeeded,
without a proxy override. Native/direct/GitHub reconciliation was repeated. No
repository, Windows, Git, proxy, DNS or Environment persistence occurred, and this
Git path granted no provider/live-source permission.

Original 12/12 PG disablement acceptance, correction 5/5 and 24 policy negatives
remain historical. The original race groups, NTFS matrix, old recovery harness,
full local backend/frontend, Auth0 proof and provider checks were **NOT RERUN**.
Pydantic target_market/platforms UnsupportedFieldAttributeWarning remains unresolved;
no filter or dependency change was added. Existing exact temporary Starlette/AnyIO
filter and its removal conditions remain unchanged.

## Delivery and remaining authority

Repository changes are limited to this record, current handoff, milestone history
and the root README's superseded migration wording. No product source, migration,
workflow, classifier or deployment filter changed. All four paths are within the
existing exact documentation exclusions; backend/README.md is unchanged. Actual
Git/CI delivery state is owned by the latest PROJECT_HANDOFF entry and final
read-back; no success is claimed before commit/push/CI.

Database DDL/version-row writes, a retained current-data copy, one temporary
compute creation/deletion, source compute wake-up, one service restart and one
public GET are real production/platform effects. No real disable/inspect/cost
command, account disable/revoke/export/delete, Auth0 or source/model operation ran.
Global research remains closed; gpt-5.6-luna / openai 2.54.0, seven report families,
explicit provider/Steam selection, English UI/report, immutable latest-five/v1/v2/
lineage and G18F.1/F.2 dispatch/settlement boundaries remain. No fee/unknown reset.

Closed here: production r4ad0015 schema, this actual principal admission, bounded
data preservation and the same-material hosted restart/new closed startup.
This does not close a public HTTP availability, browser, Auth0 or family gate.
Still open: R4 real single-account business acceptance, owner export, scoped
removal/full closure, Auth0/PG/ledger/backup custody coordination, remaining report
families/hosted Steam bridge, controlled research and support; R5 public signup,
verification/recovery/mail, abuse/account support and default no paid access;
R6 reviewer value/feedback, source/security/privacy/dependency/browser/operations
acceptance and 30-second session diagnosis or explicit limits; R7 exact release
identity/install/upgrade/rollback/limitations and separately authorized visibility/
tag/Release; R8 bounded post-release operations/security/recovery/data requests.

G17AH remains the sole 34-row authority; G17AG remains OMITTED BY USER — NOT PASSED.
Partial DA/6a/6b/W8 is not promoted to universal acceptance. FullL3, generic proof,
ProjectPG and enterprise HA are not rescheduled. The controlled demo does not
replace the ultimate public v1.0 goal; v0.9 tag/Release are unchanged.

## Unchanged custody deadlines

All listed deadlines were still future at execution; disposal is not verified.
Old local copies were not read, deleted or extended. The author remains custodian.

| Object | UTC deadline | Beijing deadline |
| --- | --- | --- |
| R2 br-empty-cloud-ardwji9z | 2026-09-22T00:13:59.317150Z | 2026-09-22 08:13:59.317150 |
| Hades parent report-20e565687637 and R4 br-snowy-credit-arlislu6 | 2026-09-22T16:29:28.551199Z | 2026-09-23 00:29:28.551199 |
| Original JSON and (1)JSON | 2026-09-22T16:32:25.113694Z | 2026-09-23 00:32:25.113694 |
| Original Markdown and (1)Markdown | 2026-09-22T16:33:15.021781Z | 2026-09-23 00:33:15.021781 |
| New br-old-paper-ar7pfas0 | 2026-09-22T16:29:28.551199Z | 2026-09-23 00:29:28.551199 |

These dates are not assigned to unrelated old private evidence. Future restore
needs separate approval and reconciliation of post-checkpoint fees/identity/
deletions; restoring an old ledger never authorizes redispatch.

Delivery was authorized, but no executable tag or Release contract was part of this slice.
