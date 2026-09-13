# Phase 6G-G18J — Free-Tier Cloud Deployment and Controlled Identity Acceptance

2026-09-13. **The protected application is deployed; bounded controlled identity
and session acceptance is complete. Research remains closed.** This records
actual approved cloud work, not full report, commercial or Release readiness.
The [G18I guide](phase_6g_g18i_portfolio_free_deploy.md) retains its original
prepared-only history and operating/data contract. Its shutdown correction and
[G18J.2 activation correction](phase_6g_g18j_2_controlled_activation.md) retain
their separate source/test/delivery evidence.

## Actual resources and running revision

| Resource | Observed dedicated target |
| --- | --- |
| Application | [https://gmi-portfolio.onrender.com](https://gmi-portfolio.onrender.com), one same-origin protected React/FastAPI service. |
| Render | gmi-portfolio, srv-daj0dkm7bikc73aac6g0; Oregon, Free compute, Hobby workspace. Blueprint exs-dairu8p5efls73en668g. |
| Live revision | 0a0deae36f383a9ff381c7847ca3b1e2257f7c4a; deployment dep-daj8dquk1f9s73clllo0. |
| Neon | gmi-portfolio, spring-water-72485860; production branch br-square-heart-armkku0s; database gmi_portfolio; AWS Oregon/us-west-2, Free. |
| PostgreSQL | 18.6 observed during provisioning; original migration g17aj0013 and original restricted runtime roles. |
| Auth0 | Dedicated Free development tenant dev-te4jlf78n2vyb8mg, US-5; one Regular Web Application gmi-portfolio and one database/password connection. |

The live revision is the final pushed G18J.2 status commit, whose production
correction is 8f3b54e22bba3827d45640af510ceb89eee0dcd9. The live revision's tree
is 643235fcaf81b06207e0ba25e4ea797602442499. The later factual M/S record commits
do not change these running production bytes or trigger another deployment.

The repository root is used; native Python 3.13.11 and Node 24.14.1 were observed
in the platform build. The original protected build and render_entry start
commands remain. One Uvicorn worker binds 0.0.0.0:10000, with proxy headers and
access logs disabled. Runtime startup/admission completed. The precise Linux
distribution/release was not independently read; no Shell/SSH substitute or
new diagnostic endpoint was introduced.

Auto Deploy is Off, Blueprint Auto Sync is No, PR previews are Off.
There is no disk, worker, cron, keepalive, new domain or paid add-on. The author
confirmed no payment method for the selected free accounts. Source/model call
budget and actual calls remain **0**. Existing server-side credentials and
long-term keys were entered and privately backed up by the author.

## Database and identity configuration

The author-assisted direct-TLS migration receipt
migration-20260913T051653183323Z.json records acknowledged commit at g17aj0013,
revoked temporary bootstrap privileges, all three original runtime admissions,
eight tables with required owners/RLS/FORCE RLS, fourteen function contracts,
thirty-two policies and owner-context commit/rollback reset. The existing
operator membership was supplied without adding an operator password to the
Web service. No identity/report seed, manual identity INSERT, migration rerun
or schema alteration was used for the successful browser activations.

Auth0 public signup remains disabled on Username-Password-Authentication.
The application uses only the original authorization_code/password profile,
RS256, client_secret_basic and its exact HTTPS callback. Google login, passkeys,
public registration and a custom mail provider were not enabled.
C1 gmi-portfolio-c1, Action d9740a42-e71c-43ad-99d3-61ee520de489, uses deployed
Version 1 / Node 22 attached to Post Login. The complete original profile-bound
renderer output was compared: 3,531 bytes, 98 lines, SHA-256
cba1f9cab1cfe30b1ced0b8209f131a32707d14704998d3afa14ea53ba153420.
Client/connection/strategy, verified email and password-method predicates,
the exact session-attestation claim and the no-organization condition remain.

Both author-controlled users completed real email verification; fresh dedicated
user-detail badges showed Verified. The original sign_up intent authenticated
each pre-created account and created its own PG binding/session through the
callback. Auth0-console login alone was never counted as GMI login.

## Bounded actual acceptance

| Gate | Actual observation |
| --- | --- |
| Disabled entry | Initial disabled deployment built and started; root returned the canonical application not_found/404 with no public shell. An attempted enablement that still ran disabled was not counted as enabled acceptance. |
| A: public protected entry | HTTPS root, admitted JS/CSS and same-origin anonymous session bootstrap returned 200; protected build marker present. Root no-store/nosniff; initial missing-Origin bootstrap returned 403 as required. |
| B: first controlled identity | Test User A completed first binding at 12:18:58.395824 UTC; actual Chrome bootstrap and reload confirmed its application session. |
| C: second controlled identity | Test User B completed at 12:39:48.919592 UTC. PG aggregate: two completed activations, distinct owners, external identity bindings and activation sessions; browser session markers differed. |
| D: own-session lifecycle | Each own inventory showed one current session and zero other sessions. B rotation returned 200, retained the logical session and incremented counter 0 to 1; A stayed at 0. B logout returned 200, reload stayed anonymous and PG recorded user_logout revocation; A remained unrevoked. |
| E: cross-account session denial | B attempted to revoke A's session: fixed BFF service_unavailable/503; neither session was revoked and B's rotation counter stayed 1. Old session summary/inventory/workspace were cleared or hidden during account transition and logout. |
| F: research barrier | Sixteen explicit search/direct/regeneration/pairing/submit probes returned the exact fixed research-disabled 503 and no-store before dispatch; the same sixteen passed after the deliberate restart. No source or model request occurred. |
| G: deliberate restart | One Restart service action, event displayed 20:53 local time. Same service/revision; browser reload retained B's authenticated logical session and PG/key continuity. Startup/server-running markers were observed; no fixed configuration/resource-failure marker. |
| H: natural idle/cold access | No observed browser app request from the conservative 12:57:37 UTC baseline until the sole initial reload at 13:15:00.166 UTC. Render displayed its waking interstitial. Root 503 at +1.7 s and +47.9 s, root 200 at +83.8 s, session 200 at +85.5 s. Final UI remained anonymous after logout. No keepalive or agent retry loop. |

Gate E used one temporary, exact Fetch interception of B's own confirmed
session-mutation request, changing only the target URL/method to the known
task-owned A session. Existing browser request headers remained unchanged;
Cookie/CSRF values were not read or copied. Interception was removed immediately.
This verifies that bounded negative operation and its PG non-effect, not a full
security matrix or real-report cross-owner isolation.

At final read-only database reconciliation: authorization attempts **15/20**,
owners **2**, bindings **2**, sessions **2**, revoked sessions **1**, reports
**0**, report artifacts **0**. Both permitted controlled identities are used.
At least two verification emails are known; historical author-initiated email
totals were not independently reconstructed, so no exact remaining mail balance
is claimed against the original ten-email ceiling. No extra auth/email request
was needed for cold-start or final ingress checks.

## Actual public ingress observations

Nine bounded requests addressed only the dedicated application; no internal
network scan, other tenant or credential-bearing request was used.

| Input | Observed result |
| --- | --- |
| HTTPS root with spoofed Forwarded, X-Forwarded-Proto, X-Forwarded-Host and X-Forwarded-For | 200, unchanged expected root bytes, no-store. |
| Same-origin anonymous session with those forwarding headers | 200, authenticated=false. |
| Missing real Origin, supplied X-Forwarded-Origin | Still 403; forwarded metadata did not supply origin authority. |
| Encoded asset prefix /%61ssets/ | 404, no-store. |
| Encoded session path /api/v1/%73ession | 400, no-store. |
| Encoded research prefix /api/v1/%72esearch-reports/ | Exact research-disabled 503, no-store. |
| Task Host in uppercase or with explicit :443 | Both 200 with exact root bytes. Upstream Host canonicalization is inferred from the deployed app's strict exact-host admission; preservation of original client Host bytes is not claimed. |
| Public HTTP with X-Forwarded-Proto: https | 301 to the exact HTTPS application root; the spoof did not bypass the edge redirect. |

The original adapter changes only ASGI scheme after exact-host/http admission;
it does not rewrite raw_path, client or forwarding fields and Uvicorn does not
trust forwarding headers. Encoded-path rejection and the canonical successful
requests corroborate those boundaries in this platform topology. Original
upstream bytes are not directly observable without additional instrumentation.
Render documents edge TLS termination, HTTP redirection and Free's lack of
private inbound traffic; the bound port is not a separately public ingress.
These statements apply only to the admitted Free/default-domain topology.
[Render TLS](https://render.com/docs/tls),
[Free service boundaries](https://render.com/docs/free).

The root's 537 bytes hash to
f86012601d5f938259e2f2829b7acca38ff30dbdf291de392196153c657c6289.
The admitted 659,066-byte JS and 33,838-byte CSS matched the protected bundle.
No credential or provider key was read into this record, frontend or raw HAR.

## Failures and limits retained

The rejected Free shutdown field and incompatible screen_hint failures remain
in their original correction records. Eleven pre-correction authorization
failures plus two corrected attempts that expired before callback completion
preceded the two accepted activations; authorization attempts retain their
eight-minute lifetime. Wrong-password submissions within one provider flow did
not create successful application sessions or justify weakening checks.
An early password helper input/commit uncertainty was resolved by read-back;
the first migration's original membership failure rolled back before the
acknowledged successful migration. No uncertain operation was silently called
successful or blindly repeated.

Chrome navigation was sometimes blocked and the author completed the requested
navigation/login; those failures are not application passes. A restricted
command-runner HTTP probe failed to connect before an HTTP response. The
supported host execution path performed the exact authorized probes successfully,
without a proxy override, transport/configuration mutation or broader provider
permission. Those execution-surface incidents are excluded from passed evidence.

Cold access took about 86 seconds in this one observation; it is not a latency
SLA. Render Free sleeps after 15 idle minutes and shares 750 instance-hours per
workspace/month. Neon Free has 100 CU-hours/project/month and scales to zero
after five idle minutes. No-card quota exhaustion can suspend service/builds;
free capacity is not unlimited. Current recommendation is manual warm-up before
a scheduled demonstration, with any always-on paid change separately approved.
[Render Free](https://render.com/docs/free), [Neon pricing](https://neon.com/pricing).

Application shutdown-complete timing was not observed; the 25-second request
drain is not proof that total lifespan cleanup fits 30 seconds. Auth-phase
success does not measure generation peak memory, concurrency or future cost.
Full report generation, source/provider behavior, report/owner isolation with
real data, Steam/native upload/download, backup/restore/deletion, HA and full
commercial Model H/34-row/Release readiness are not accepted here.

## Data custody, continued use and delivery

Retain the service, database, tenant, both test identities and the author's
private long-term-key backups. No cloud resource or identity was deleted.
Only author-controlled test identity/session/audit state exists; no private
reviewer report is accepted. Report retention/deletion/export and verified
PG18 backup/restore must be rehearsed with actual report data before external
private use. An empty database is not report recovery evidence.

The G18I human-operated data procedure remains the actual declared fallback:
export requested own reports, stop/suspend the demo and revoke access, then only
with explicit owner approval dispose of the dedicated Neon dataset/branches/
snapshots, corresponding Auth0 users and author-held test dumps/exports.
This whole-demo reset is not implemented per-account erasure. Closing an Auth0
account alone does not delete PG identity/audit data or provider backups.
Participant agreement and provider retention limits must be recorded before
reviewer data; preserving other users requires an approved scoped deletion path.
No closure, dump, restore, retention reset or old private-evidence cleanup ran.

For changes, verify the applicable local composition/tests first, then push the
verified main commit and explicitly deploy that revision in Render. Check the
actual deployed SHA, startup, public shell and affected hosted behavior.
Opening the public URL tests only its deployed revision. Default local
filesystem/legacy recipes are not protected-login parity. Documentation-only
pushes do not require deployment while runtime bytes remain unchanged.

This material record and necessary current README/architecture/positioning/demo
alignment change no production, tests, schema, provider, dependency or execution
configuration. Required documentation was reviewed; AGENTS and sample_report
remain unchanged because their stable rules and synthetic schema are unaffected.
The record's UTF-8/LF, links, literal diffs, scope and privacy were checked.
No new runtime suite is claimed: the accepted G18J.2 Ruff409/mypy383/focused488/
full offline6725 results remain historical; frontend/CLI/extension/exclusive-PG
and native matrices were not rerun for these factual documentation changes.

Use direct fast-forward B to material M to compact status S, with main-only
push/read-back after each commit. B is the running revision above. M contains
this record and necessary current documents; only PROJECT_HANDOFF.md and
docs/history/milestone_history.md belong to S after the first push is verified.
The feature remains M; final commit identities live in those operational records.
No PR, remote feature, tag, Release or documentation-only cloud redeployment.

The next runtime candidate is minimal durable cost admission/reservation across
restarts, named eligible accounts, an operator kill switch and uncertain-result
handling. It requires its own approval and then an explicit source/model budget.
Do not enable research in this deployment slice.

Current successor: [G18K canonical domain](phase_6g_g18k_canonical_domain.md).
The author's later order is application domain, necessary CI with deployment
after passing checks, minimal durable cost control with an explicit model budget,
then public registration and verification/password-recovery mail. This pointer
preserves the historical cost-control candidate above and authorizes none of
those later capabilities. G18K distinguishes prepared code from actual cutover.

Delivery was authorized, but no executable tag or Release contract was part of this slice.
