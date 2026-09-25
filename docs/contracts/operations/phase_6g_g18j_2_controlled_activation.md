# Phase 6G-G18J.2 — Controlled-Account Activation Navigation Correction

## Approved boundary and observed failure

2026-09-13. The author approved this bounded source correction, tests, Git
delivery and redeployment after inspection of the actual hosted failure.
Baseline B is `df3bdf8a128c93b330c006b7d2030fc88ddc966f`.
This is the second source compatibility correction during G18J; the earlier
unnumbered shutdown correction and its history are unchanged.

The protected application was live at
[the portfolio origin](https://gmi-portfolio.onrender.com).
A real Sign up produced initiation HTTP 200, Auth0 redirects, an
`invalid_request` callback and HTTP 303 back to the anonymous application.
Targeted dedicated-tenant Auth0 Logs readback found eleven Failed Login events
between 2026-09-13 10:36:03.654Z and 10:42:03.145Z with the exact description:

> this connection does not support signups (incompatible screen_hint)

The existing adapter sent `screen_hint=signup&prompt=login`, while the dedicated
database connection had Disable Sign Ups enabled. Returning to the foreground
correctly triggered session revalidation; that behavior is not the failure.
No new authentication attempt was made during diagnosis or offline correction.

Auth0 documents that `prompt=login` opens login, while combining it with
`screen_hint=signup` opens signup.
[Universal Login navigation](https://auth0.com/docs/authenticate/login/auth0-universal-login/universal-login-vs-classic-login/universal-experience).
Pre-created Auth0 accounts still need the original BFF `sign_up` intent to
create their own verified PG binding. Sending `sign_in` instead cannot activate
an unbound account.

## Source ownership and exact behavior

The pure adapter in `authentication/auth0_profile.py` accepts the explicit
boolean `controlled_account_activation`, default false. Only for a `sign_up`
intent with this option true does it omit `screen_hint=signup`; it retains
`prompt=login`, the exact connection and all eight original OIDC pairs.
Non-boolean input fails closed. Default signup and ordinary sign-in parameters
remain unchanged. Profile fields, C1 policy and Action source are unchanged.

`api/bff_auth_runtime.py` owns the validated immutable HTTP configuration option;
`api/bff_auth_http.py` forwards it without changing the stored initiation intent.
`protected_app.py` and `protected_web_app.py` carry a default-false Python
keyword through explicit composition. The validated enabled Render launcher
selects true. There is no new environment variable, frontend control, endpoint
or request-body option; ambient configuration cannot turn it on.

Original state, nonce, S256 PKCE, signature, issuer, audience, verified email,
C1 password evidence, transaction cookie, callback consumption, first binding,
owner and session issuance remain the security owners. The correction performs
no manual PG identity insertion, schema/migration change, public-registration
enablement, key rotation or C1 edit. Disabled mode remains zero routes; enabled
composition retains 25 protected operations and its admitted static bundle.
The existing twelve-operation research barrier remains 503 before dispatch.

## Verification and limits

Formatting and lint passed across 409 Python files. Strict mypy `src tests`
passed across 383 files. Focused original Auth0/BFF/Render tests and the new
controlled-activation regression module passed 488/488, including 24 new cases.
The first format/lint check identified only formatting in the new test file;
literal formatting corrections resolved it before the passing checks.

Regression evidence covers exact default/controlled navigation pairs and
immutability, cross-attempt substitution rejection, strict boolean validation,
Render versus generic composition, unchanged route count/lifespan/research
closure, unbound sign-in rejection, one first binding, callback replay rejection,
subsequent sign-in reusing the same owner, and denial of bad issuer, audience,
nonce, email verification, C1, expiry, signature, state and cookie.

The corrected canonical full backend run passed 6725/6725 in 258.61 seconds,
with one existing Starlette deprecation warning. The initial full invocation
returned 6709 passed / 16 failed in 291.24 seconds because the
repository-external working directory broke fifteen Alembic script-location
checks and one relative source-file check. Exact errors were missing
`alembic` and `src/game_market_intel/services/projects.py`. This was a test
launcher preparation defect; that run is not a pass. The corrected invocation
restores the canonical backend working directory without changing production
code, tests, assertions or timeouts.

Tests use worktree-owned Python, canonical child environment isolation and
collection-early network/OpenAI guards. Temporary files, basetemp and logs use
a fresh external task directory. A file audit guard prohibits private .env access
outside task-owned synthetic fixtures. Focused/full logs and caches are retained
outside Git. A restricted-shell progress-log read was denied; the authorized
host read succeeded. That read failure is excluded environment evidence.
No real source/model call, database connection or Auth0 login is part of these
offline tests. Tests use original protocol/runtime logic with fake transport and
UoWs; this does not prove a real Neon identity binding.

No frontend/dependency/Environment/CLI/extension code changes are included;
their full suites and exclusive-PG migration verifier are not rerun. Existing
migration `g17aj0013` and the original Action remain unchanged. Hosted navigation,
actual verified C1, first Neon binding and authenticated session must be verified
after deployment; offline success is not full G18J acceptance.

## Retained cloud checkpoint and next acceptance

Before this correction, the existing free service was live from B with actual
`GMI_BFF_MODE=auth0`. Anonymous HTTPS root, admitted JS/CSS and same-origin session
bootstrap returned 200; bootstrap reported unauthenticated. HTTP redirected 301
to HTTPS. An initial bootstrap probe without Origin/Referer correctly returned
403; it is not a successful bootstrap. The earlier attempted enablement that
still deployed disabled mode remains a failed attempt, superseded by actual
enabled entry evidence.

The dedicated Neon Free database completed the original migration and runtime
role admissions through the separately authorized user-assisted workflow.
One dedicated Auth0 database identity was created and verified by the author.
The original rendered C1 Action was deployed and attached. Secrets and long-lived
keys were saved by the author server-side and separately backed up; no secret
values are included here. Actual PG identity/session activation remains unproved.

At least eleven authorization failures are now evidenced, superseding the earlier
two-attempt estimate. Keep the original cumulative limit of twenty authorization
flows, two controlled identities and ten auth emails; do not reset budgets for
this correction. One verified identity and at least one verification email are
known; do not claim an independently exact total email count. Source/model calls
remain zero. Further authentication attempts are deliberate and budgeted.

Deploy the verified final pushed commit manually to the existing service, keeping
Auto Deploy and Blueprint Auto Sync off and retaining all existing keyrings.
First verify the login navigation once, then hand password entry to the author.
The account must return through the original callback and establish its own
application session before any first-binding gate is marked passed. Subsequent
controlled identity/session, research-barrier, restart, shutdown, cold-start and
data/recovery gates remain separately incomplete.

No new resources, paid upgrades, public signup, mail integration, source/model
requests, automatic retry loop, PR, tag or Release are part of this correction.
Direct fast-forward Git delivery and compact status readback belong in
PROJECT_HANDOFF.md and milestone history; cloud acceptance remains bounded.
