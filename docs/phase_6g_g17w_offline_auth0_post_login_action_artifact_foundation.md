# Phase 6G-G17W — Offline Auth0 Post-Login Action Artifact Foundation

## 1. Implemented boundary and authority

G17W's tooling implementation covers only the separately approved G17V W1
**Offline Post-Login Action Artifact and Contract Tests**. It is an offline
tooling and test foundation, uncomposed and not user-facing. The user later also
approved general contributor-rule amendments within the existing AGENTS path.
No tenant, application, connection, Action resource, deployment or trigger
binding was created. No provider event or real credential was used.

The user explicitly waived two activities after repeated tool-policy blocks:
recursive cleanup of this task's temporary directory and the final combined
static check. Both are **User-waived — NOT PASSED**. The user explicitly approved
omitting these activities when unnecessary and changing repository rules that
require them, then requested changes to the original rule body as a general
exemption rather than only a G17W append. AGENTS now makes nonessential task
cleanup and extra final static checks conditional for future slices as well.
For these two classes, an unexplained `blocked by policy` requires automatic
skipping and reporting, without repeated retries or a new task-specific waiver,
even when inherited rules/templates call them mandatory. A new explicit user
instruction prohibiting a particular skip still governs. Substantive acceptance
and Git delivery remain required. This later instruction supersedes the
original AGENTS-prefix preservation requirement for the approved rule changes
only. The stated reason
was repeated problems after upgrading to GPT-6 Astra. This is the user's report,
not an independently established cause of the policy blocks.

These waivers remove those two delivery prerequisites, without bypassing tool
policy. Runtime acceptance, exact scope, Git identity/ancestry, two main-only
pushes/read-back and independent post-delivery closure remain required.

[G15](phase_6g_g15_v1_0_operating_model_authentication_postgresql_and_selected_source_portfolio_rebaseline.md)
remains the product authority for **Bounded Hosted Research Workspace v1.0**
under **Model H — Privately Hosted Individual-Account v1.0**.
[G17T](phase_6g_g17t_auth0_provider_profile_and_hosted_authentication_composition_contract_freeze.md)
governs P1/A1/C1/T1/I1/S1/L1/M5/D2 and hosted composition.
[G17U](contracts/identity/phase_6g_g17u_auth0_provider_profile_runtime_foundation.md)
owns the existing profile and C1 policy.
[G17V Sections 6–10](phase_6g_g17v_auth0_tenant_convergence_and_post_login_action_artifact_contract_freeze.md)
supply the unchanged W1 contract. W2–W9 and all later resource/live/runtime work
remain separately approved and not started by this slice.

## 2. Starting authority and bounded G17V closure

Native Git and GitHub read-only checks independently confirmed these objects:

| Object | SHA | Tree | Sole parent | Title |
| --- | --- | --- | --- | --- |
| B / G17V status | `0e286c3d136c5e9badc8b8045069b38b0993f76c` | `4ff5ae3469826b36e9d082d1c1416e91029bef36` | `3b00046f06f3f09516e0fd89f110e83953b4dede` | `docs: record Phase 6G-G17V push status` |
| G17V material | `3b00046f06f3f09516e0fd89f110e83953b4dede` | `064004282f805361368c8ec6eac6f18573e7626f` | `c25ad6066c5324b37add63935cef71e07c0a0ddd` | `docs: freeze Auth0 Action artifact contract` |

Actual objects show G17V material: four Markdown paths, one added/three modified,
717 additions/zero deletions. Status has two paths, 116 additions/two deletions.
The predecessor two-commit range has six unique paths, 833 additions/two
deletions. These are object checks, not copied test outcomes.

The configured remote is HTTPS. Fresh fetch, FETCH_HEAD, local main, origin/main,
direct remote main and GitHub agreed at B, with ahead/behind 0/0. All 17 actually
registered worktrees were clean at preflight; no operation, lock, branch or
worktree conflict was found. The exact G17W local/remote branch, pull request
and six new paths were absent before creation. The local feature starts at B.
The observed worktree count is this task's evidence, not a permanent inventory.

The supplied independent review concluded:

> Pass — G17V bounded docs-only/planning-only contract freeze accepted; W1 is ready for separately approved synthetic offline implementation.

That review inspected GitHub main/commit/compare, the complete G17V contract,
G17U profile/policy and official mechanisms. It identified no blocking correction
to G17V, G17U or Runtime 1–4. It did not inspect Windows worktrees or execute
Setup, Python, Node or tests. This supplied conclusion records bounded planning
closure; G17W's native/platform preflight and actual execution are separate
evidence. Historical G17U counts are not G17W passes.

G17U cleanup was pending at handoff and assigned to the user; completion has
not been independently verified. The two predecessor external directories were
not inspected, traversed, read or deleted. Their paths are not repository
metadata. This exception does not excuse any new G17W cleanup or delivery issue.

## 3. Exact scope and contract ownership

Material has exactly eleven paths: six additions and five modifications.
Exactly three Python and two CommonJS paths are new; existing production/test,
configuration, dependency, lockfile, migration and package-root export changes
are zero. The sixth addition is this authority.

| G17V contract | Actual owner | Responsibility |
| --- | --- | --- |
| Sections 6–8: exact profile, interface and bytes | [renderer](../backend/tools/auth0_post_login_action.py) | Public-constructor revalidation, fixed sibling read, complete deterministic bytes, fixed failures |
| Sections 7–9: embedded configuration and effects | [Action body](../backend/tools/auth0_post_login_action.cjs) | One async post-login entrypoint, all predicates before effects, four-key C1 |
| Sections 6–8 and 10: Python acceptance | [renderer unit owner](../backend/tests/unit/test_auth0_action_renderer.py) | Exact class, boundaries, escaping, byte framing, size, privacy and inert imports |
| Sections 9–10: executed behavior/capture | [Node owner](../backend/tests/unit/auth0_post_login_action.test.cjs) | Built-in tests, bounded reviewed-artifact VM, effect spies, faults and capture protocol |
| Section 10: actual output parity | [Python integration owner](../backend/tests/integration/test_auth0_action_claim_parity.py) | Real renderer and Node child, captured child through existing JSON/freeze/C1 |

The five existing Markdown modifications remain AGENTS, README, backend/README,
architecture and G17V. Four retain compact appends. AGENTS additionally changes
its original non-runtime, quality, final-review, browser-artifact and external
temporary-root rules under the user's later explicit general-exemption approval.
Its original byte prefix is consequently not preserved; this is an authorized
scope correction, not an unreported preservation pass. The original 674-line
G17V authority retains its complete byte prefix. G17T/G17U and all existing
runtime/test/configuration blobs and modes remain unchanged. The only later
status paths are PROJECT_HANDOFF and milestone_history, after first-push
read-back. The complete delivery must therefore have thirteen unique paths.

## 4. Renderer and byte contract

The sole public function is
`render_auth0_post_login_action(*, profile: Auth0ProviderProfileConfiguration) -> bytes`.
It accepts only the exact existing class, reconstructs it through its public
four-field constructor, and preserves the caller. Dicts, duck types, subclasses,
forged/missing/tampered values and string subclasses do not bypass validation.
There is no fifth field, caller-selected template, CLI, environment reader,
package-root export, file publisher or application composition.

The ordered keys are client_identity, connection_id, connection_name and
attestation_claim_name. Existing lexical validation remains authoritative;
synthetic namespaces do not prove domain ownership or tenant provenance.
Serialization uses standard JSON with ensure_ascii=True, allow_nan=False,
compact separators and insertion order. Quotes, backslashes, astral Unicode and
U+2028/U+2029 remain exact values after decoding and cannot escape the JSON
literal. Explicit :443 remains explicit.

The complete artifact starts with exactly three lines:

```text
// GMI Auth0 Action contract v1; runtime=node22; trigger=post-login/v3
"use strict";
const GMI_AUTH0_PROFILE = Object.freeze(<ordered compact JSON>);
```

The third line is followed by the exact tracked sibling body, with no replacement
tokens. Both source and generated bytes are strict UTF-8, no BOM, LF, exactly
one final newline. The complete artifact limit is 65,536 bytes, inclusive.
The body alone is not deployable. The renderer reads only its fixed sibling,
does not write files or log, and returns nothing partial.

Ordinary validation/read/decode/serialize/encode/framing/size failures become
`ValueError("Auth0 Action rendering failed.")` with suppressed context and no
input/path-bearing message. BaseException subclasses propagate. Ordinary Python
argument-binding TypeError precedes body execution for unsupported arguments.
No network, clock, random, subprocess, cache, database, secret or cwd authority
enters the renderer.

## 5. Action predicates, effects and failure taxonomy

The Action exports only async onExecutePostLogin. Embedded configuration is
immutable. API preflight captures access, idToken, deny and setCustomClaim once,
requires record surfaces/callable methods, and preserves receivers with
Reflect.apply. It finishes before event evaluation.

The event and required nested values must be non-null, non-array objects, with
own required containers and fields. Client identity, connection ID/name and
strategy match exactly; strategy is auth0 and email_verified is literal true.
Any defined organization value, including inherited or null, rejects.
Methods must be a real Array of 1–32 own-indexed record items. Its length is
captured once and validated before bounded iteration. Every item must have its
own nonempty string name, and at least one exact pwd is required. Finding pwd
does not skip later malformed entries. Other valid methods and duplicates are
permitted; timestamps and unrelated metadata are not read. The pwd flag proves
neither fresh password entry nor MFA.

All predicates finish before a claim attempt. Success makes exactly one
ID-token setCustomClaim request at the exact configured namespace, with a new
plain object containing only v=1, embedded connection_id,
connection_strategy="auth0" and password_method_present=true. There is no
access-token, role, group, user/metadata, session, redirect, cache, email,
network or logging effect and no mutable cross-invocation application state.

| Outcome | Effect and error contract |
| --- | --- |
| Valid event | Exactly one attempted/completed claim, no deny |
| Ordinary policy rejection | Zero claims, one deny with `GMI authentication unavailable.` |
| Missing/malformed API surface | Zero effects; `GMI Action API unavailable.` |
| API getter or effect call throws | `GMI Action API failed.`; no retry |
| Unexpected event getter/proxy evaluation throws | Zero effects; `GMI Action execution failed.` |

A throwing claim call may already have had a platform effect. The Action does
not retry, deny afterwards, claim rollback, or disguise that uncertainty.
Tests distinguish attempted calls from completed spy effects and verify fixed
errors do not propagate synthetic private messages/stacks/causes.

## 6. Actual execution environment and artifact identities

Execution was on Windows 10.0.26200, X64, using the exact current-worktree
backend-local interpreter and editable source. The unchanged tracked Windows
Setup body ran successfully after the final backend/README append invalidated
its hash input. Only its documented child root value was supplied; the body,
Environment file, dependency files and lockfiles were unchanged. Setup
hydrated Python and both npm workspaces. This is observed exact-body completion,
not a claim of Setup UI activation or lifecycle dispatch. No frontend or
WebExtension typecheck/test/build was run.

Final schema-2 completion marker, normalized root hash, all six tracked inputs,
interpreter/import/editable direct_url and site probes agreed. No manual marker
fabrication or new config-only validation commit was used.

| Runtime/tool | Observed version |
| --- | --- |
| Python / Unicode database / pip | 3.13.11 / 15.1.0 / 25.3 |
| Ruff / mypy / pytest | 0.16.6 / 1.20.2 / 8.4.2 |
| SQLAlchemy / Alembic / psycopg | 2.0.52 / 1.19.2 / 3.3.5 |
| cryptography / PyJWT | 50.0.1 / 2.13.0 |
| FastAPI / Starlette / AnyIO | 0.141.1 / 1.6.0 / 4.15.1 |
| HTTPX / OpenAI | 0.28.1 / 2.54.0 |
| Pydantic / pydantic-settings / idna | 2.13.5 / 2.15.0 / 3.19 |
| Actual Action-test Node | 22.23.2, win32, x64 |

The one official standalone
[Windows x64 node.exe](https://nodejs.org/dist/v22.23.2/win-x64/node.exe)
was downloaded into this task's external temporary root. Its SHA-256 matched
the [official v22.23.2 release checksum](https://nodejs.org/en/blog/release/v22.23.2):
`0d0f5e39f9f3d9587bc19f73eab3c2c9c4903fd02d6dbf9c853dd81b3d95fad4`.
PE architecture was checked before execution; bounded minimal-environment
version/identity calls confirmed the actual executable. No PGP signature check
is claimed. No MSI, global install, new npm/authentication dependency, system
PATH change, Node startup module, persistent environment or proxy change occurred.
Existing system Node metadata was not used as the new Action acceptance runtime.

The local 22.23.2 execution pin is distinct from future hosted node22 and
post-login/v3. Tests require 22.x >=22.12.0; absent/wrong Node fails without skip.
No provider patch guarantee, Action version ID, deployment ID or binding identity
is established.

| Canonical bytes | Byte count | SHA-256 |
| --- | --- | --- |
| Tracked fixed body | 3,162 | `1df71cbc69fd05e211c3c859b80ba8492b0279ea425817a09c2f4e91fbc7b913` |
| Complete synthetic rendered artifact | 3,575 | `c2e4a1287e92c0d5fef8b0c6458bc1ac15c30786b4a8b1813aee0b91a575d075` |

The canonical profile is explicitly synthetic, with quotes/backslash/astral
Unicode/U+2028/U+2029 and injection-shaped client text, a quoted/backslash
connection ID, Synthetic-Database, and the synthetic-claims.example :443
namespace. Python and Node independently declare the same expected profile.
Repeated rendering produced identical bytes; before/after execution bytes and
hashes agreed. Independent profile variations prove actual values reach Action
comparisons and output. Synthetic artifacts are never promoted to deployment.

## 7. Executed gates and evidence limits

Commands ran from backend with the validated local Python. Mypy caches, pytest
basetemps, Node, CLI outputs and evidence were in task-owned external paths.
Only the permitted Ruff cache remains repository-local and ignored. The table
uses path notation, not private machine paths.

| Gate / actual command scope | Result |
| --- | --- |
| `python -m pip check` | Pass; no broken requirements |
| `python -m ruff format --check .` | Pass; 324 files already formatted |
| `python -m ruff check .` | Pass |
| `python -m mypy src tests --cache-dir <external>` | Pass; strict zero errors, 302 source files |
| `python -m mypy tools/auth0_post_login_action.py --cache-dir <external>` | Pass; one file; child-only MYPYPATH=src resolves the same local source |
| Focused two new Python owners, explicit external basetemp | 136 passed, zero warnings, 5.12 s |
| Standalone validated Node --version / --check / Node owner --artifact | Pass; 203 built-in tests passed; zero fail/skipped/todo/cancelled |
| Actual capture through existing strict JSON, deep freeze and C1 validate | Pass, literal True; wrong namespace/ID/key/type/freeze cases reject |
| Explicit 52 existing preservation owners | 2,619 passed, 19 warnings, 50.24 s |
| Fresh clean `python -m pytest --basetemp <clean-external>` | 4,988 passed, 19 warnings, 204.22 s |
| Fresh hostile `python -m pytest --basetemp <hostile-external>` | 4,988 passed, 19 warnings, 191.34 s |
| Canonical `python -m tools.verification.offline_cli_smoke --output-root <external-GUID-root>`, clean | Pass; 7 paths, 8 outputs, 0 provider calls |
| Same canonical verifier, independent hostile child/root | Pass; 7 paths, 8 outputs, 0 provider calls |
| All 16 CLI outputs | Strict UTF-8, no BOM, LF and final newline verified |
| Additional absent/unreachable DB startup probes | Each 30 operations/30 capabilities, zero Engine construction/connection; offline guards attested |

Clean children received no ambient provider authority. Hostile children received
only the exact seven synthetic overrides: GMI_PROVIDER, OPENAI_MODEL,
GMI_RESEARCH_REPORT_PROVIDER, GMI_RESEARCH_REPORT_OPENAI_MODEL, OPENAI_API_KEY,
GMI_IGDB_CLIENT_ID and GMI_IGDB_CLIENT_SECRET. Original values were not read or
printed. Existing collection-early removal, DNS/socket/OpenAI-construction
guards, worker/timeout contracts and assertions stayed unchanged. No filters,
skips, retries or warning suppression were introduced. Each full run actually
executed the new Node parity owner. Pytest counts and Node subtests are separate.

The Node driver uses only built-ins, reads bounded reviewed renderer output and
checks the tracked body identity. The minimal VM exposes sentinels for prohibited
capabilities, disables dynamic string/Wasm generation, deep-freezes ordinary
inputs without invoking getters, and limits both module loading and actual
entrypoint synchronous execution to 1,000 ms. Getter/proxy fault fixtures are
separate. A same-loaded-module success/deny/success sequence checks fresh claims.
The parent invokes the absolute Node path without a shell, with only necessary
OS/temp values, no NODE_OPTIONS/NODE_PATH, 262,144-byte input/stdout/stderr bounds,
and a ten-second deadline. Overflow/failure/timeout terminates and joins its
owned child. VM is not an OS security sandbox; this owner executes reviewed
generated source, not arbitrary untrusted code.

The capture protocol reads one bounded UTF-8 JSON event and writes only
outcome/claims/denials. The actual returned child is placed in a synthetic
claims object, parsed by the existing _parse_oidc_json_object, deeply frozen by
the existing _deep_freeze_oidc_json and checked by the existing C1 policy.
No replacement policy, JWT signer/validator, hand-built success claim or
provider acceptance is substituted.

### Exact existing preservation inventory

The 52 paths were selected explicitly before execution. All unit filenames below
are under backend/tests/unit; the five integration filenames are under
backend/tests/integration. PostgreSQL owners ran only offline/static/fake tests.

```text
test_account_persistence_records.py
test_auth0_profile.py
test_auth_mutation_security.py
test_auth_persistence_contracts.py
test_authenticated_persistence_ports.py
test_current_session_service.py
test_identity_normalization.py
test_oidc_authorization.py
test_oidc_callback.py
test_oidc_discovery.py
test_oidc_handoff.py
test_oidc_http.py
test_oidc_initiation.py
test_oidc_json.py
test_oidc_jwt.py
test_oidc_provider.py
test_oidc_transaction.py
test_postgresql_account_models.py
test_postgresql_account_repositories.py
test_postgresql_application_session_rotation_migration.py
test_postgresql_auth_gateway.py
test_postgresql_auth_migration.py
test_postgresql_auth_models.py
test_postgresql_auth_unit_of_work.py
test_postgresql_authenticated_repositories.py
test_postgresql_current_session_lifecycle_migration.py
test_postgresql_existing_binding_sign_in_migration.py
test_postgresql_foundation.py
test_postgresql_foundation_verifier.py
test_postgresql_invitation_removal_migration.py
test_postgresql_own_session_management_migration.py
test_postgresql_owner_context.py
test_postgresql_pre_auth_resolver.py
test_postgresql_pre_auth_unit_of_work.py
test_postgresql_security_migration.py
test_postgresql_security_roles.py
test_postgresql_session_eviction_migration.py
test_postgresql_session_families.py
test_postgresql_unit_of_work.py
test_postgresql_verified_activation_migration.py
test_pre_auth_persistence_contracts.py
test_session_csrf.py
test_session_inventory.py
test_session_mutation_guard.py
test_session_revocation.py
test_session_rotation.py
test_session_security.py

Integration:
test_auth0_protocol_profile.py
test_oidc_protocol_adapter.py
test_oidc_protocol_metadata_adapter.py
test_backend_api.py
test_offline_cli_verification.py
```

This covers G17U, generic OIDC authorization/HTTP/JSON/JWT/PKCE, Runtime 1–4,
SessionSvc, identity normalization/mutation epochs, root export equality,
PostgreSQL static/fake contracts, API/health and unreachable DB no-connect.
The additional explicit probe covers both absent and unreachable configuration.

## 8. Warnings, failed attempts and cleanup

Each final preservation/full run reported 19 warnings: one Starlette
testclient.py:53 warning for the deprecated AnyIO BlockingPortal alias, and 18
Alembic config.py:604 warnings for missing path_separator. Alembic warning
owners/counts are application-session-rotation (3), current-session-lifecycle
(3), existing-binding-sign-in (1), invitation-removal (3),
own-session-management (3), security-migration (3), session-eviction (1) and
verified-activation (1). No Pydantic alias warning occurred in these final runs.
Setup emitted two whatwg-encoding@3.1.1 deprecation warnings, one per npm
workspace. Dependencies and warning filters were not changed to remove them.

Initial new-file Ruff formatting/E501 findings and focused mypy import/private
attribute findings were corrected only in new files or task invocation.
Canonical src/tests and the separate renderer then passed strict checks.
An external launcher placeholder initially corrupted the SYSTEMROOT allowlist
key, causing a pre-collection Windows _overlapped initialization failure.
A duck-profile fixture initially rejected pytest introspection; it now raises
for forbidden profile fields while normal unknown attributes raise AttributeError.
No assertion was removed to obtain a pass.

The first over-minimal Python child omitted necessary USERPROFILE, making
existing CLI privacy checks fail at Path.home(): initial preservation had
2,616 passed/3 failed/19 warnings; an already-started initial full clean run had
4,970 passed/18 failed/19 warnings. Both are failed attempts, not acceptance.
The launcher was corrected to carry that necessary OS value child-only, without
reading provider values or weakening existing tests. Fresh preservation and
full clean/hostile execution are the accepted results above.

Initial clean/hostile CLI invocations were rejected because the leaf output
directory lacked the canonical GUID. Correct new external GUID leaf directories
were then used; the unchanged verifier passed both complete runs. No raw CLI
commands replaced the verifier. These were task invocation corrections, not
product changes or retries to select an intermittent pass. A supplemental marker
probe initially used the import-module name as the distribution name; reading
the actual pyproject project name corrected that probe, and all marker/root/
six-input/interpreter/import/editable checks then passed.

Cleanup of this task's external root was attempted after accepted execution.
Automatic approval review rejected the original recursive-delete action and the
later user-authorized retry before execution with "blocked by policy", without
a more specific reason. Neither rejection was bypassed through wrapping,
encoding or another interpreter. Read-only checking confirmed the root remained.

The user subsequently explicitly instructed G17W to skip recursive cleanup of
this task's temporary directory. Its standalone Node binary, synthetic artifacts,
pytest/mypy roots, CLI outputs, Setup script and evidence are therefore retained.
The disposition is **Skipped by explicit user instruction**, not completed or
verified cleanup. No further recursive cleanup attempt is required by this slice.
All launched task children completed. The user's later explicit waiver also
covers the final combined static check, as recorded in Sections 1 and 9; neither
activity is represented as passed. G17U's separate user-owned cleanup remains
unchanged and unverified.
The unchanged Setup-owned backend environment and npm workspaces remain
available. G17U user-owned cleanup remains unverified and was not touched.
No private path, raw event/token/secret, full environment/process dump or
machine-specific endpoint is retained in this authority.

## 9. Current product and static preservation

The filesystem Report History and Project Records product remains runnable at
exactly 30 FastAPI method/path operations and 30 health capabilities, with no
authentication or PostgreSQL application composition.

| Protected contract | Unchanged inventory |
| --- | --- |
| Alembic graph | root g16b0001, head g16v0011, 11 linear revisions |
| Business schema | 6 tables, 69 columns, 31 indexes, 25 policies |
| Functions and grants | 13 production functions, 27 ACL groups, 11 auth-runtime EXECUTE signatures |
| Role/session structure | 8 capability roles, 5 login classes, 4 Engine/Session families |
| Authentication package | 28 ordered root exports, 5 executable equality owners |

Existing source/static owners and comparison of all 779 baseline protected
blobs/modes establish preservation. This is not a rerun of real PostgreSQL
acceptance. The five equality owners remain test_session_security.py,
test_session_mutation_guard.py, test_session_inventory.py,
test_session_rotation.py and test_session_revocation.py.

The originally mandatory final static review covered complete new/modified
content, exact scope, exports/imports/dependencies, authority prefixes,
source/rendered/capture ownership, encoding, Markdown structure/local links,
privacy and final diff checks. Its combined task-owned Python invocation for
scope, encoding, Markdown, local links, privacy, prefixes and source hash was
repeatedly rejected before execution with "blocked by policy", without a more
specific reason. It was not wrapped, encoded or rerun through another interpreter.

The user then explicitly waived this final static check and authorized modifying
any repository rule that required it. Its disposition is **User-waived — NOT
PASSED**; no replacement execution or synthetic pass is claimed. Earlier actual
protected-blob/prefix/byte checks and source review retain their limited evidence
value. Native-Git scope, staged/worktree identity, ancestry, moved-main guards,
main-only delivery and complete read-back remain part of the delivery contract.
The separate temporary-directory cleanup waiver and the user's stated GPT-6
Astra upgrade rationale are recorded in Sections 1 and 8. No final delivery SHA
or independent closure is predicted by this material authority.

## 10. Omitted acceptance

The following are **OMITTED — NOT PASSED**:

- Real PostgreSQL, Docker and managed-database acceptance.
- Auth0 tenant/provider console, real configuration/credentials, IaC tool pins or
  apply, Action resource/deployment/binding, provider read-back/drift.
- Email/OTP/reset delivery, live harness, provider-only 6a.
- FastAPI BFF, Cookie/CSRF, React authentication and post-BFF browser 6b.
- Frontend/WebExtension typecheck/test/build, browser acceptance, real Chrome
  200%, accessibility and native download.
- Hosted deployment, backup/PITR/restore drills and selected-source live gates.
- Gate 2 non-developer product validation and later release readiness gates.

Offline synthetic execution proves only this W1 artifact contract. It proves no
tenant convergence, hosted login, session freshness, MFA, email behavior,
provider drift resistance, live token issuance or production readiness.

## 11. Full roadmap continuity

G17V W2–W9 remain descriptive, separately approved work; no next implementation
prompt or successor work is created here. Their order remains:

| Workstream | Preserved scope |
| --- | --- |
| W2 | IaC tool/version pins and resource coverage |
| W3 | Approved tenant environment/region/plan and business-owned domain decisions |
| W4 | Provider resources, Action and email configuration |
| W5 | Sanitized deployed read-back and drift evidence |
| W6 | Live harness |
| W7 | Development/staging provider-only 6a |
| W8 | Zero-user production readiness before BFF freeze |
| W9 | Separate BFF freeze, then runtime/React, then full browser/Cookie/CSRF 6b |

P1/A1/C1/T1/I1/S1/L1/M5/D2 are unchanged. AuthDB-4 operator/account lifecycle,
registration controls, deletion and audit convergence remain separate. S1
quiesce/drain/propagation/canary/rollback, key families and cross-worker
consistency, G17R normalizer compatibility, mutation-epoch rotation/retention/
emergency-removal all remain required. Minimum security/rotation/restore is not
demoted.

Under G16A, report/project PostgreSQL work still requires owner-scoped RLS,
canonical Markdown/JSON BYTEA, v1 read/v2 write, latest-five/lineage continuity
and provider work outside transactions. Filesystem migration remains explicit
owner inventory/plan/stage/verify/activate/cutover, copy-first, read-only legacy,
no indefinite dual read/write, no source deletion in first migration, rollback
and parity. Browser drafts remain local. Owner-safe export/status/expiry,
30-day deletion/tombstones and AuthDB/report/project/artifact/Auth0 deletion
convergence remain. Backup retention disclosure is not secure erase.

Selected-source order remains OpenCritic → IsThereAnyDeal → Gamalytic, each with
its own method/game-platform-edition identity, legal/commercial, attribution,
cache/retention/export/deletion, cost/rate/quota, exit and offline/live gates.
OpenCritic does not imply full-review/article retention; country-scoped ITAD
price/history is not sales; Gamalytic provides attributed estimates, not official
sales/revenue. Minimum needs at least one fully accepted source, preferred all
three; zero needs explicit rebaseline. No silent fallback/substitution.

Hosted operations still require vendor/region/budget, managed PostgreSQL/TLS/
roles/pools/migrations, secrets/domain/Host/CORS/egress, redacted observability,
quota/abuse/cost controls, encrypted backup/PITR/portable export, isolated restore
and artifact parity, RPO/RTO/retention/drills/incident/exit. Hosted WebExtension
has a separate go/no-go; no worker/queue is silently selected.

G12.1–G12.5 remain Closed. Custom Preview-before-Run/decision continuity, seven
report-family boundaries, explicit selection/no universal truth winner, retained
Vite advisory disposition, API/schema/artifact integrity and Windows/native
download/Chrome/Edge/accessibility remain. UI/report prose is English;
identity/profile metadata supports en/zh-Hans; Steam reviews cover English and
Simplified Chinese, not nationality/geography/market representation.

Gate 1 remains G14.2 Closed / Overall Mixed-Narrow accepted with retained
limitations. Gate 2 remains mandatory, unapproved and not started: at least
three non-developer participants and at least four games in aggregate;
developer/Codex/ChatGPT proxies do not count. Gates 3–6 retain technical/security/
authorization/RLS/compatibility/browser/download/migration/restore/export-delete/
source/operations acceptance, repository visibility, exact-main/tree readiness
and proposal, and an independent executable tag/Release contract. None closes
because W1 ships. Minimum/preferred/post-v1.0 distinctions remain.

| Inherited estimate axis | Minimum / preferred, where applicable |
| --- | --- |
| Gross | 34–61 / 41–72 |
| Critical depth | 14–24 / 16–27 |
| Parallelizable equivalents | 20–37 / 25–45 |
| Authentication | 9–14 / 11–17 |
| AuthDB-4 | 4–7 |
| Complete database/data persistence | 11–18 |
| Including managed PostgreSQL/recovery | 13–22 |

These inherited estimates are unchanged, not new estimates or calendar promises.
No automatic phase decrement, addition of completed work, AuthDB-4 double count,
addition of gross/critical/parallel axes, v1.0 date or tag inference is made.

## 12. Delivery and independent closure

The authorized path is exactly B → M → S: local feature
`codex/phase-6g-g17w-offline-auth0-action`, material title
`feat: add offline Auth0 Action artifact`, then status title
`docs: record Phase 6G-G17W push status`. Each has one parent. All unwaived
mandatory gates precede M; the two explicit user waivers remain visible and are
never counted as passes. A fresh moved-main guard must still find B before the
primary main worktree fast-forwards and performs one main-only --no-follow-tags
push.

Only successful first-push full native/direct/GitHub read-back permits the two
status edits. S records actual M identity and evidence, never its own guessed
SHA, future second-push success or independent closure. A fresh guard must find
M before the second main-only push. The final range must contain exactly two
linear commits/thirteen unique paths, retain all eleven material blobs across S,
and leave the feature local-only at M. No PR, remote feature branch, merge commit,
amend, force push, third correction, tag or Release is authorized.

Fixed v0.9 was read back at preflight: annotated tag
v0.9-provider-neutral-game-research, object
`3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`;
Release 370723421, **v0.9 — Provider-Neutral Game Research**, published,
non-prerelease, latest and zero custom assets. It must remain unchanged.
Actual delivery objects and first-push proof belong to the later handoff/history
status; final pushed authority is resolved from native Git and GitHub.

Delivery was authorized, but no executable tag or Release contract was part of this slice.

G17W's implementation record does not close its own independent review.
Independent post-delivery closure remains required; W2–W9, tenant/IaC/harness/
BFF work and future implementation prompts stop outside this slice.

## Later independent bounded closure and G17X relationship

The user-supplied independent web review concluded: **Pass — bounded offline
G17W foundation accepted, with explicitly recorded auxiliary-check and cleanup
waivers.** It examined GitHub main/commit/compare, source/tests, implementation
authority, AGENTS rule changes and status records. It identified no blocking
G17W/G17U/Runtime 1–4 correction and did not rerun Setup, Python, Node, tests,
CLI or live acceptance. Approval history is supported by supplied Codex reports
and repository execution records; this later task did not see missing approval
messages, and Git does not independently prove those conversations.

Both temporary-directory cleanup and final combined static check remain
**User-waived — NOT PASSED**; artifacts are retained. G17U cleanup remains
user-owned and unverified. No predecessor external directory was inspected,
traversed, read or deleted. All preceding implementation/test/warning/waiver/
governance/history bytes remain intact. This closes only the bounded offline
foundation, not deployed Action, tenant, browser or hosted acceptance.

[G17X](phase_6g_g17x_auth0_iac_engine_provider_resource_coverage_and_state_secret_contract_freeze.md)
is the later W2 docs-only planning freeze. It selects exact engine/provider
pins and a conditional offline-scaffold contract; W3–W9, real credentials,
resources, deployed-version readback, harness/live acceptance and BFF remain
separately gated. Full roadmap, Gates and estimates remain unchanged.
