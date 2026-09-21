# Phase 6G — R5: Native Auth0/Resend Necessary Mail Configuration, Bounded Registration/Verification Acceptance and Source-Matrix Consistency Correction

## Dated scope and incoming authority

The later [domain/mail configuration record](phase_6g_r5_domain_mail_configuration.md)
supersedes this checkpoint's no-domain/unconfigured-mail observations only where
it records a subsequent verified change. This earlier inspection and its
unrun registration/OTP gates retain their original scope.

2026-09-21 UTC. One approved R5 slice includes these documentation corrections,
targeted non-secret configuration reads and, only after the author's consolidated
literal confirmation, native Resend configuration and finite registration/OTP
acceptance. This record is an execution checkpoint, not a new 34-row/DA authority.

Fresh start: 2026-09-21T04:44:50Z. Native fetch/FETCH_HEAD/local main/origin/main,
direct remote and GitHub agreed on
`87d149dfc03b42c6bd70e84efb68bafeb39d39c8`, tree
`ddc08cca1b95bbba428977bc25cbd1e0361d1e20`, sole parent
`fdd24a883629752e732b5b71f9d772dde3c818fe`, title
`docs: record Phase 6G R5 delivery and closed deployment`.
Assigned and main checkouts were clean, 0/0 and without active Git operations;
no external MOVED MAIN. The new local branch is
`codex/phase-6g-r5-native-resend-registration`.

The first sandbox fetch could not write shared FETCH_HEAD; a main-checkout read
also hit owner-context trust enforcement. Supported owner-context execution
completed both gates without changing safe.directory, permissions, proxy, remote,
Windows, Git or Environment configuration. Those failed attempts are excluded.

Accepted runtime remains `fdd24a883629752e732b5b71f9d772dde3c818fe`, tree
`d97649b4b0daa6dd078e7076dbcec29eb8396661`, parent
`faedaa4d77845682fd5337d4e7d64cd842714a28`.
Incoming docs main differs only in handoff/history. GitHub freshly re-read
material CI35555837240 and status CI35557700218 as successful normal push runs,
attempt1; neither was rerun. The original failed CI35555087322 remains failed
history, not a first-attempt pass.

## Existing owners and unchanged runtime

The existing Render snapshot, BFF configuration/factories/resources,
auth HTTP/runtime/models/admission and Auth0 profile still own exact
`GMI_BFF_PUBLIC_SIGNUP_ENABLED=true|false`, no-store capabilities and
controlled/public navigation. React AccountSessionBoundary/accountCapabilities,
accountSession, BffTransport and strict BffWire decoding remain the UI owners.
OIDC initiation/callback/handoff, AuthDB first binding, existing PostgreSQL UoWs,
session security and research-cost admission retain identity and transaction
ownership. Full enabled BFF is 28, disabled is 0; schema remains r4it0016.

No production/test/configuration/dependency/CI classifier, C1 Action, migration,
grant/RLS, issuer, callback, session or research behavior changes here.
The signup flag controls navigation; it is neither an Auth0 connection setting
nor a complete registration breaker. Default no-research/no-positive-allowance
acceptance for new owners remains source/synthetic evidence until separately
observed live. No production SQL or ledger read occurred.

## Fresh non-secret observations and limits

All observations below use the identified GMI target and supported browser UI.
No key value, password, OTP, cookie/storage, DSN, raw callback or private report
was read or retained. Provider account login was performed by the author.

| Target / layer | Fresh observation | Limit |
| --- | --- | --- |
| Render | Service srv-daj0dkm7bikc73aac6g0, gmi-portfolio, Free. Live deployment dep-daoa71jtqb8s73b67pv0 points to exact fdd24a8; Auto-Deploy in its row. GMI_BFF_RESEARCH_MODE is closed | No configuration save/deploy or manual restart. Prior startup receipt remains archived, not a fresh log/PG audit |
| Render identity binding | Issuer https://dev-te4jlf78n2vyb8mg.us.auth0.com/; client Fyu0LEsKt6Pptr9GtOHonYZW8GvfLbzC; connection con_pjymA3fa09Wp0T18 / Username-Password-Authentication | Only these allowlisted non-secret values and research mode were individually shown; no full environment export or secret reveal |
| Public signup capability | One agent navigation to the exact public capability URL showed Render's application-loading/wakeup interstitial; no business JSON observed before the tab was closed | Actual capability remains UNVERIFIED. No agent reload/retry, login, session/history or registration probe; platform refresh/request totals unknown |
| Auth0 connection | Correct development tenant and exact connection confirmed after author login. Disable Sign Ups on; Requires Username off; domain-level promotion off; Improved brute force protection on. Applications tab lists one enabled gmi-portfolio Regular Web Application matching the client above | Connection closure is a settings observation, not a live endpoint denial matrix |
| Attributes / password | Email is displayed as active for login/reset, create/update, required signup and verification. Password ACTIVE; Passkey not marked active. New Attributes Configuration still offers Activate | Flexible Identifiers is not activated. Email uniqueness, actual OTP activation and full password conditions remain unverified; no Activate or setting change |
| Auth0 plan / login engine | Library describes Free plan; tenant also displays 14 trial days remaining. Core configuration exposed no selected login-engine radio value | No long-term Free OTP entitlement or Identifier First acceptance inferred. US-5 remains archived geography; no issuer/region change |
| C1 | gmi-portfolio-c1, Action d9740a42-e71c-43ad-99d3-61ee520de489, listed DEPLOYED, Login/Post Login, Node22; editor says up to date | Version History returned an unexpected-fetch-failure error; no retry. Deployed immutable version and ordered binding NOT REVERIFIED. UI also displayed a secrets warning; no Secrets interaction, editor extraction or secret inspection; warning alone is not a verified secret inventory |
| Auth0 mail | Use my own email provider off; native Resend option present but disabled until that toggle is enabled. Templates warn that built-in development/trial mail uses defaults and customizations do not take effect | Native Resend is not configured; no sender/default Reply-To or external writer accepted |
| Templates | Verification Email (Link), Verification Email (Code), and Change Password (Link) display enabled. From/Subject fields blank; link variants show blank Redirect To and 432000-second URL lifetime. Code page documents the code placeholder but no effective OTP TTL was proved | This is UI inspection, not active customized-template or mail acceptance. The first label-based selector failed; a later selection had an input timeout, and fresh state confirmed Code selected. No Save, Try, Reset, test mail or recovery request |
| Resend | Author-selected existing personal team verified. Transactional/Team Free; 0/3000 monthly, 0/100 daily, 0/3 domains, 10 req/s displayed; transactional pay-as-you-go off/disabled. Domains shows none; Suppressions navigation exists | Bounded UI facts, not billing audit, suppression behavior or support/SLA acceptance. A user-opened new-team flow showed paid plans; exited without checkout |
| Existing Resend key | Author reports creating and safely retaining one key. Metadata name Onboarding, Sending access, All domains, No activity | Agent key creation 0; no value read. Read-only edit dialog was canceled unsaved. Domain restriction is a proposed later exact diff, not applied |

The author supplied one controlled test-recipient literal in conversation.
This repository uses the alias **author test recipient** and does not reproduce
the private address. The author reports no known owned domain. No account/domain
purchase, new paid team, subscription, key rotation or mail test is authorized
by that statement. Resend account-onboarding mail, if any, is separate from GMI;
its count was not independently observed.

## Official guidance and outstanding execution sheet

Official pages were read on 2026-09-21:
[Auth0 native Resend](https://auth0.com/docs/customize/email/smtp-email-providers/resend),
[email verification](https://auth0.com/docs/manage-users/user-accounts/verify-emails),
[default login routes](https://auth0.com/docs/authenticate/login/auth0-universal-login/configure-default-login-routes),
[native-integration announcement](https://auth0.com/blog/integrating-resend-with-auth0-email-delivery/),
[Resend integration](https://resend.com/changelog/auth0-integration),
[verified domains](https://resend.com/docs/dashboard/domains/introduction),
[key permissions](https://resend.com/docs/dashboard/api-keys/introduction) and
[pricing](https://resend.com/pricing).

Native Auth0/Resend setup requires a verified sender domain and an author-held key.
Buying a new domain is not a prerequisite to this documentation delivery.
A personal public-mailbox address can receive verification mail and serve as a
confirmed support/reply destination where supported; it does not grant DNS
control over the mailbox provider's domain. Resend's
[resend.dev test sender](https://resend.com/docs/knowledge-base/403-error-resend-dev-domain)
can send only to the email associated with the Resend account. That limited
provider test is not accepted native Auth0 mail or reviewer/public registration
and was not run. No new purchase, alternate provider or test-send authority is
inferred from that question. The author subsequently chose to support other
registrants and requested domain-purchase/custom-site guidance. No domain literal
or purchase was confirmed; website-origin/Auth0 callback migration is not
executed by this mail/documentation checkpoint.
A sender subdomain can isolate mail reputation; it does not require migrating the
website, issuer or callback. No SMTP/custom-mail Action, GMI RESEND_API_KEY,
browser/extension key, template framework or second writer is introduced.
Official OTP prerequisites are Universal Login, Flexible Identifiers and
Identifier First. The documented OTP lifetime is 900 seconds, separate from the
existing eight-minute BFF transaction. Actual tenant availability/settings still
need acceptance. Official default-login routing is not proof that this app has
an accepted login-initiation route; the older exact empty initiate_login_uri
contract cannot be changed silently.

**External mutation and live acceptance are blocked on concrete inputs.**
No complete executable confirmation has been approved. Prepare one consolidated
A-J sheet after the domain and applicable settings are known:

- A/B: use the exact existing tenant/client/connection and selected Resend team;
  verify sharing, one whole-provider writer, sender subdomain/From, supported
  Reply-To/default, real support inbox and DNS owner.
- C/D: obtain actual DNS name/type/value/TTL/conflicts and retention choices;
  define the existing key's exact domain-bound permission diff, author-only
  secure input into Auth0, custody and future revocation responsibility.
  Do not guess DNS records, buy a domain or create another key to fill this gap.
- E/F: propose one new normal account at the confirmed recipient; preserve A/B.
  Minimal happy-path proposal: **2 Auth0 authorizations** (signup, then signin),
  **1 verification-mail trigger**, **0 generic test emails**, **0 OTP resends**,
  **at most 2 status reads of that message**, **USD0 incremental paid spend**.
  These are unapproved ceilings, not a budget; failed/unknown attempts consume
  their allowance and stop. Provider internal retry/queue totals remain unknown.
  Delayed/expired/repeated-mail live cases are NOT RUN under this minimum.
- G: define exact start/end in fresh UTC only after sending readiness; propose a
  fixed 30-minute live window, with separately listed configuration work before
  it. No current window starts, no automatic extension/poll/keepalive.
- H: review exact connection exposure, provider direct endpoints and in-flight
  transactions. No single-recipient restriction has been established; enabling
  a connection cannot be represented as exposing only the planned test address.
  Proposed finish: Disable Sign Ups on, Render flag false, research closed.
- I: separately decide new Auth0 identity, GMI user/session/attempt/audit,
  provider mail metadata, inbox mail and private receipt custody. A task evidence
  deadline/custodian remains missing; do not borrow old report deadlines or
  promise automatic account deletion.
- J: approve exact safe closing/restoration actions for changed fields and their
  operators, including two necessary Render configuration deployments if that
  toggle is used. Retained mail/DNS/key settings require explicit disposition.
  Unknown outcome, unexpected recipient, cost, missing closure, moved main,
  deployment mismatch or secret risk stops new work; no blind retry/secret copy.

## Layered acceptance and action accounting

Configuration modification/effective native Resend readback, Auth0 send,
Resend acceptance, delivery, human receipt, OTP, callback, new owner/session,
empty history, same-owner reentry and live default research/ledger acceptance:
**NOT RUN** in this checkpoint. Settings read above are fresh; existing controlled
accounts and R5 code/PG/security/React acceptance are archived/synthetic.
No delivered/open/click signal is used as proof of identity or human receipt.

Agent GMI authorizations 0; registrations 0; mail triggers/test sends/resends 0;
message-state reads 0; real resets 0; configuration saves/deploys 0; key creations
0; source/model calls 0; new reports 0; production SQL 0. One public capability
navigation could wake the Free service and did not yield accepted JSON.
Console/static/official-doc traffic is not zero network traffic. No claim is made
about unobserved provider retries, onboarding messages or whole-account charges.

No new GMI test identity/session/report was created to close. Provider signups
were observed disabled; Render research was observed closed. The public flag's
code default is false, no flag edit occurred, and live capability is unverified.
The author-created key remains in their custody and was not installed into Auth0.
No sender domain or DNS record set has been selected or verified.
Auth0/Render configuration is unchanged.

## Custody, remaining R5 work and wider scope

The archived active set is 4/5, three roots/one child, not a fresh query.
Reviews report-dc91b20c3512 and report-f9a32bce6da6 plus necessary receipts remain
due **2026-09-25T16:00:00Z**. ITAD root report-3a20a9528f03 and child
report-a7ae427ed54f plus necessary receipts remain due **2026-09-27T16:00:00Z**.
Fresh start04:44:50Z and checkpoint04:54:29Z precede both deadlines; final fresh
UTC comparison belongs to handoff. No report/original/private receipt was read,
copied, deleted, extended or regenerated. Manual disposition remains the author's
duty. Four Neon operations stay UNABLE TO VERIFY with condition C closed; their
old recovery copies are unavailable and no replacement backup/PITR is accepted.
D1-D4 remain user-deleted; baseline.json/final-files.json are unchanged and their
independent deadlines unknown. ITAD child evidence remains PARTIAL.

Password recovery and GMI session safety remain concrete subsequent R5 work:
trusted completion events or bounded reconciliation; event authentication,
integrity and replay/duplicate/order/loss handling; issuer+subject owner mapping;
a trusted revocation entry independent of user cookies/CSRF; existing session
locks/UoW/commit integration; stop-new-dispatch and lawful in-flight cost
settle/close/unknown handling; focused tests and real acceptance.
OwnSessionRevocationService is a user-authorized session owner, not an external
reset-event handler. Provider reset or Auth0 session invalidation cannot establish
GMI opaque-session revocation. No reset is exercised here.

The existing A-I register, seven workstreams and R1-R8 continue through
[the source matrix](v1_source_support_matrix.md), [handoff](../PROJECT_HANDOFF.md)
and sole [G17AH authority](phase_6g_g17ah_v1_release_critical_scope_and_restricted_auth0_provisioning_profile.md).
R1 durable costs are retained; R2's g18m0014/r4ad0015/r4it0016 acceptances stand;
R3 historical report/download evidence is not erased by later file loss.
R4 quality/provenance, corrected Wikidata receipts, partial/child/multi-game/public
support, real export/full closure, sustainable cost/source controls and recovery
remain open. R5 abuse/support and the recovery work above remain; R6 human value
and seven-workstream convergence, R7 exact version/build/deployment/evidence/
migration/rollback/tag/Release contract and R8 bounded maintenance are separate.
Three nondevelopers/four games, one new public dimension Minimum/three Preferred,
OpenCritic/Gamalytic, no BYOK, local opt-in legacy, unscheduled ProjectPG,
existing dependency/browser/reliability risks and original data duties remain.
No universal FullL3/AuthDB-4/HA/multi-environment/commercial prerequisite returns.
G17AG amended-byte final regression: **OMITTED BY USER — NOT PASSED**;
generic proof scheduled slices = 0; DA/6a/6b/W8 and public v1.0 are not closed.
Existing v0.9 tag/annotated object/peeled target/Release are unchanged.

## Documentation and verification ownership

Material manifest is nine Markdown files: source matrix, this execution record,
original R5 follow-up link, handoff, history, README, architecture, positioning
and demo walkthrough. The source matrix separates ITAD personal root/child/key/
quota/billing/public layers and returns stale next-candidate text to history.
README/positioning/walkthrough correct blanket unaccepted or future-live-child
claims; README and architecture correct protected five-slot scope. Local
seven-path semantics stay. AGENTS and sample reports were reviewed without edits;
their stable rules and offline examples do not conflict.
One literal-edit postcheck initially rejected a replacement that retained its
old sentence as a substring. Direct readback identified that helper condition;
a unique rephrased replacement passed the original old-absent/new-once checks.
Two guessed walkthrough/sample paths did not exist; rg resolved the actual
underscore paths for inspection. These were edit/search diagnostics, not tests.

Local verification owns literal-edit readbacks, UTF-8/no BOM/LF, changed links,
scope/privacy/history consistency and whitespace. Normal exact-commit docs CI
owns checkout/whole-push classification/required-step validation. Runtime,
backend/frontend/extension suites, task-PG and native/200% gates are **NOT RERUN**,
not passed by this Markdown correction. External acceptance cannot be replaced
by docs CI. Final material/status SHA, CI and post-push authority are recorded in
handoff/history without recursive self-SHA here. Direct fast-forward/main-only;
no PR, remote feature branch, tag, Release or Project Sources upload.
Delivery was authorized, but no executable tag or Release contract was part of this slice.
