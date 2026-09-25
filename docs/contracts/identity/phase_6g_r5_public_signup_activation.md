# Phase 6G — R5: Public Sign-up Navigation, Verified-Email First Activation and Bounded Offline/PostgreSQL Acceptance

## Scope and owners

This is the 2026-09-21 code/synthetic checkpoint. The subsequently approved
[native Resend configuration and bounded registration execution](phase_6g_r5_native_resend_registration.md)
records fresh settings, missing inputs and live outcomes separately. Its approval
does not change the historical no-mail/no-registration results below or authorize
real password reset; final code delivery and CI are in handoff/history.

Approved R5 code and synthetic acceptance only. Starting pushed main:
`ff2e6dc62e0528a3a83cc975861ffd0d674d80ed`, tree
`5e67e69b26485228dd4dba94a481762d456a5200`, sole parent
`1fd026ab292a8ca3ffe9296a147f17711b25cae6`.
Native fetch/FETCH_HEAD/main/origin/main/direct/GitHub agreed; assigned worktree
and main were clean. Fresh read at 2026-09-21T02:35:44Z still found the same main.
Local branch: `codex/phase-6g-r5-public-signup-activation`. Direct fast-forward,
main-only delivery; exact material CI and final delivery are recorded in handoff.

Existing owners remain Auth0 profile/Runtime 1–4, auth/session PG UoWs and
AuthDB first binding, owned report history, durable cost admission and
AccountSession/F.1/F.2. No migration, role/grant/RLS, provider Action, dependency,
research allowance, source/model or environment-file change. The existing
`r4it0016` schema is sufficient.

## Configuration and public entry

`GMI_BFF_PUBLIC_SIGNUP_ENABLED` accepts only the strings `true` and `false`.
Render snapshots absent as false, retaining controlled `sign_up` intent with
`prompt=login` and no `screen_hint=signup`. True chooses the existing public
signup profile with both parameters. Ordinary sign_in remains unchanged.
This controls navigation and capability discovery; it is not an Auth0 setting,
a new first-binding rule, or a blanket denial of the existing sign-up endpoint.

Generic BFF/Web factories preserve their original Python
`controlled_account_activation=False` default when the new flag is absent.
With an explicit flag, Python controlled activation must be its inverse;
conflicts fail before resources are acquired. Thus explicit false requires
Python True, explicit true requires Python False. Render supplies the consistent
pair from its one snapshot. Invalid input fails closed; disabled BFF keeps zero
routes.

The sole new public path is GET `/api/v1/auth/capabilities`. Its closed envelope
contains only `data.public_sign_up_enabled`, empty warnings and errors. Exact
method/raw path, origin/host/scheme, bounded headers and empty query/body framing
are validated; it never receives a body, borrows a runtime, contacts a provider,
writes an attempt/session or emits cookies. Existing safe errors and no-store
security headers apply. Full enabled inventory is exactly28 (auth/session10,
history4, direct8, continuation6); auth-only10, report14, direct-report22,
session-only6 and disabled0. Earlier checkpoint counts remain historical.

React uses actual BffTransport and a strict decoder, with one bounded cached
capability read per transport, including failure. Unknown/malformed/unavailable
never enables registration and does not block Sign in. Only operable anonymous
state plus explicit true shows Create account. It invokes the existing
`startAuthorization("signUp", ...)`, focuses status before transition, and
uses the server-returned authorization URL. Capability responses never modify
identity/epoch or restore private content. No new session DTO field, VITE toggle,
URL construction, polling or automatic retry.

Account help covers missing mail, expired-flow restart, existing-provider-account
first activation and provider password recovery. It never says mail was sent.
The existing public shell, one Generate report action, report/evidence/history,
security disclosure, confirmations, pagehide/BFCache and peer invalidation remain.

## Security and synthetic acceptance

Existing signature/issuer/audience/time, state/nonce/S256 PKCE, exact connection,
C1/password evidence, consumed transaction and first-session rules remain.
Email verification must be signed boolean true and is not sufficient by itself.
OTP verification does not replace password evidence. Query flags, mail success
parameters and unverified provider errors gain no authority.

Local acceptance owners:

- Ten focused backend files:495 passed. Additional final signup/direct/history
  owner checks:139 passed. Tests assert minimal capability, safe rejection
  without body reads, Render false/true/default, invalid/conflicting input,
  strict email false/missing/string/integer refusal and expired-flow restart.
  Existing auth protocol/security/controlled-activation checks were included.
- Nine focused React files:141 passed; frontend typecheck passed. Real
  AccountSession/BffTransport/strict decoding verify one empty signup POST,
  pending guard/focus, failed capability without retries, malformed/extra fields,
  late-result invalidation, F.1/F.2 continuity and report-only composition.
- Ruff check/format passed for18 affected Python files. Focused strict mypy
  passed14 source/test owners, including imported fixture owners.
- Dedicated PostgreSQL18.6 task cluster, loopback-only/labelled/disposable,
  restricted existing roles, revision r4it0016, real configured protected app
  and real PG UoWs:10 named groups passed. RSA provider transport is synthetic;
  ASGI simulates Render TLS termination, not real hosted TLS.
- PG groups cover verified activation/user role/empty five-report history;
  A report and A cost baseline preserved while distinct B has empty history,
  cannot read A report and has no cost row/eligibility under global enabled;
  rejected cost reservation and closed Render research; callback replay;
  logout/sign-in same owner; four invalid email claims; same-email/different
  subject refusal; callback-consumption and binding commit failure with no
  credential/session publication; expired transaction then fresh signup;
  concurrent first binding/reentry with exactly one owner; disabled,
  deletion-pending and deleted identities never restored.
  Rejected flows can retain attempts/audit; this is not a zero-database-write claim.
  Network/OpenAI guards and closed source/model factories were active.
- Built-in browser actual App/account controls at320/390/640 CSS px: no horizontal
  overflow or overlapping controls, expanded help, keyboard signup, status focus,
  pending/error states, original confirmation cancellation/focus return and hard
  invalidation. No browser console warnings/errors.127 observed requests were
  loopback assets only. The temporary layout transport is synthetic; browser
  layout evidence does not substitute for the separate real BFF/PG acceptance.
  Viewport was reset and task tab closed. Real Chrome200% was NOT RUN; this slice
  changes no global typography/breakpoint/fixed bar/complex dialog contract.

Preserved failures: first React run26 passed/2 failed because existing exact
request lists lacked the new capability read; corrected precise expected
sequences, then141 passed. Initial Ruff findings were only new-test imports,
line wrapping and final blank lines, corrected without suppression. First focused
mypy omitted imported fixture owners and used a non-exported module alias;
included actual owners and imported the defining class, then passed.
PG first run failed; two bounded diagnostics localized the cause: fixture owner
quota setup preceded required global configuration. A fresh cluster with the
two separate configuration commands passed all10 groups. No product checks,
assertions, timeouts, workers or retries were weakened. An initial diagnostic
SQL used an incorrect attempt-table name; it failed and is excluded.
One browser navigation timed out although the document loaded; fresh state
confirmed it. A read-only DOM performance probe was unsupported; supported CDP
network evidence supplied the bounded network observation.
Native shared-Git access required widened owner context; no proxy repair or
persistent Git/Windows/Environment change occurred.

Full offline backend, dual-platform mypy, canonical CLI, selected complete
frontend, protected build/bundle and extension acceptance belong to exact
material CI. Local full suites and older general PG proofs were NOT RUN.
The older PG proof route inventory was aligned, not reaccepted wholesale.
First material CI35555087322 on faedaa4 failed:8133 backend tests passed,
one continuation-composition inventory failed (old13/21/27), two existing tests
were skipped and two Pydantic warnings remained. Mypy/Ruff passed; later
CLI/frontend/extension steps were skipped and the required-step gate failed.
The correction retains exact14/22/28 counts and strengthens existing React
non-operable-state checks to also exclude Create account. Normal correction-push
CI owns the remaining complete acceptance; no workflow rerun/dispatch or
classifier change. Staged whitespace checking also caught and removed one
terminal blank line in the new React test before the first material commit.

## Necessary mail: separate live configuration and acceptance

Public official sources checked2026-09-21:

- [Universal Login navigation](https://auth0.com/docs/authenticate/login/auth0-universal-login/universal-login-vs-classic-login/universal-experience)
  documents signup screen hints with login prompting.
- [Email verification](https://auth0.com/docs/manage-users/user-accounts/verify-emails)
  documents OTP requiring Universal Login, Flexible Identifiers and Identifier
  First. Its documented OTP lifetime is900 seconds; tenant availability/settings
  are unverified. The BFF transaction budget is eight minutes and application
  session idle/absolute budgets are separate.
- [Native Resend integration](https://auth0.com/blog/integrating-resend-with-auth0-email-delivery/)
  documents selecting Resend under Auth0 Email Provider with the external
  credential and verified sending identity. Use that single whole provider
  object; no SMTP/custom-mail Action substitute or GMI RESEND_API_KEY.
- [Provider password recovery](https://auth0.com/docs/authenticate/database-connections/password-change)
  and [default login routes](https://auth0.com/docs/authenticate/login/auth0-universal-login/configure-default-login-routes)
  own the reset UI/email and return behavior. Universal Login's configured
  default login route, rather than a guessed email-template redirect, must be
  accepted with the actual tenant.

Before any later live enablement, separately approve and verify:

1. Actual existing tenant/client/database connection IDs/settings, email required
   and unique, password/C1 compatibility, OTP conditions and current tier.
2. One external owner for the complete Auth0 native Resend provider object.
   Sending domain/subdomain, From and supported Reply-To or explicit default are
   **UNDETERMINED**. Verify SPF/DKIM and applicable DMARC. Website custom domain
   and sending identity are separate dependencies.
3. Necessary English OTP/reset templates, expiry, return paths, actual quotas,
   rate limits, bounce/suppression and failed-mail/support handling. Provider
   accepted, delivery, user receipt and verified identity are four distinct facts.
4. Finite actual signup/OTP/recovery acceptance, including delayed email after
   BFF expiry, explicit fresh first activation, and no automatic research grant.
5. Password reset and GMI sessions: no reset event ingestion or mapping to
   existing GMI session revocation is implemented. Provider session expiry alone
   cannot revoke GMI's opaque cookie/server rows. A separately approved R5 code
   and acceptance slice must define authenticated event/reconciliation ownership,
   subject mapping and failure handling before automatic cross-system revocation
   can be claimed. Existing explicit GMI session controls remain available.

No private provider console, DNS, real mail/OTP, real user creation, production
signup switch, credential, production SQL, new source/model call or old private
custody artifact was used. Automatic checksPass deployment is allowed but is
not actual signup/mail acceptance; its source/startup observations belong to
handoff. No manual deploy or environment mutation is authorized here.

## Continuing limits and delivery

R4 operations remain terminal-status UNABLE TO VERIFY; finite condition-C review
is closed. Four old recovery points are unavailable; no new backup/PITR accepted.
D1–D4 remain user-deleted and are not restored. baseline.json/final-files.json
have independently unknown deadlines. Archived active history remains4/5.
Reviews/necessary receipts expire2026-09-25T16:00Z; ITAD parent/child/necessary
receipts expire2026-09-27T16:00Z. Fresh start2026-09-20T21:48:42Z and the later
2026-09-21T02:35:44Z check precede them; no extension, artifact inspection,
deletion, copying, reminders or background cleanup. Old Sep22 branch dates are
historical, not new DELETE targets. Child remains PARTIAL: capture enumeration,
generation-response bytes and early session total remain unknown.

R1–R4 accepted boundaries, R4 quality/export/full closure/sustainable controls/
recovery, R5 real signup/mail/recovery/abuse/support, R6 seven mainlines and human
value, R7 exact version/source/build/deploy/migration/rollback and independent
Release contract, and R8 bounded maintenance remain open as previously scoped.
OpenCritic/Gamalytic, existing personal permissions, at least one new dimension
Minimum/three Preferred, combined only IGDB+Wikidata, and three nondevelopers/
four games remain. G17AH is sole34-row/DA authority; DA/6a/6b/W8 not wholly closed.
G17AG amended-byte regression: OMITTED BY USER — NOT PASSED.
Legacy remains local opt-in; ProjectPG unscheduled, no BYOK, no general FullL3/HA
prerequisite and no changes to existing v0.9 tag/Release.

Material manifest: production comprises eight backend API files and four frontend
account/transport/decoder files; tests comprise eight backend test owners,
three PG verification tools and three React test owners; documentation comprises
this record, root/backend/frontend READMEs, architecture, walkthrough, positioning,
handoff and milestone history. Sample report was reviewed and unchanged.
No PR, remote feature branch, tag, Release or visibility change.
Delivery was authorized, but no executable tag or Release contract was part of this slice.
