# Phase 6G-G16Z.1 — SessionSvc-2A Future-Path Allowlist and Existing Export-Test Alignment Correction

## 1. Classification and starting authority

Phase 6G-G16Z.1 is an approved **docs-only**, **authority-correction-only**,
and **future-path-alignment-only** slice. It creates zero production runtime,
test modification, database or migration change, PostgreSQL execution,
provider execution, dependency or configuration change, application
composition, FastAPI or CSRF behavior, frontend, or WebExtension work.

The verified starting pushed `main` is
`277d2e7f6ba06cce87d6c8d177996df3f562d7fd`, titled
`docs: record Phase 6G-G16Z push status`, with tree
`2ac0eb573b42ac62aca378929e4fe4831cbc65e3` and sole parent
`fa1f6a20b7cf4de4842c07ff00c1a7d887ec71e4`. Native Git, direct remote, and
GitHub agree on that authority. Historical statements do not grant future
runtime approval.

## 2. G16Z delivery preservation

G16Z selected **Outcome B — Split SessionSvc-2 into two bounded runtime
candidates and freeze SessionSvc-2A as the exact first future runtime
contract.** Its material commit is
`fa1f6a20b7cf4de4842c07ff00c1a7d887ec71e4`, titled
`docs: freeze session-bound CSRF bootstrap contract`, with tree
`3a42628b72ecf4c9474a85d9cb061bff212973e4`, sole parent
`29b556d6eab18aed4fb4f0eb463dd8f74e2b8a3d`, and exact 10-path, 765-addition,
zero-deletion scope. Its pushed-status commit is the starting commit above and
has exact two-path, 323-addition, zero-deletion scope.

This correction does not reopen or replace G16Z's selected split:

```text
SessionSvc-2A:
Private Current-Session Proof Handoff and Session-Bound CSRF Token Bootstrap Core

SessionSvc-2B:
Same-Origin JSON Mutation Authorization Guard
```

G16Z remains planning and exact-contract authority. SessionSvc-2A and
SessionSvc-2B remain unapproved, unimplemented, and not started.

## 3. Exact contradiction

Current `backend/tests/unit/test_session_security.py` asserts the current exact
seven-name package `__all__` with ordered list equality. G16Z freezes a future
exact ten-name package `__all__`, but its pre-correction complete future
SessionSvc-2A path list omitted that existing test and therefore contained only
six paths.

Changing the future package export contract from exact seven to exact ten
necessarily changes the expected ordered value in
`test_package_exports_are_exact_ordered_and_secret_minimized`. The frozen
implementation path authority was internally incomplete even though the
current runtime and current test are correct.

## 4. Current test authority

The current test correctly requires this exact ordered list:

```text
ApplicationSessionTokenCodec
SessionHmacKeyring
CurrentSessionService
CurrentSessionOutcome
CookieDisposition
SafeAuthenticatedSessionContext
CurrentSessionResolution
```

It also correctly verifies that `_SessionHmacKeyRecord`,
`_DecodedApplicationSessionToken`, `_IssuedApplicationSessionToken`, and
`_CurrentApplicationSessionProof` are absent from the package root. G16Z.1 does
not modify, skip, weaken, or reclassify that test, and the test is not currently
failing.

## 5. Future ten-name export authority

The separately approved future SessionSvc-2A runtime must retain G16Z's exact
ordered package exports:

```python
__all__ = [
    "ApplicationSessionTokenCodec",
    "SessionHmacKeyring",
    "CurrentSessionService",
    "CurrentSessionOutcome",
    "CookieDisposition",
    "SafeAuthenticatedSessionContext",
    "CurrentSessionResolution",
    "CsrfHmacKeyring",
    "SessionCsrfBootstrapService",
    "SessionCsrfBootstrapResult",
]
```

This correction changes neither those names nor their order.

## 6. Corrected seven-path runtime allowlist

The exact future SessionSvc-2A Python source/test allowlist is:

```text
backend/src/game_market_intel/authentication/__init__.py
backend/src/game_market_intel/authentication/current_session.py
backend/src/game_market_intel/authentication/csrf.py
backend/tests/unit/test_current_session_service.py
backend/tests/unit/test_session_security.py
backend/tests/unit/test_session_csrf.py
backend/tests/integration/test_current_session_service_postgresql.py
```

These seven paths replace only G16Z's incomplete six-path arithmetic. No other
production, test, integration, verifier, migration, configuration, dependency,
API, frontend, or WebExtension path enters the future SessionSvc-2A contract.

## 7. Five-existing/two-new arithmetic

Future SessionSvc-2A modifies exactly five existing files:

```text
backend/src/game_market_intel/authentication/__init__.py
backend/src/game_market_intel/authentication/current_session.py
backend/tests/unit/test_current_session_service.py
backend/tests/unit/test_session_security.py
backend/tests/integration/test_current_session_service_postgresql.py
```

It creates exactly two new files:

```text
backend/src/game_market_intel/authentication/csrf.py
backend/tests/unit/test_session_csrf.py
```

The exact total is seven future Python source/test paths: five existing files
plus two new files.

## 8. Future export-test preservation requirements

Only after separate runtime approval, SessionSvc-2A must update the existing
test's expected export list while preserving all of these properties:

- ordered exact-list equality;
- all original seven names in their current order;
- the three G16Z public names appended in their frozen order;
- every existing secret/private-name absence check;
- new absence checks, as appropriate, for `_CurrentSessionProofResolution`,
  `_CurrentApplicationSessionProof`, `_CsrfHmacKeyRecord`,
  `_SessionBoundCsrfTokenCodec`, and `_DecodedCsrfToken`; and
- a secret-minimized package root.

Deleting the test, skipping or xfail-marking it, changing it to a subset or
unordered-set assertion, checking only for the three new names, dynamically
varying `__all__`, or accepting a full-suite failure is outside the contract.

## 9. Unchanged SessionSvc-2A security contract

G16Z.1 changes no private-proof handoff, public `resolve()` compatibility,
`_CurrentSessionProofResolution`, CSRF key family, `CsrfHmacKeyring` contract,
one-active/zero-to-two-retiring rule, 31-day boundary, `c1` wire shape,
`gmi.csrf.v1` HMAC, fixed digest/payload/token/length vector, private record
name, bootstrap API/result, failure mapping, privacy/repr boundary, PostgreSQL
acceptance ownership, SessionSvc-2B boundary, sequencing, database state, or
application state.

Candidate A/B/C/D/E decisions, Outcome B, the exact 2A/2B names and ownership,
and the OIDC/Auth0/AuthDB-4/BFF boundaries remain unchanged. SessionSvc-2A alone
would still not provide complete browser CSRF protection.

## 10. Zero-runtime impact

G16Z.1 changes documentation authority only. It changes no Python source, test,
integration script, verifier, Alembic revision, persistence contract,
configuration, dependency, FastAPI route or health capability, frontend,
WebExtension, provider execution, Cookie behavior, current browser
authentication, or CSRF runtime.

The current seven-name export test remains correct and unmodified. This slice
does not implement `csrf.py`, `CsrfHmacKeyring`, the private `c1` codec,
`SessionCsrfBootstrapService`, `SessionCsrfBootstrapResult`, SessionSvc-2A,
SessionSvc-2B, SessionSvc-3, OIDC, Auth0, AuthDB-4, or the FastAPI BFF.

## 11. Verification boundary

G16Z.1 executes documentation and static validation only. The following are
**OMITTED — NOT PASSED**: Automatic Setup, Python environment execution,
`pip check`, Ruff, mypy, pytest, Alembic execution, PostgreSQL, Docker, CLI,
frontend, WebExtension, browser, real Chrome, native download, SessionSvc-2A
runtime, SessionSvc-2B runtime, SessionSvc-3 runtime, OIDC, Auth0, OAuth, email,
live provider, penetration testing, deployment, backup/restore/PITR, and Gate 2.

Repository-recorded historical G16Y runtime/PostgreSQL evidence and G16Z
documentation/static evidence are not rerun and are not G16Z.1 runtime
execution.

## 12. Current-state preservation

G16Y remains Closed. SessionSvc-1 remains implemented, accepted, uncomposed,
and not user-facing. G16Z remains Closed as corrected planning and exact-contract
authority. SessionSvc-2A, SessionSvc-2B, and SessionSvc-3 remain unapproved,
unimplemented, and not started.

AuthDB-3 remains Closed. Database head remains `g16v0011` with 11 revisions, 6
business tables, 69 columns, 31 indexes, 25 policies, 13 production functions,
27 logical auth-function-owner ACL groups, and 11 auth-runtime EXECUTE
signatures. The current application remains filesystem-backed and
PostgreSQL-uncomposed at exactly 30 operations and 30 health capabilities, with
no current browser authentication, authentication Cookie, or CSRF.

Gate 1 remains Mixed / Narrow and Closed. Gate 2 remains mandatory, unapproved,
and not started.

## 13. Fixed v0.9 preservation

Annotated tag `v0.9-provider-neutral-game-research` remains tag object
`3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled to
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`. GitHub Release `370723421`, titled
`v0.9 — Provider-Neutral Game Research`, remains published, non-draft,
non-prerelease, latest, and has zero custom uploaded assets. G16Z.1 does not
move the tag or modify the Release.

## 14. Delivery boundary

The authorized path is direct fast-forward delivery from local-only branch
`codex/phase-6g-g16z-1-session-csrf-path-alignment`: one exact three-path
material correction, a fresh moved-main guard, fast-forward of local `main`, a
first main-only push and read-back, then one exact two-path compact status
correction and second main-only push. Delivery identities and push/read-back
claims are recorded only after those events.

No pull request, remote feature branch, merge commit, rebase, squash,
cherry-pick onto `main`, force push, tag, Release, asset, repository metadata,
visibility, ruleset, branch-protection, runtime implementation, or successor
implementation prompt belongs to this slice.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.

## 17. Later G17A implementation relationship

[G17A](phase_6g_g17a_session_svc_2a_csrf_bootstrap_runtime_foundation.md)
later implements exactly the corrected seven-Python-path SessionSvc-2A scope.
The five-existing/two-new arithmetic was honored, and
`test_session_security.py` updates the exact ordered public-export assertion
from seven names to G16Z's ten names without weakening private-name absence
checks. G16Z.1 remains Closed.

## 18. Later G17A.1 authority-path relationship

[G17A.1](../reports/phase_6g_g17a_1_g16z_path_portability_correction.md) later changes
only G16Z's current repository pathname to
`phase_6g_g16z_session_svc_2_contract_freeze.md`. The G16Z content and blob stay
unchanged; the former pathname remains truthful where it records exact
historical commit scope. Current authority links use the compact path, while
G16Z, G16Z.1, and G17A closure and runtime results remain unchanged.
