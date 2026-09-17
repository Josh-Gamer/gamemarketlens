# Phase 6G — R4: Real Single-Account Disablement, Session Invalidation and Other-Account Preservation Acceptance

Date: 2026-09-17 UTC / Asia-Shanghai. Release Roadmap group: R4; no new
engineering phase. This records one authorized production business operation,
not a new implementation, migration or general availability claim.

## Authority and exact resources

| Item | Observed value |
| --- | --- |
| Starting pushed main | `fc217aa097356ff08a35d4b07da206744928249b` |
| Main tree / sole parent | `b34dfc6ab306e59a071bc925b5aa0eda8e0f39ff` / `80490510553abae99a4fcfb74b9f25ace2f5e2c8` |
| Running material | `ad940140f86cbcd85ae577534962f05e02ce8ab3` |
| Material tree | `0187aac942f9a17f763a9ea275c1c43723bae900` |
| Neon project / production branch | `spring-water-72485860` / `br-square-heart-armkku0s` |
| Endpoint / database / revision | `ep-restless-night-arv3aoeu` / `gmi_portfolio` / `r4ad0015` |
| Render service / Live deployment | `srv-daj0dkm7bikc73aac6g0` / `dep-dalebkvqj5pc73dre5g0` |
| Application | [GMI portfolio](https://gmi-portfolio.onrender.com) |

The assigned clean worktree, native fresh fetch, HEAD/local main/origin/main/
FETCH_HEAD/direct remote, GitHub commit and native tree/parent agreed at entry
and again before disablement. The exact Render Live deployment/material was
re-read before the operation. Worktree-owned Python 3.13.11, editable/import
ownership, Setup fingerprints and `pip check` were healthy; dependencies and
Setup markers were unchanged.

Complete catalog fingerprints matched:
cost `9ceca0d41d3f71befea4a4d3ac55244d751cee14761c2cfe2beab7355a0c447d`;
disablement `ae2a025f808546bfdf88a4c0151e9288177300688b1d89886a9849b435076bc8`.

## Public entry and original A/B binding

One standalone, cookieless/unauthenticated root GET, without redirect following
or retained body, recorded `2026-09-17T03:52:48.9355035Z`, returned **200** in
**42.541 seconds**, with the expected HTML title/root/module. No second probe
was used. The previous slice's 503 remains a historical failure, not a result
of this run or a proven cold-start/database diagnosis. Filtered current startup
`2026-09-17T03:53:30.026808Z`, boot
`f0a69113c7fe47fc8ab018cc2f4c604c`, showed closed research, null policy/ends_at
and SDK 2.54.0. Access may wake the existing Free service/compute.

A is the owner of retained Hades parent `report-20e565687637`. Initial normal
A sign-in completed through existing SSO; its real current session was compared
privately with that owner. The parent appeared in A's report list and the
protected session inventory returned 200. No report was opened or downloaded.

The author had forgotten the original A/B mapping. No target was guessed.
The original isolation record's B-valid timestamp
`2026-09-16T03:07:39.056Z` and B logout interval
`03:09:30Z <= revoked_at < 03:09:48Z` selected exactly one historical session,
with completed sign-in/verified identity and same-session logout audit linkage.
It was created at `03:06:29.478059Z`, revoked for user_logout at
`03:09:33.716834Z`, and belonged to an owner distinct from A. A separate
hidden-input alias lookup confirmed the author's candidate email was B.

The successful full preflight at `2026-09-17T04:55:04.973701Z` confirmed
that same original B, active/user/not deleted; zero B reports, artifacts, cost
owners and cost operations; no existing disablement operations; complete
unfiltered visibility and both catalog hashes. The existing audit login has
elevated privileges; **read-only describes the enforced transaction**, not an
intrinsically least-privilege reader. It was never the mutation principal.
The separate restricted operator passed shipped principal/catalog admission.
Direct TLS used verify-full, the existing trusted CA, required channel binding
and finite connection/statement budgets. No grant, password or role was changed.

The A application logout and first official Auth0 OIDC logout permitted serial
A-to-B switching in one Chrome profile. No isolation between same-profile tabs
was assumed.
Both official logouts used the issuer from the current completed authentication
flow and the normal [Auth0 logout consent](https://auth0.com/docs/authenticate/login/logout/log-users-out-of-auth0#logout-consent-prompt)
page, with no query parameters, token extraction, federated logout or tenant change.
B then completed normal login: session 200/authenticated and inventory 200.
At `05:02:59.502874Z`, a fixed repeatable-read/read-only database snapshot
matched the browser session privately to original B and proved it valid.
B had three retained sessions: two unrevoked, of which one was currently valid.
No session token/hash, email or owner/identity/session raw value was exported.

## One real disable and one explicit inspection

Public operation ID: **`429845f5-9624-4f51-9abc-5bfdbc6160e5`**.

A strict private request bound that operation to exact B, the confirmed direct
target, independent operator, action `disable_preserve_data`, reason
`author_verified_request`, and this authorization. Its single mutation window
was `2026-09-17T05:06:54.372812Z` through `05:36:54.372812Z`.
It was not extended. Passwords were entered through the shipped CLI's secure
terminal prompts, never arguments, request JSON or environment variables.
A task launcher enforced one invocation; it did not copy business SQL or replace
`PostgresqlAccountDisablement.run`.

| Evidence | Actual result |
| --- | --- |
| Shipped disable CLI / business call / commit attempt | 1 / 1 / 1 |
| Disable exit / transaction | 0 / commit_confirmed |
| Business outcome | disabled; status_changed=true; replayed=false |
| Server occurred_at / disabled_at | `2026-09-17T05:08:53.418776Z` |
| Sessions revoked | 2 |
| Eligibility changed | false; B had no cost owner |
| Explicit shipped inspect calls | 1; same operation/owner/action/reason |
| Inspect exit / transaction | 0 / read_only |
| Historical outcome / invariants | disabled / true |
| Retained / unrevoked sessions | 3 / 0 |

The local launcher recorded disable start/end `05:08:31.4501021Z` /
`05:08:52.6622741Z`, and inspect start/end `05:08:52.7065146Z` /
`05:09:11.4001054Z`. Local and database clocks differ slightly; do not
infer cross-host event ordering from those wall clocks. The PostgreSQL timestamp
is the operation time; the shipped receipt independently confirms commit.
No replay, second disable, second inspect or commit-failure injection occurred.

## Database preservation

The identical fixed read set at `05:10:21.066340Z` confirmed exactly one new
operation, matching B and the expected action/reason/outcome. B was disabled;
its ID/role/created_at/deleted_at, identity binding, retained session identities,
non-revocation fields and original revoked records were unchanged. Two newly
revoked records used author_account_disabled. No row was physically deleted.

A's complete user projection, stable identity binding and safe session projection
were identical across the operator transaction. Normal A logout occurred before
this baseline; later A login is separately authorized dynamic work.

Reports remained two metadata rows, including one retained parent and one
tombstone. Complete metadata/lineage/lifecycle digest:
`a85297ddea65865f94d4382a9989cf43d3d763dff87beb8fb1b1e4a45cb5fe24`.
Artifact bytes were hashed in PostgreSQL, without retrieving the bodies:

| Parent artifact | Actual/stored bytes | Actual/stored SHA-256 |
| --- | --- | --- |
| JSON | 48423 | `3ffeaf0523ccc50a9c4c1b8373c777cc94ad21200eb64fa9b15c14cdc7cd9178` |
| Markdown | 18147 | `ee4c0cfdf7c3a415291d5aaa37beb6ad94ecfdd22da28731d061c70f031913fb` |

All three cost-table full-state digests stayed equal, with control/owner/operation
row counts 1/1/2. Actual global spent was **2954580 usd_nano**, enabled=false,
held_units=0 and active_count=0; no historical number was restored or rewritten.

| Cost table | Preserved complete-state digest |
| --- | --- |
| research_cost_control | `7a22c264c49fae01d12d1bf01a8edccdb3d6c1a9b9ef74627a298aebd876b23a` |
| research_cost_owners | `76a774e2c89e1574c315852476038c94a5f997c7b00b64adfd6e8f2f1510752e` |
| research_cost_operations | `d5dba212f919d2c21d0f001c52a8d1dd21b6b2869ca45264eb90cf1034966cd4` |

B still had no cost owner/operation or report/artifact. Existing-owner
eligible=true-to-false is **not live-tested here**; its original synthetic
acceptance remains separate. No research_cost_command, including inspect, ran.

## Original session and new-login rejection

The original B browser context was retained without logout or manual cookie
clearing. The advanced session controls were initially collapsed; two locator
attempts did not dispatch a request. After expanding the existing control,
the first actual post-disable GET /api/v1/session returned **200** with
authenticated=false, session=null and csrf_token=null. The UI showed Signed out,
removed the session list and had no private confirmation dialog.

One subsequent GET /api/v1/sessions returned **401 / authentication_required**
and no list. This was an anonymous protected-read rejection after the first
check had invalidated the context, not a second replay of the old credential.

One normal B re-login used the retained B SSO context. Callback 303 was followed
by session **200/anonymous**, with no session/CSRF or private workspace.
The fixed database read at `05:15:33.753746Z` found exactly one corresponding
failed sign-in in the bounded callback interval: consumed
`05:13:51.924756Z`, failed `05:13:52.197840Z`, reason/failure category
**account_unavailable**, outcome rejected, expected issuer, completed_at=null.

This failure audit intentionally has no raw owner/identity reference. B attribution
combines the verified B SSO sequence, the single bounded rejected attempt, the
shipped function's inactive-account branch after identity checks, and the database
fact that B was the only nonactive account. It is not an invented direct audit
owner link. B remained disabled with three retained/zero unrevoked sessions;
two users and both identity bindings remained, with no new owner, session or
quota. Reports, artifacts and all cost digests still matched. This establishes
the disabled-account rejection path, not a CSRF/callback/503 substitute.

## A restoration and observation limits

A restoration completed through the fourth and final normal login flow after
the second official SSO logout. The UI showed Signed in; protected inventory
and report-list reads returned 200, and the original parent remained listed.
At `2026-09-17T05:24:50.332286Z`, the final fixed database snapshot matched exactly
one valid current browser session to A. A stayed active; B stayed disabled with
three retained/zero unrevoked sessions and exactly one disablement operation.
Two users, stable identity bindings, A's user row, reports, artifacts and every
cost digest still matched. A's normal login added one retained session (11 to 12),
one completed sign-in (10 to 11) and two owner-attributed audit events (61 to 63).
These authorized authentication changes are separate from operator preservation.
The A Recent reports page is retained as the working context. Completed database
and input windows were closed; no task Python child remained.

The authentication allowance is four normal flows: initial A, pre-disable B,
one post-disable B negative, final A. Official SSO logout occurred twice;
A application logout once. Ordinary bootstrap/callback asset loads are distinct
from the sole standalone root probe. No forced reload loop or keepalive was added.
Chrome response buffers were truncated across some earlier navigation/long-input
periods; an exact all-traffic total is unavailable. Required session/inventory
and rejection observations above were captured individually; the first B
post-disable response interval was not truncated. Counts must not pretend that
normal foreground/bootstrap requests were zero.

## Preserved failures, implementation and delivery boundaries

Original canceled input had zero database connections. A later reader connection
returned unavailable and did not prove a bad password. The next reader/B check
passed but the task-local preflight constructed strict UUID/Path fields as
strings, raising ValidationError before operator connection. Only that local
helper was corrected; focused offline request-construction checks passed.
These attempts remain separate failed/canceled evidence. Safe category and
alias/admission projections received small synthetic checks; no large verifier
or product change was introduced. The successful final preflight admitted both
principals. Connections/transactions were released before waiting for input.

Repository delivery is limited to this record, PROJECT_HANDOFF, milestone history
and the root README's current acceptance statement. The local branch is
`codex/phase-6g-r4-live-account-disablement`; native fast-forward/main-only
delivery and exact docs CI are recorded in the handoff/history after execution.
No PR, remote feature push, amend, force-push, tag or Release is selected.
Runtime/migration/configuration/CI/dependencies are unchanged. The existing
docs classifier excludes these paths from heavy suites and automatic deployment.

AGENTS, handoff, root README, architecture, sample report, positioning,
walkthrough, backend README and affected phase records were reviewed. Backend
README's separate authorization requirement and CLI semantics remain accurate;
architecture/report/provider contracts do not change. Original 12 PG groups,
five catalog groups/24 negatives, NTFS/recovery matrices and full backend,
frontend and extension suites are **NOT RERUN**, not newly passed.
Actual docs CI and the final public-authority wording audit remain delivery gates.

Supported host native Git was used when sandbox metadata/transport or primary-
checkout ownership prevented an ordinary command. HTTPS origin was unchanged;
no proxy override or persistent Windows/Git/DNS/Environment change occurred.
Failed sandbox attempts are excluded from successful native authority evidence.
No provider/live-source authority is inferred from Git access.

## Custody and remaining scope

B remains disabled. The minimal private operation/B/time mapping and safe
receipts are retained for future reconciliation; passwords are not retained.
Task-local helper files contain no report body or stored password. Operation and
normal authentication/audit retention follow implemented contracts; they are
not promised automatic deletion after seven days. No backup or local report
copy was opened, downloaded, deleted or extended by this task.

| Existing custody object | UTC deadline | Beijing deadline |
| --- | --- | --- |
| R2 br-empty-cloud-ardwji9z | 2026-09-22 00:13:59.317150 | 2026-09-22 08:13:59.317150 |
| Parent; br-snowy-credit-arlislu6; br-old-paper-ar7pfas0 | 2026-09-22 16:29:28.551199 | 2026-09-23 00:29:28.551199 |
| Original JSON and (1) JSON | 2026-09-22 16:32:25.113694 | 2026-09-23 00:32:25.113694 |
| Original Markdown and (1) Markdown | 2026-09-22 16:33:15.021781 | 2026-09-23 00:33:15.021781 |

All existing backups predate this disablement. Any separately approved future
restore must reconcile subsequent disablement/revocation, deletion, cost and
schema changes before public access; an old active-B copy is not a current
recovery point. The retained operation now causes the existing downgrade guard
to refuse; no downgrade was attempted and no history was deleted to bypass it.
No TTL, reminder, automation, new backup/compute, deployment or restart was made.

Research remains closed; gpt-5.6-luna/openai==2.54.0, unknown cost handling,
seven report families, explicit provider/Steam choices, English UI/report,
original artifacts/latest-five/v1/v2/lineage and G18F.1/F.2/G18L.3 boundaries remain.
IGDB/Wikidata/Twitch/Steam/OpenAI research requests were zero. Auth0 use was only
normal login/logout, never management, account deletion or tenant configuration.

This closes only one ordinary B disablement and the actually observed session,
login-rejection and bounded preservation checkpoints. Real owner export, scoped
deletion/full closure and cross-provider/backup lifecycle remain R4 work.
R5 public authentication/mail/abuse/support/default-no-paid admission; R6 human
feedback/value/source/security/privacy/dependency/browser acceptance; R7 precise
version/runtime/evidence/rollback/limits plus separate visibility/tag/Release;
and R8 finite operation/security/recovery/data-request maintenance remain open.
Public v1.0 remains the goal, not a permanently restricted-account substitute.

The target_market/platforms warning family and exact temporary Starlette/AnyIO
filter/removal conditions are unchanged. The historical 30-second session
failure's root cause remains unresolved; this run's success is not its repair.
G17AH is the sole 34-row authority; G17AG is OMITTED BY USER — NOT PASSED.
DA/6a/6b/W8, FullL3/generic proof/ProjectPG/enterprise HA are not collectively
closed or reordered. Existing v0.9 tag/Release is untouched.

Delivery was authorized, but no executable tag or Release contract was part of this slice.
