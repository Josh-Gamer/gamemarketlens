# Phase 6G-G17R — Provider-Neutral OIDC Runtime-4A Verified Email Normalization and Auth-Mutation Security Primitives Foundation

## 1. Status, classification, and starting authority

Phase 6G-G17R is **Implemented**, **Accepted**, **Uncomposed**, and **Not
user-facing**. It is the pure provider-neutral Runtime-4A security prerequisite:
verified-email normalization, auth-mutation epoch selection, canonical encoding,
advisory-lock derivation, and replay-digest derivation. It performs no network,
database, UoW, entropy, Cookie, route, provider-adapter, or application-service
work.

The exact starting pushed `main` was:

```text
SHA: c15a5e831cf8d89b3d8333eeba21cf95a0f71d8b
title: docs: record Phase 6G-G17Q push status
tree: 41c56bf7dc2a6a0ebf43a77abbe7375c0fcfdd4e
sole parent: 1d35fbc57f30c529da066226965917440cfc7820
```

Native fetch, `FETCH_HEAD`, local `main`, `origin/main`, direct remote `main`,
and GitHub agreed before implementation. Ahead/behind was `0/0`; every
registered worktree was clean; no Git operation, G17R branch/worktree conflict,
remote G17R branch, associated pull request, or intended new path existed.

The fixed v0.9 authority remains the annotated tag
`v0.9-provider-neutral-game-research`, tag object
`3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled target
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`, and GitHub Release `370723421`,
title `v0.9 — Provider-Neutral Game Research`, published, non-prerelease,
latest, with zero custom assets. G17R is not Release-qualified.

## 2. Independent G17Q closure

The independent closure verdict is **Pass**. Correction required: **No**.
Hardening prerequisite: **No**. Hidden blocking contradiction: **No**. G17R
readiness: **Ready**.

The review verified G17Q material `1d35fbc57f30c529da066226965917440cfc7820`
at exactly 16 documentation paths and `1210/16`, one new Markdown file, and zero
Python/dependency/test/migration change. It verified status
`c15a5e831cf8d89b3d8333eeba21cf95a0f71d8b` at exactly two paths and `252/0`,
pure linear ancestry, G17P Pass closure, Outcome B, the G17R/G17S sequential
split, all normalization/keyring/replay decisions, 28 package exports, five
equality owners, `g16v0011`, filesystem-backed 30/30, and fixed v0.9.

G17Q documentation/static results and G17P runtime results remain historical
evidence only. They are not relabeled as G17R execution.

## 3. Exact material boundary

The material boundary is exactly 19 paths. Five files are new: two production
Python modules, two unit-test owners, and this Markdown authority. The only
existing dependency path is `backend/pyproject.toml`. There are zero existing
Python modifications and zero storage, migration, API, configuration,
frontend, or WebExtension modifications.

The five dependency/Python owners are:

```text
backend/pyproject.toml
backend/src/game_market_intel/authentication/identity_normalization.py
backend/src/game_market_intel/authentication/auth_mutation_security.py
backend/tests/unit/test_identity_normalization.py
backend/tests/unit/test_auth_mutation_security.py
```

The new authority path has repository-relative/filename-component ASCII lengths
`98/93`, within the prospective `120/100` portability rule.

## 4. Direct dependency

The main `[project].dependencies` list directly owns exactly:

```text
idna>=3.19,<3.20
```

It is between the unchanged `httpx>=0.28,<1` and `openai>=2.43,<3` entries.
Tracked Environment Setup resolved idna 3.19, `idna.unicode_version` 17.0.0,
and the distribution license expression BSD-3-Clause under unchanged Python
requirement `>=3.12,<3.14`; `pip check` passed. No backend Python lockfile was
created. No transitive `httpx` dependency, standard-library IDNA codec, custom
IDNA table, other dependency, or version change is authority.

## 5. Normalizer profile

The exact profile identifier is `gmi_verified_email_v1`. The accepted runtime
profile is Python 3.13, `unicodedata` 15.1.0, idna 3.19, and idna Unicode table
17.0.0. The private profile tuple exposes only, in order, profile identifier,
Python major.minor, `unicodedata.unidata_version`, idna package version, and
`idna.unicode_version`.

The implementation fails closed unless the idna Unicode table is exactly
17.0.0. Every mutation-capable hosted instance must expose the same redacted
profile; mixed normalizer fleets are forbidden. A Python minor,
`unicodedata`, idna version/table, or algorithm upgrade requires a separately
approved compatibility and collision review before rollout.

## 6. Exact verified-email normalization

`normalize_verified_email` is synchronous and pure. Its algorithm is:

1. Require exact built-in `str` and strict UTF-8; reject surrogate, NUL, C0,
   DEL, C1, every Unicode whitespace, all noncharacters, and every code point
   categorized `Cn` by the active runtime.
2. Require exactly one ASCII `@`, nonempty local/domain, total 3–254 UTF-8
   bytes, and raw local 1–64 bytes. A mapped/full-width at-sign is not a
   separator.
3. Compute NFC of the raw local exactly once, reapply safety/assignment/UTF-8
   checks and the 1–64-byte bound, then compute Unicode `casefold()` exactly
   once. Reapply those checks and bounds. There is deliberately no second NFC;
   combining marks remain valid and expansion beyond 64 bytes fails.
4. Reject a raw domain beginning or ending with U+002E, U+3002, U+FF0E, or
   U+FF61. Internal recognized separators may map; a trailing root dot is never
   stripped or accepted.
5. Apply `idna.uts46_remap(raw_domain, std3_rules=True)` without passing
   `transitional`. Map only `idna.IDNAError` to the value-free error. Reject
   empty/leading/trailing/adjacent-dot remapped labels.
6. Apply strict IDNA2008 encode with `uts46=False`, require ASCII, lowercase
   canonical output, labels of 1–63 bytes, and a domain of 1–253 bytes.
7. Strictly decode with `uts46=False, display=False`, strictly re-encode without
   remapping, and require byte-for-byte equality. Invalid/noncanonical A-label,
   Punycode, ContextJ/ContextO, Bidi, hyphen, and leading-combiner cases fail.
8. Build `folded_local + "@" + ascii_domain`; require 3–254 UTF-8 bytes and
   revalidate the storage lexical boundary of 3–320 bytes, one ASCII `@`,
   nonempty parts, lowercase ASCII letters/digits/dot/hyphen domain, and no
   leading/trailing/adjacent domain dot. The effective final limit is 254.
9. Return one frozen, slotted, redacted `NormalizedVerifiedEmail`. Direct
   construction independently proves that its value is already the same
   canonical fixed point.

Every failure is exactly `Verified email normalization failed.` with no input,
third-party message, or chained third-party exception. The record has no raw
email, profile field, `__dict__`, serializer, `as_dict`, or `model_dump`.
Email remains only a contact/collision snapshot: it is never an identity key,
account-linking rule, or account-merging authority.

## 7. Normalization vectors

Accepted synthetic/conformance vectors include:

```text
Straße@BÜCHER.example        -> strasse@xn--bcher-kva.example
ǰ@EXAMPLE.COM                -> j + U+030C @example.com
user@faß.de                  -> user@xn--fa-hia.de
USER@EXAMPLE.COM             -> user@example.com
user@XN--BCHER-KVA.EXAMPLE   -> user@xn--bcher-kva.example
user@example<U+3002>com      -> user@example.com
```

The `ǰ` vector proves the output local part is `j` plus COMBINING CARON, is not
NFC, and would become `ǰ` if a forbidden second NFC were applied. Rejected
classes include unsafe/unassigned text, zero/multiple ASCII separators, empty
parts, 65-byte locals, 255-byte finals, leading/trailing recognized root dots,
adjacent/empty labels, 64-byte labels, 254-byte domains, underscore under STD3,
and invalid/noncanonical IDNA values. Tests use only synthetic `.example`,
`.invalid`, and IDNA conformance values.

## 8. AuthMutationHmacKeyring

The sole direct-module public security type is `AuthMutationHmacKeyring`. Its
keyword-only constructor accepts current key ID, exact 32-byte key, aware current
start, and an oldest-to-newest tuple of zero to two `(id, key, from, until)`
historical epochs. IDs match `[A-Za-z0-9_-]{1,16}`; IDs and key bytes are
pairwise distinct; keys are defensively copied; timestamps are exact aware
`datetime` values normalized to UTC.

Historical intervals are nonempty, strictly chronological, nonoverlapping, and
contiguous. The latest historical end equals current start; the current epoch
has no end. Malformed input is never silently sorted. Repr and all configuration
errors are fully redacted.

`_select_epoch` accepts one exact aware observation. Historical intervals are
`from <= observed < until`; current is `from <= observed` with no end. Exactly
one match returns the exact private epoch record; invalid/no-match returns
`None`. There is no fallback, multi-key trial, caller-selected key ID, or current
key substitution for an old observation. Future G17S must select once and pass
that exact record to every helper.

## 9. Rotation boundary

K1 is a dedicated auth-mutation HMAC keyring, separate from transaction,
session, CSRF, or sealing keys. Rotation is quiesced and coordinated: pause new
auth mutations, establish one fleet profile/key view, cut over at an exact UTC
boundary, then resume. Operational history retention remains 25 hours so valid
in-flight observations can select their exact epoch. G17R implements only key
representation and deterministic selection; secret-manager provisioning,
hosted cutover, fleet quiescence, and retirement operations remain future.

## 10. Safe metadata and lock builders

The private safe-metadata helper requires exact `SafeBrowserClientMetadata` and
returns an immutable defensive mapping containing `client_kind=browser` plus
only non-null `browser_family` and `operating_system_family`. Raw user agent,
IP, geography, fingerprint, provider fields, arbitrary keys, and nested JSON are
forbidden.

Four private lock builders use one already-selected epoch and HMAC-SHA-256 over
ASCII domain, NUL, and canonical message. They return the signed big-endian
interpretation of the first eight digest bytes:

| Domain | Canonical message |
| --- | --- |
| `gmi.auth.lock.identity.v1` | uint32 issuer length + issuer UTF-8 + uint32 subject length + subject UTF-8 |
| `gmi.auth.lock.normalized-email.v1` | uint32 normalized-email length + UTF-8 |
| `gmi.auth.lock.user-session-set.v1` | exact UUID network-order 16 bytes |
| `gmi.auth.lock.session-digest.v1` | uint32 value 32 + exact 32-byte token hash |

Issuer/subject use the current Runtime-3 validators. UUID, text, bytes, uint32,
signed int64, aware UTC microsecond timestamp, and closed canonical JSON encoders
reject subclasses, bool-as-int, range/length errors, surrogates, naive or
unrepresentable time, wrong UUIDs, and open/arbitrary JSON with the exact
value-free security-input error. Timestamp conversion does not use floating
point. Canonical JSON uses sorted keys, compact separators, UTF-8, non-ASCII
preservation, and `allow_nan=False`. A 64-bit lock collision adds serialization
only; it grants no identity equivalence.

## 11. Replay builders and framing compatibility

Activation uses domain `gmi.auth.activation-replay.v1`. Its exact field order is
authorization attempt, provider subject, normalized email, identity/email/
session locks, user, external identity, session, 32-byte token hash, safe
metadata, observed time, completed/activated/session-issued/failure events, and
correlation. UUIDs, locks, and time are raw fixed-width values. Only variable
text, normalized email, token hash, and canonical JSON receive one uint32 byte
length. This is **activation-v1 variable-only framing**; it does not use the
historical uint16 candidate or wrap fixed fields.

Sign-in uses domain `gmi.auth.sign-in-session-replay.v2`. Its raw field order is
authorization attempt, issuer, subject, normalized email, identity/email/user-
session-set/session-digest locks, expected external identity/user, session,
32-byte token hash, safe metadata, observed time, login/session/terminal events,
correlation, unsigned uint32 maximum ten, and UTF-8
`stable-lrs-eviction-v1`. After domain/NUL, **every raw canonical field is
framed exactly once** with an unsigned four-byte big-endian length. Text, bytes,
and JSON are not double-prefixed. New calls never use sign-in replay v1.

Both builders return all 32 HMAC bytes and include no key ID, epoch timestamp,
profile ID, database function, or route name. Activation-v1 and sign-in-v2 are
deliberately not collapsed into one route framing.

## 12. Independent known-answer acceptance

One fully synthetic test vector manually assembles expected messages from only
standard-library byte operations; it does not call production encoders to build
expected bytes. It proved:

```text
identity lock:          4475051264211662522
normalized-email lock: -2989041439966179187
user-session-set lock: -2627007469495234686
session-digest lock:    8063535433953804528
activation payload:     349 bytes
activation digest:      917d743529a2b08ba14ffb777573475ade24eefe19beccc26f974d4f37a0dfbb
sign-in-v2 payload:     454 bytes
sign-in-v2 digest:      c5a96274c9547133e0fc6fcedefbbe1369b109b33c5cc84cfc1a28341fa7e8bb
```

The vector contains no production key or credential; no test key material is
present in production source or this authority.

## 13. Unit and focused acceptance

The independent normalization owner passed **57/57** tests. The independent
auth-mutation security owner passed **53/53** tests. The exact current focused
OIDC, session, persistence, PostgreSQL gateway/UoW, and pre-auth preservation
suite passed **732/732** tests. No database, network, provider, environment
secret, skip, xfail, retry, weaker assertion, or changed worker/timeout contract
was used.

## 14. Complete verification

Tracked Environment Setup completed in the isolated worktree. Python 3.13.11,
backend-local interpreter, exact editable worktree, manifest metadata, idna
3.19/Unicode 17.0.0/BSD-3-Clause, and `pip check` passed. Complete Ruff format
and lint passed 315 Python files; strict mypy passed 294 source/test files.
Independent clean and exact-seven-variable-hostile full pytest each collected
and passed **4,353 tests** with the same 19 accepted warnings: one existing
Starlette/AnyIO deprecation and 18 existing Alembic deprecations. There was no
new IDNA, transitional-processing, or project warning.

Clean and hostile canonical Offline CLI each passed seven paths, eight inspected
UTF-8/LF outputs, fixture/mock-only authority, active outbound guard, zero
provider calls, and complete caller-owned external-root cleanup. Nine unchanged
Alembic/static owners passed 60 tests with 18 known Alembic warnings, one root,
one `g16v0011` head, 11 linear revisions, valid bidirectional offline SQL, and
byte-identical migrations/verifier. Absent-database and syntactically valid
unreachable-database FastAPI probes passed 2/2 at exact 30 operations and 30
health capabilities, with zero Engine construction, connection, migration,
Runtime-3/Runtime-4 service construction, or auth route.

Documentation/source/static acceptance verified the exact 19-path shape, five
new files, four new Python paths, one dependency modification, zero existing
Python/storage/migration/API change, text mode `100644`, UTF-8 without BOM, LF,
final newline, no trailing whitespace, valid Markdown/fences/tables/Mermaid/
links, privacy, protected blobs, and `git diff --check`.

The following remain **OMITTED — NOT PASSED**: real Runtime-4 PostgreSQL
integration; new database/container acceptance; G17S orchestration; frontend
typecheck/Vitest/build; WebExtension typecheck/tests/build; browser acceptance;
real Chrome; native download; actual OIDC redirect; actual transaction Cookie;
actual application-session Cookie; live discovery/JWKS/token/UserInfo/logout;
actual Auth0 ID token; Auth0 tenant/application/Action; FastAPI BFF; React
account/session UX; hosted deployment; managed-production PostgreSQL;
backup/restore/PITR; and Gate 2.

## 15. Current application and database preservation

The current application remains filesystem-backed at exactly 30 method/path
operations and 30 health capabilities. The database remains `g16v0011`: 11
revisions, 6 business tables, 69 columns, 31 indexes, 25 policies, 13 functions,
27 ACL groups, 11 auth-runtime EXECUTEs, 8 capability roles, 5 login classes,
and 4 Engine/Session families. The authentication package remains exactly 28
ordered exports with five complete equality owners.

All existing authentication Python, storage, gateway/UoW, migrations, tests,
configuration, API, frontend, and WebExtension paths are byte-identical to the
starting authority. No current application edge reaches G17R.

## 16. Delivery contract

Delivery uses one local-only feature branch, one material commit, fast-forward
of clean local `main`, first main-only push/read-back, exact two-path compact
status correction, second main-only push, and final reconciliation. There is no
remote feature branch, pull request, merge commit, rebase, cherry-pick, force
push, tag, or Release action.

This material authority does not self-record its future commit identity. The
post-first-push status correction in `PROJECT_HANDOFF.md` and milestone history
owns the exact material/status SHAs, trees, parents, statistics, both main-only
pushes, and final read-back.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.

## 17. Remaining boundary

Runtime-4A verified-email normalization and auth-mutation security primitives
are implemented and accepted but remain uncomposed and not user-facing.

[G17S](phase_6g_g17s_oidc_runtime_4b_authentication_handoff_foundation.md)
later independently closes G17R as **Pass** and implements the exact Runtime-4B
consumer of these unchanged primitives. It uses one public normalization call,
one selected mutation epoch for every lock/replay helper, activation replay v1,
and sign-in replay v2. G17R's source, tests, dependency, known-answer vectors,
and historical execution evidence remain unchanged.

Runtime 4 is now implemented through G17R/G17S but remains uncomposed and not
user-facing. Auth0, FastAPI BFF, Cookie transport, React account UX, and hosted
composition remain future and unapproved.
