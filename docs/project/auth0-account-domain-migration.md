# Auth0 domain and account-preserving issuer migration

Status: implemented and adopted in production on October 1, 2026; bounded
synthetic acceptance and account A's real continuity check are recorded below.
This is the primary record for the author's explicit approval to preserve accounts,
migrate bindings, and switch to login.gamemarketlens.com. The preceding
[presentation record](login-library-research-ux.md) owns items 1–9's UI acceptance.
The live observations below supersede only this record's earlier UNRUN cutover
status. Historical credential windows are not reused.

## Behavior and scope

The hosted Auth0 flow retains exact issuer validation. The new identity issuer
does not become a runtime alias for the old one, and email is never an account
join key. Additive Alembic r5ic0031 follows r4pa0030; its explicit transition
changes each existing external identity's issuer while preserving its identity
UUID, subject, internal account UUID and report ownership. Disabled accounts
remain disabled. Canonical reports/artifacts, membership, five-slot capacity,
cost history and password cutoffs are preserved.

The migration requires the restricted migration LOGIN, exact SC3 catalog,
closed registration, operator-attested service quiescence, drained research and
password requests, and a reviewed count/hash of all old-issuer identities.
One tenant and one identity per account are required. Unknown hashed password
signals, changed inventory, conflicting identities and uncompleted work reject
the operation. No email matching, new account, membership grant or quota reset.

A transaction savepoint contains temporary schema-owner policies and fixed-table
locks; policies are removed before commit and the full SC3 catalog is checked
again. Existing FORCE RLS, ACLs, function bodies and
gml-security-v3-private/f8166d6deb345033e3e32b84e91e75ba63f5a714af8812da10c0f362e3cb0ba4
remain. Fixed unchanged columns are compared by in-database hashes. A caught
failure cannot accidentally commit temporary access or a partially changed account.

Known password signals are copied to their new issuer/subject hash while retaining
the old signals and timestamps; first-binding hashes move without resetting trusted
history. Unrevoked application sessions are revoked, unfinished OIDC attempts fail,
pending revocation intents are cancelled, and cached password observations expire.
Previously revoked sessions and numeric/reset/absence history are not made valid
again. Everyone must sign in again after cutover. Downgrade is refused; recovery
requires a reviewed forward repair that preserves revocations.

## Independent Management transport

Optional GMI_BFF_PASSWORD_REVALIDATION_TENANT_ISSUER pins the canonical default
Auth0 tenant origin separately from GMI_BFF_ISSUER. Custom identity domains require
this explicit setting. The Management token endpoint and API remain on that same
tenant origin and use its api/v2/ audience. Disabled revalidation does not read the
optional setting; existing default-domain configuration remains compatible.

This follows Auth0's [custom-domain feature configuration](https://auth0.com/docs/customize/custom-domains/configure-features-to-use-custom-domains):
the authentication domain changes token issuer and old hosted sessions require
reauthentication. It does not justify relaxing token validation or changing the
Management API's audience to the custom hostname.

## Bounded verification and retained failures

Local feedback: 124 focused tests passed, including ten migration-graph owners
and the new domain/password boundaries; a subsequent 21-test affected run passed
the explicit tenant-setting parse and secret-redaction case. Final six-root
focused mypy and full backend Ruff/805-file format checks passed. Full
backend/platform typing and canonical offline CLI are owned by the actual
material CI, not duplicated locally. Browser/real200%/native PDF acceptance was
not rerun for this backend identity slice. At that synthetic checkpoint the
production migration was unrun; the later live adoption below supersedes that status.

The task-only PostgreSQL 18.6 verifier is
`backend/tools/verification/issuer_cutover_pg.py`. It uses fresh labelled loopback
containers, canonical offline child isolation, mock Management HTTP and signed
synthetic OIDC; no production SQL, real provider calls or model calls. Its final
expanded run passed on October 1 at 03:22 UTC:

- two original account UUIDs and both saved report/artifact sets survived;
- wrong-issuer signed tokens returned 401; new-issuer login returned 303;
- new sessions reopened each owner's original report and rejected the other owner;
- old active sessions were revoked; prior revocation reasons survived;
- SC3 admission passed for application, receiver, checker and operator consumers;
- missing/changed plans, still-draining checks, unmapped password signals and
  application-principal migration were rejected;
- an injected exception after all writes rolled back every one of the 34 fixed
  table snapshots, even when the caller caught it and committed the outer scope.

Retained diagnostics: the first two PG runs reached migration/catalog checks but
failed a verifier assertion that wrongly expected a 303 for a deliberately
wrong-issuer token. The second run localized the redacted lifecycle error; the
HTTP contract requires 401. After correction the third run passed. The fourth
run added registration-closed and post-write rollback checks, then correctly
rejected the bootstrap fixture's open registration. The fixture was explicitly
closed and expected rejection categories tightened; the fifth run passed.
Initial focused typing found two test Mapping override errors; fixed with the
actual Mapping interface. Scoped Ruff line-wrap/import/format findings were
corrected without weakening assertions, workers, timeouts or retries.
No failed attempt is relabelled as passed.

## Production execution order

1. Observe the delivered material CI and current deployed code. Keep the current
   default issuer until the migration window starts. The Auth0 managed domain and
   exact DNS CNAME have already been verified; do not recreate DNS or upgrade plans.
2. Use fresh, private in-memory migration credentials within a newly bounded
   window. Do not read old .env files, reuse expired helper custody, display
   passwords or record full account rows. Connection timeout defaults to 15 seconds;
   bounded 20–30 seconds needs an observed reason and must fit the window.
3. Quiesce the application and coordinate the password-change Action so no
   old-issuer work or notification can race the transition. Keep public signup
   closed and wait for existing source/model/password work to drain.
4. Call review_issuer_inventory through the restricted migration connection, then
   roll back its locks/temporary policies. Review only the bounded count/digest.
   Supply an IssuerCutoverPlan with that exact inventory, tenant, connection,
   application origin, old/new issuer and explicit quiescence to Alembic through
   config.attributes["gml_issuer_cutover"]. Run r5ic0031 transactionally, once.
   No automatic replay after an unknown commit; inspect revision/catalog first.
5. Update GMI_BFF_ISSUER and the exact OIDC endpoint origin to the verified custom
   domain, set the separate default-tenant Management origin, and align the
   post-change-password Action's issuer. Preserve secrets, callback URL, claim
   namespace, database roles, memberships and policy budgets. Restore service
   only after exact config/catalog checks.
6. Complete a real new-domain login and independently reopen original reports
   under the same account. Check password-revalidation transport and old-session
   rejection without generating research or deleting reports. Record actual
   deployment/schema/readback receipts separately from synthetic acceptance.

An empty inactive installation can advance without an account migration plan;
an active populated database cannot. There is no automatic startup migration,
generic schema downgrade, new backup, public registration, tag or Release.
Earlier source rights, retained-object obligations and omitted human gates remain.

## October1 production adoption

The author completed a new hidden-input terminal credential handoff. Its
03:52:23–04:22:23 UTC window was process-only; the helper was explicitly closed
after commit/readback, and zero helper Python processes remained. The blocked
Chrome loopback form received no password and performed no migration; no browser
protection was disabled. No credential or complete private account row was read
into the agent output or repository.

Render first showed migration code e3aa7c8 Live in dep-daut8olg1s2s73d1f670.
Maintenance returned HTTP503; the service was then suspended and the UI offered
Resume Web Service. Inventory review ran once and rolled back: four external
identities, digest
149cdc66e04fd3138306d1c4ea91da38492b13853be3673945e8b7ac42d4a1ed.
The reviewed transition committed once at03:58:39Z; independent fresh-connection
readback returned r5ic0031 / SC3 admitted. Fixed data-preservation hashes and
session revocation checks passed inside that transaction. This is not a new
backup, recovery drill, or proof about outside password events.

The post-change-password Action's sole issuer literal was changed to
https://login.gamemarketlens.com/ and deployed; the UI reported up to date.
Its tenant, connection, key ID and secrets remained unchanged. Render saved and
independently reread the new GMI_BFF_ISSUER, exact new OIDC origin list, and
GMI_BFF_PASSWORD_REVALIDATION_TENANT_ISSUER pointing to the original default
tenant. No audience, permissions, memberships, source allowances or session
duration was expanded.

Resume deployed df74d48 as dep-dautlnd9fdbs73abg3og, started04:00:29Z,
duration1m43s, with Live / Deploy succeeded. After maintenance was disabled,
readiness returned204/empty. Custom-domain discovery independently returned
the new issuer and same-origin authorization, token, JWKS and logout endpoints.
The old application session displayed signed out after reload. The branded
/login entry opened login.gamemarketlens.com/u/login/identifier with the GML
logo and welcome text.

The author then completed account A login. The agent observed signed-in state,
all five existing reports, and reopened the original 007 First Light body.
Read-only metadata still showed report-9b5ece12c1ff and the original saved time
2026-10-01T01:19:49.546068Z. Fourteen chapters, original source limitations and
the admitted image remained visible. No report was generated or deleted.
Other owners' real sign-ins and a real password-reset exercise were not run;
the earlier synthetic owner-isolation/password boundaries remain separate.

## Remaining report work

The author additionally approved items 10–14: game names in download filenames,
readable/collapsible limitations with honest chapter statuses, clearer Wikidata
observations, more admitted screenshots and zero-image robustness, Traditional
Chinese UI, and locale-aligned English/Simplified/Traditional report/PDF variants.
AI translations must be labelled, retain originals/provenance and citations, and
remain distinct from supplier quotations. These are continuing slices; this
identity migration does not claim they are implemented. Edition/base-game
research, preparation artwork and pre-generation Steam age checks also continue.
