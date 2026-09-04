# Phase 6G-G17N.1 — OIDC Runtime-2B RSA Signature-Wire and Repository-Authority Identity Alignment

Status: **Closed — bounded correction accepted, with no new primary capability**.

## 1. Classification and starting authority

Phase 6G-G17N.1 is an approved bounded backend correction and hardening slice.
It corrects one Runtime-2B compact-signature wire contradiction and one
repository-authority identity transcription. It adds no new primary capability,
provider, route, composition, or user-facing behavior.

The starting pushed `main` is commit
`104e7f0b2be5f306b6c533e36527be316da379f4`, title
`docs: record Phase 6G-G17N push status`, tree
`d3cef2c05a97cdc18d936567b939e7f941b2dddb`, and sole parent G17N material
`e59e92d5681a834d1bfc1abc155f881d77860295`. Native `FETCH_HEAD`, local
`main`, `origin/main`, direct remote `main`, and GitHub agreed at preflight with
ahead/behind `0/0`. All four registered worktrees were clean and operation-free.
The local and remote G17N.1 branch, associated pull request, and this authority
path were absent before the local-only task branch was created from that exact
commit. All five required starting blobs matched their frozen identities.

G17N material remains commit
`e59e92d5681a834d1bfc1abc155f881d77860295`, title
`feat: add OIDC token exchange and ID-token validation`, tree
`8289259d49635698434e151de08aded658fdbb49`, sole parent
`591ec9d51eb9a2218a6428afe87b89f4a34b921a`. Its status commit is the
starting pushed `main` above. Actual G17M material identity is commit
`4529f6413735a8078b00f88787b32275a51e96dc`, title
`feat: add OIDC protocol metadata adapter`, tree
`93be8ce0d4e77abc97c5c9b2741bba513ff69b83`, and sole parent
`bac0b7a0d8ae920da706a612a2516784d0f1f6e8`.

The fixed v0.9 authority remains annotated tag
`v0.9-provider-neutral-game-research`, tag object
`3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled target
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`, and published latest Release
370723421, title `v0.9 — Provider-Neutral Game Research`, draft false,
prerelease false, and zero custom assets.

## 2. Independent closure trigger

The independent post-G17N review verdict is **Valid Fail — blocking
provider-neutral correctness issue**. Correction is required. Bounded hardening
is required. Repository-authority tree correction is required. The selected RSA
wire correction is **S1 — widen the signature wire while preserving 8,192-bit
JWK admission**.

No signature-verification bypass existed: the old implementation failed closed.
The defect was a false admitted-range/capability contract and a misleading
token-versus-configuration failure condition. The 1,024-character / 768-byte
wire admitted metadata through 8,192 bits but could represent signatures only
through 6,144 bits. Runtime 3 had not been implemented, and the shipped
filesystem-backed 30/30 application was not exposed to the uncomposed Runtime-2B
foundation.

## 3. Exact material boundary

The material commit changes exactly these six paths:

```text
backend/src/game_market_intel/authentication/oidc_jwt.py
backend/tests/unit/test_oidc_jwt.py
backend/tests/integration/test_oidc_protocol_adapter.py
docs/phase_6g_g17l_oidc_protocol_adapter_contract_freeze.md
docs/phase_6g_g17n_oidc_token_validation_runtime_foundation.md
docs/phase_6g_g17n_1_oidc_runtime_2b_rsa_signature_wire_and_repository_authority_identity_alignment.md
```

This authority path is 102 repository-relative ASCII characters and its filename
component is 97 ASCII characters. Every other production, test, documentation,
configuration, dependency, storage, migration, API, frontend, and WebExtension
path is protected. `PROJECT_HANDOFF.md` and milestone history are reserved
exclusively for the post-first-push status correction.

## 4. Corrected wire contract

The current Runtime-2B wire contract is exact:

```text
signature encoded maximum: 1366 characters
signature decoded maximum: 1024 bytes
JWK modulus: 2048..8192 bits unchanged
total compact-token cap: 32768 ASCII bytes unchanged
component maximum sum: 30040 ASCII bytes
signature/modulus byte parity: unchanged
```

An 8,192-bit RSA signature is 1,024 bytes. Canonical unpadded Base64url needs
ceil(1,024 * 8 / 6) = 1,366 characters. The maximum component sum is 4,096 +
24,576 + 1,366 + two separators = 30,040, which remains below 32,768. The
corrected wire therefore represents the full provider-neutral admitted JWK range
without changing its resource ceiling or the total token cap.

## 5. Implementation

The only production-source delta is two numeric limits in `oidc_jwt.py`: the
signature segment changes from 1..1,024 to 1..1,366 characters, and its decoded
limit changes from 768 to 1,024 bytes.

All other invariants remain unchanged: exactly three nonempty compact components;
ASCII and no whitespace; canonical unpadded Base64url; 4,096/24,576 encoded
header/payload ceilings; 3,072/18,432 decoded header/payload ceilings; the exact
`alg`, `kid`, optional `typ` protected-header allowlist; RS256 only; odd
2,048..8,192-bit modulus; odd exponent 3..4,294,967,295; decoded-signature length
equal to ceil(modulus bit length / 8); one `RSAPublicNumbers` construction; one
`jwt.decode_complete` call with `algorithms=["RS256"]`; the existing PyJWT
options; strict preparse/PyJWT header, payload, and signature equality; every
claim, hash, provider-policy, failure-taxonomy, redaction, and lifecycle rule;
zero retry and zero UserInfo.

## 6. Test correction

The former 8,192-bit unit proof mutated the private preparse record after parsing
and therefore did not prove the production wire. That workaround is removed.
Unit acceptance now sends exactly 1,024 synthetic signature bytes through the
real compact parser, proves the exact 1,366-character wire reaches an accepted
8,192-bit modulus, and retains exactly one RSA public-key construction. It also
proves 512-byte / 683-character 4,096-bit acceptance, retains existing 2,048-bit
acceptance, and rejects 1,025 decoded bytes / 1,367 characters at the production
parser. Existing total, header, payload, empty-signature, padding, alphabet,
whitespace, canonicality, signature/parity, fixed-RS256, single-decode, and
parser-differential coverage remains unchanged or stronger.

The integration owner creates one module-scoped ephemeral 8,192-bit private key
only during test execution. It is never serialized, checked in, printed, or
placed in assertion or exception text. One real RS256 compact ID token has an
exact 1,366-character / 1,024-byte signature and traverses discovery, token, and
JWKS through `httpx.MockTransport`; production preparse, exact key selection and
construction, `jwt.decode_complete`, issuer/audience/time/email/nonce/hash and
provider-policy checks all run. The result is `AVAILABLE` with only the exact
four-field validated claims projection. There is one request per endpoint, zero
retry, zero UserInfo, zero live network, and no access, refresh, or raw ID-token
material in the result. Existing 2,048-bit full-protocol acceptance remains.

## 7. Repository-authority correction

The correct current G17M material tree is
`93be8ce0d4e77abc97c5c9b2741bba513ff69b83`. G17N's previous
`93be85b0e104b3d58785b2ea35ecf3c821629b12` value was a bounded prose identity
transcription defect, now superseded and quoted here only for audit clarity. It
never changed Git ancestry, the actual G17M commit, title, parent, 21-path scope,
or statistics.

## 8. Acceptance evidence

The tracked Environment Setup body completed in the isolated worktree. Python
3.13.11, the backend-local interpreter and editable project root, unchanged
project metadata version 0.1.0, PyJWT 2.13.0, cryptography 50.0.1, and `pip check`
all passed. No dependency or lockfile changed.

Ruff format check reports 308 files already formatted and Ruff lint passes.
Strict mypy passes all 287 source/test files. The three Runtime-2B owning files
pass 233 tests; this includes 125 JWT units, 74 provider units, and 34 protocol
integration tests. The actual ephemeral 8,192-bit full-wire exchange passes
inside that group. Runtime-2A preservation passes 269 tests, Runtime-1 passes
178, the five package/session owners pass 674, and relevant persistence/static
owners pass 237 with one known Starlette/AnyIO deprecation warning.

Nine Alembic static and bidirectional-offline-SQL owners pass 60 tests with 18
known Alembic warnings. Independent clean and exact-seven-variable hostile full
pytest each collect and pass 4,181 tests with no skip, xfail, retry, worker,
timeout, assertion, or marker change. The observed warnings remain the existing
Starlette/AnyIO and Alembic classes, plus one non-failing existing Pydantic
concurrency warning in one clean run.

Clean and hostile canonical Offline CLI each pass seven paths and eight inspected
UTF-8/LF output files with mock/fixture-only authority, active outbound guard,
zero provider calls, and complete caller-owned external-root cleanup. Existing
FastAPI absent/unreachable-database preservation passes 2/2 at exactly 30
method/path operations and 30 health capabilities with zero PostgreSQL Engine
construction, connection, migration, protocol-adapter/token-exchange startup
composition, or auth route. Documentation, source, scope, encoding, link,
Markdown, privacy, and Git static checks pass on the final material tree.

The following gates are explicitly **OMITTED — NOT PASSED**:

```text
real PostgreSQL runtime verifier
frontend typecheck, Vitest, and build
WebExtension typecheck, tests, and build
browser acceptance and real Chrome
native download
actual OIDC redirect and actual Set-Cookie
live discovery, JWKS, token exchange, and actual Auth0 ID token
Auth0 tenant, application, and Action
Runtime-3 callback and nonce transaction binding
Runtime-4 handoff
hosted deployment and managed PostgreSQL
backup, restore, and PITR
Gate 2
```

Historical G17N execution numbers remain historical G17N evidence. They are not
represented as G17N.1 execution evidence. Only tests and checks rerun for this
slice are recorded above.

## 9. Current application and database preservation

The current application remains filesystem-backed at exactly 30 FastAPI
operations and 30 health capabilities. It has no auth route or Cookie and no
PostgreSQL startup composition. The database remains the unchanged linear
`g16b0001` through `g16v0011` graph; every migration and database-verifier byte
is unchanged. `game_market_intel.authentication.__all__` remains exactly 28
ordered names, and the existing five complete equality owners remain unchanged.

There is no dependency, configuration, storage, gateway/UoW, database, Alembic,
API, frontend, or WebExtension delta. No provider or live request occurred.
Runtime 3, Runtime 4, Auth0, BFF, Cookie/header transport, and React
account/session composition remain unimplemented and unstarted.

## 10. Delivery and later G17O relationship

G17N.1 uses direct fast-forward delivery: one exact six-path material commit,
one later compact two-path status correction, and two `main`-only pushes. It uses
no pull request and creates no remote feature branch, merge commit, tag, Release,
asset, or repository-metadata change. The status correction alone records the
material object identity and actual push/read-back results.

G17O later independently closes this correction as **Pass**, with no remaining
correction, hardening, or hidden blocking contradiction. The
[G17O authority](phase_6g_g17o_oidc_callback_orchestration_contract_freeze.md)
freezes Runtime 3 while changing no G17N.1 source, tests, dependency,
six-path/`396/19` material scope, two-path/`170/0` status scope, commit
identities, or historical execution evidence. Those results remain historical
G17N.1 execution evidence and were not rerun by G17O.

G17O is documentation only. Runtime 3 remains unimplemented, unapproved for
runtime, uncomposed, and not user-facing; G17P is reserved only. Runtime 4,
Auth0, BFF, Cookie/header transport, and React account/session behavior remain
future.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.
