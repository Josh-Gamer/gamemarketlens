# Phase 6G — R5: Independent Password-Change Revalidation and Controlled Production V2 Adoption

## 2026-09-24 UTC — approved continuation, implementation in progress

The author approved independent on-demand password-state revalidation and, after
one exact external-parameters confirmation, production V2 adoption in this task.
Account callback error pages and full closure remain separate. This continuation
supersedes older planning statements requiring a separate implementation slice;
it does not supersede historical failures or grant unconfirmed external actions.

Starting main `35dccb571b8029e2ea64124bf4fd0285ebc5cee7`,
tree `e761e7b34c163faff70b5be9bbf153f8737bad14`, sole parent/runtime
`03ac7958ddc8bb94ee82c27e44c44b0c6b39db99` were verified by native fetch,
FETCH_HEAD, main, origin/main, direct remote and GitHub. Runtime tree
`0473b79f647133034119cb9e3681360a356bbaf7` has parent `19d56a0`.
Assigned worktree was clean and main ahead/behind 0/0. A fresh local branch owns
this slice; direct FF/main-only delivery, actual material CI and external adoption
remain pending. Production archive remains r4oc0019/active V1, not a fresh DB read.

## Supplier facts, selected design and outstanding live evidence

Official sources were read afresh on 2026-09-24 UTC. No Management API user GET,
token POST, real authentication/reset, provider configuration or production SQL
was performed for this table.

| Subject | Supplier fact | Selected project design | Still requires live evidence |
| --- | --- | --- | --- |
| Exact target | [Get a User](https://auth0.com/docs/api/management/v2/users/get-users-by-id) accepts URL-encoded ID and fields/include_fields. [Exact-user guide](https://auth0.com/docs/manage-users/user-search/get-users-by-id-or-email) describes immediate consistency for successful writes. | Exact bound issuer/subject only; no email lookup/search/export. Fixed host and audience. | Formal tenant/connection, field-selection response and approved identities. |
| Password time | [Profile schema](https://auth0.com/docs/manage-users/user-accounts/user-profiles/user-profile-structure) identifies a database-only date-time absent at account creation. | Only the top-level property. Missing/null/invalid/future/regressed values fail closed; absence is not a safe never-reset assertion. Preserve fractional precision and conservative ceil cutoff. | Actual timestamp precision and visibility after the selected self-service reset. |
| Other paths | [Password guide](https://auth0.com/docs/authenticate/database-connections/password-change) distinguishes interactive reset and direct Dashboard/API change. Social/enterprise reset belongs to the IdP. | Standard adopted database connection only; reject linked/multiple identities. | Administrator, API, import/custom DB and external IdP paths are NOT VERIFIED; one self-service test cannot cover them. |
| Search | [Auth0 Support](https://support.auth0.com/center/s/article/User-Search-and-last-password-reset) excludes this property from searchable fields. | No scanning or periodic jobs. | None; search is outside this implementation. |
| Token | [Management tokens](https://auth0.com/docs/secure/tokens/access-tokens/management-api-access-tokens) fixes the Management audience, configurable lifetime (default24h), and separate audience quota rules. [Production tokens](https://auth0.com/docs/secure/tokens/access-tokens/management-api-access-tokens/get-management-api-access-tokens-for-production) uses a backend M2M client. | Independent M2M, read:users only; reuse actual expiry conservatively; no retry/redirect/logged bearer. The scope may read tenant users; exact targeting is an application restriction. | Actual app/grant, lifetime, tenant plan, rate headroom and USD0 terms. |
| Freshness | No documented password-method-specific elapsed-time SLA was established. | valid_until=request start+600s, including HTTP/lock/commit delay; strict expiry, no stale grace. No activity or auth_time renewal from checks. | End-to-end15-minute worst-case guarantee NOT ESTABLISHED. |

## Implementation and verification ownership

Reuse V2 I/D, signed fresh-auth proof, monotonic cutoff, original user/session/cost
locks and existing R4/C17 owners. Add one migration after r5su0021, independent
observation provenance, bounded persistent claims/budgets and a separate narrow
execution capability. Preserve receiver's four functions and immutable migrations.
Exact catalogs, operator transition and strict wire admission must match the new
revision; never broaden unknown revision acceptance.

Provider I/O occurs outside user/session/cost locks. Completion rechecks identity,
request/version, expiry, owner/cutoff and original authorization. At most one
in-flight check per identity, with persistent tenant admission and budgets; failed
or unknown calls consume their permits. No safety success is inferred from memory
or an uncertain commit. Old graph/configuration/SQL cannot bypass adopted policy.

Ordinary logout and lawful settle/close do not depend on provider availability.
Protected reads, issuance, explicit business admission, each source/model dispatch,
publication, sensitive intent consumption and actual C17 submit retain their own
transaction guards. Freshness failure is unavailable, not proof of a password
change; original valid credential, I/D, disabled-account and cutoff refusals remain.

Local work owns interpreter health, focused lint/types/tests, dedicated synthetic
PG/migration/roles/concurrency and actual components. Actual material CI owns full
applicable suites. Initial interpreter probe used the wrong distribution name;
correcting it to pyproject's game-market-intelligence-agent passed editable-root,
module, interpreter and site checks without environment changes.

## 2026-09-24 UTC — material implementation and local evidence

The additive `r5ir0022` follows unchanged `r5su0021`. Four forced-RLS tables
own required policy, shared UTC-day budgets, request provenance and observations.
The separate NOLOGIN capability `gmi_password_revalidation_runtime` exposes only
state/claim/permit/complete/confirm to its independently provisioned LOGIN; it
has no table DML, schema CREATE or operator privilege. The receiver remains at
four executable functions. Complete catalog SHA-256 is
`01f867adaffc16f830b2c23c9fe58cc6bf0abb9aff06b5faed398a7eb48e6f13`,
including three session triggers; finite counts are 29 tables, 284 columns,
488 constraints, 73 indexes, 91 policies and 54 functions.

Configuration adds only `GMI_BFF_PASSWORD_REVALIDATION_MODE`,
`GMI_BFF_PASSWORD_REVALIDATION_CLIENT_ID`,
`GMI_BFF_PASSWORD_REVALIDATION_CLIENT_SECRET` and
`GMI_BFF_PASSWORD_REVALIDATION_DATABASE_URL`. Disabled mode reads no optional
secret and constructs no Management client. Candidate startup requires an exact
separate principal, fixed Auth0 binding and matching persisted requirement.
The operator helper atomically adopts V2 and required compensation behind the
original closed/drained barrier and fixed request receipt. The former seven-
argument transition refuses on this revision. Installation alone keeps V1.

The client/gateway and existing BFF, auth/UoW, source/cost and joint execution
owners preserve the original worker and execution deadline. The 10-second
check includes token, GET and DB work, with a reserved bounded cancellation
drain. Tenant admission permits one check at a time and a five-second crash
drain; GET/token minimum spacing is one/ten seconds. Persistent daily limits
are operator inputs, with no refund after unknown completion. Export adds only
owned request provenance; raw profile, token, secret and digest are excluded.

Local acceptance on dedicated PG 18.6 attempt 20 passed 38 named gates plus the
additive migration chain. It first starts the actual configured graph at
`r4oc0019` with active V1 and zero Management client construction, then upgrades
through `r4jg0020`, `r5su0021` and `r5ir0022`. It covers no-notification
cutoff, both notification/read orderings, fractional monotonicity, actual
post-commit reconciliation, concurrent workers, Windows query cancellation,
expiry/lock deadlines, disabled/rotated/revoked sessions, limits and principals.
Actual BFF requests prove 401/409/503, explicit retry and ordinary logout.
Actual source/model/publication owners preserve legal settle/close. Reused C17
HTTP/collector/PG assertions prove submit revalidation, a new input-scope root,
original-byte preservation and replay refusal. All provider/source/model traffic
is synthetic MockTransport; synthetic daily caps are 24 GET and six token permits,
not proposed live or ongoing-service authorization.

Focused suites passed 222 tests for client/config/export/security compatibility,
50 existing graph/joint/policy tests, and 102 changed-test cases; these overlap
and are not summed. Ruff format/lint passed; strict affected typing passed
37 files after the test-helper correction. Actual material CI, deployment and
production adoption remain pending at this checkpoint; full local suites are
not repeated because actual CI owns them.

Earlier attempts remain failures. Fixture errors included unique PKCE reuse,
rate/drain timing, signed-auth attempt chronology, required wire fields and old
schema/config literals. Windows cancellation exposed closed-socket polling and
a still-active PG query; bounded cancellation and selector cleanup fixed both.
An expanded C17 fixture initially reached the offline SDK-constructor guard;
the accepted case reuses its wire assertions through MockTransport while the
guard stays active. A focused typing failure in the test Mapping helper was
corrected without changing production behavior. No assertions, retries, skips,
worker contracts or production timeouts were weakened.

The external confirmation table must still name actual objects, budgets, UTC
window, configuration/deploy count, ongoing service authority and custody before
the first new external mutation or business API call. V1 remains the production
archive until fresh authorized verification proves otherwise. Real supplier
signal, production wiring, production no-notification causality and worst-case
15-minute latency are separate, unexecuted acceptance items.

## Custody and retained boundaries

Fresh clock at start was 2026-09-24T17:23:10Z. Reviews and two old backups expire
Sep25T16Z; R5 reset evidence Sep26T16Z; ITAD Sep27T16Z; registration mail Sep28T16Z;
GPT-6/OpenCritic originals/receipts Sep30T16Z. Recheck actual UTC before external
work and closing. No old private artifacts, helpers, receipts or .env were read.
No copying, deletion, extension, TTL or reminder is authorized implicitly.
Service credentials and durable security records have separate ongoing custody.

G17AH remains sole34-row/DA; G17AG is OMITTED BY USER — NOT PASSED.
DA/6a/6b/W8 remain open; generic proof scheduled=0. B remains disabled. Research,
global quotas and signup stay closed. No games, models, reports, extra funding,
full closure, callback error pages, PR, remote feature branch, tag or Release.

Delivery was authorized, but no executable tag or Release contract was part of this slice.
