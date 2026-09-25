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
[the source matrix](../../v1_source_support_matrix.md), [handoff](../../../PROJECT_HANDOFF.md)
and sole [G17AH authority](../../phase_6g_g17ah_v1_release_critical_scope_and_restricted_auth0_provisioning_profile.md).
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
No PR, remote feature branch, tag, Release or Project Sources upload occurred.
Delivery was authorized, but no executable tag or Release contract was part of this slice.

## 2026-09-21 — Bounded Registration, Email Verification and First Activation on the Game Market Lens Origin

This is a later, separately authorized **Phase 6G — R5** execution in the same
release work grouping. Earlier NOT RUN and unconfigured-domain/provider
statements above remain dated history. The domain/mail record retains its
independent scope; its provider test is not this user verification.
**The real main-user authentication loop passed. Overall execution is PARTIAL**
because timely navigation closure failed on its first deployment and the main
mail's Resend accepted/delivered state was not observed.

### Fresh authority and exact resources

Native fresh fetch, FETCH_HEAD, local main, origin/main, direct remote and
GitHub resolved incoming main `321f4b4d83141b4054ada80b4643de16e66feb47`,
tree `69ad4b1a15b7027a2ea5d8fa279cd74ae0d08e20`, sole parent
`f2dee11d9fbefef9e4f08f6f4b7df4f4cba894ad`, title
`docs(r5): close native email verification delivery record`.
The assigned main checkout was clean, 0/0; worktree ownership and unrelated
checkouts were inspected. Fresh checks before opening and before documentation
still agreed: no external MOVED MAIN. Local delivery branch:
`codex/phase-6g-r5-bounded-registration-activation`.
Initial sandbox FETCH_HEAD/credential-manager attempts were excluded environment
incidents; supported owner-context native Git succeeded without persistent
Windows/Git/proxy/Environment changes or command-scoped proxy recovery.

Runtime stayed `fdd24a883629752e732b5b71f9d772dde3c818fe`, tree
`d97649b4b0daa6dd078e7076dbcec29eb8396661`. The archived product
CI35555837240/job106199187266 was not rerun. Incoming material docs
CI35586738788/job106291721076 and final docs CI35586886317/job106292188556
remain separate from this slice's later docs checks.

The accepted origin is https://gamemarketlens.com. Render service
`srv-daj0dkm7bikc73aac6g0`, issuer
`https://dev-te4jlf78n2vyb8mg.us.auth0.com/`, formal client
`Fyu0LEsKt6Pptr9GtOHonYZW8GvfLbzC`, and original connection
`con_pjymA3fa09Wp0T18` / Username-Password-Authentication were reused.
The three canonical-origin values, sole callback
`https://gamemarketlens.com/api/v1/auth/callback`, namespace, allowed
origin/logout lists and empty initiate_login_uri were not changed. www, old
onrender binding, sending DNS/domain, native Resend and GMI key were retained.
No domain/provider test, Show secret, key creation/read or alternate SMTP/Action.

C1 `d9740a42-e71c-43ad-99d3-61ee520de489` / gmi-portfolio-c1 showed
Version 1, Node 22, deployed Sep13 3:40PM; the ordered Post Login flow contained
only C1 and showed saved/live state. The immutable version UUID was not exposed:
editor currency is not claimed as immutable-version proof. C1 source, deployment,
exact client/connection restrictions and password attestation were unchanged.
Native provider identity, From Game Market Lens <noreply@mail.gamemarketlens.com>,
verified domain `7bae39c7-1a78-4ca7-a017-52a6f2b8cce8` and Sending access
key metadata `da21b4cf-56bf-4eb5-9e6a-c9b406eae3e6` were narrowly checked.
Neither a working From nor delivery establishes inbound mail/Reply-To/support.

### Consolidated approval, settings and development test

The author approved Free/USD0, one new development connection and dev identity,
then one genuinely new formal identity. Private email literals stay outside the
repository: **R5-attributes-dev-test-user** and **R5-registration-test-user**.
The formal address had no Auth0 match before registration and no production GMI
binding at baseline. The development Gmail address already had an original-
connection identity; the test created a separate subject only in the dev
connection, never presenting it as the formal new account or reusing A/B.

The author confirmed no previous actual Attributes development test. Activation's
development-test acknowledgment was not falsely accepted. A second tenant was
blocked by the observed Free one-tenant allowance; no subscription was purchased.
A same-tenant development connection was explicitly approved. The UI showed
Free with 14 trial days, Custom Email Provider included and Email Workflow Trial.
This successful current-tenant OTP exercise does **not** establish perpetual
Free OTP/Email Workflow entitlement. No USD35 subscription/upgrade/overage was
accepted; future entitlement and long-term quotas remain open.

| Field / resource | Actual change and disposition |
| --- | --- |
| Universal Login | Existing new Universal Login retained |
| Tenant authentication profile | Identifier + Password to Identifier First, retained after successful dev OTP; tenant scope includes existing A/B. Save warned that custom prompts reset; inspected English login/signup defaults, not an all-language backup audit |
| Dev connection | Created gmi-r5-attributes-dev, con_mjdGdsf4yCQdTdsW; Email required for signup/profile and verification, login/reset identifier, OTP, password active; no phone/username/passkey/social change. Finally Disable Sign Ups on, both app bindings off; retained |
| Dev application repair | First Try Connection failed invalid_request / connection not enabled. Author then approved one SPA gmi-r5-attributes-dev-test, client KnZyxIY2LOCF1zWfi7PCjnt23z3CTybL, only dev binding and one additional dev authorization. Its automatically enabled original binding was removed; no GMI client/Action edit or Management API grant |
| Original Attributes | Activated only after real dev OTP/password receipt and verified identity. Email verification changed Link to Email OTP; reopened configuration showed OTP checked and Save disabled. Required email/profile, login/reset identifier and Password Active preserved; legacy uniqueness retained, a separate raw uniqueness option was not independently exposed |
| Templates | Verification Email (Code) enabled, default From/Subject inherited; no template edits. Welcome disabled; no extra welcome send approved |
| Temporary exposure | Original Disable Sign Ups on/off/on; Render public flag absent/true/false. This was not an email whitelist. Shared/provider paths could permit other registrations during exposure; no claim of tenant-wide identity count exactly two |

The approved initial dev window was 11:46:29–12:06:29Z; its failed authorization
sent no mail. Early checkbox toggles were not saved, so that initial opening or
closing was not established. The explicitly approved repair window was
12:01:07–12:21:07Z. The second authorization initially reached login while signups
were still disabled; after discovering the floating Save requirement, the dev
opening was explicitly saved. Normal Edit -> Sign Up continued that same
transaction, without a third dev authorization.

One development OTP mail was triggered. The author personally submitted OTP and
new password and confirmed receipt. Auth0 showed Verified. Resend metadata read 1
showed Delivered for `01a0c3dd-a546-7398-9e09-8a7e94d408e8`; no subject/code/body
was read. Its final `access_denied / GMI authentication unavailable.` was expected
from C1's original client/connection boundary. This proves neither a GMI callback
nor C1 password evidence for the dev account. Production readback found zero dev
subject bindings. The dev connection was saved closed and the SPA unbound before
12:19:57Z, inside the repaired window. Resources/identity were retained.

The author approved the changed ceiling: dev authorizations 2 plus formal GMI 2,
OTP triggers 2 total, zero resend/test/reset; each mail allowed at most two
safe status reads. USD0, source/model 0, no positive research allowance remained.
The short shared-connection exposure and tenant profile impact were accepted.
No account was deleted to repeat a test.

### Formal registration and independent first activation

The author reconfirmed the formal inbox ready. Render opening deployment
`dep-daoi9t6gekts73cd2uj0` began at **12:37:08Z**, duration 1m11s; its
12:38:11.304745Z startup receipt showed research closed. Menu selection had
submitted the save earlier than the later announced 12:44:44–13:14:44Z window.
The discrepancy was diagnosed before formal authorization; the closing deadline
was tightened to **13:06:00Z**, not extended. The original Auth0 signup switch
remained closed during that diagnosis. Its explicit opening Save completed
before the first GMI authorization. Exact provider-switch timestamps were not
independently logged; no fabricated precision is supplied.

A new normal-origin page survived a Render Free cold start and displayed Create
account. One click initiated sign_up at **12:57:10.882297Z** and reached Create
Your Account for gmi-portfolio. One submit of the approved email reached Verify
Your Identity and triggered the one formal OTP mail. Before the author submitted
OTP, a fresh normal GMI page request showed **Signed out**. No flag manipulation,
fake callback, API signup or direct database identity insertion occurred.

The author confirmed receiving the actual code mail and completing OTP/new
password. At **12:59:52.623138Z**, the original trusted callback completed and
atomically established a new owner, exact external binding and application
session. The UI showed Signed in, Saved reports 0/5 and
"No recent reports have been saved yet."

The existing production Neon SQL editor used the existing privileged audit-
capable console role, not newly requested permissions. Seven bounded transactions
enforced REPEATABLE READ READ ONLY, 8s statement/2s lock limits. Actual schema
r4it0016 and SELECT visibility were checked first. No credentials, raw token/code/
state/nonce/PKCE, report bodies, full dump, writes or grants were accessed.
The role itself is privileged; transaction read-only enforcement does not make it
an intrinsically least-privilege database role.

| Layer | Observed evidence |
| --- | --- |
| Mail trigger / human receipt | One formal verification-code request; author confirmed received and completed |
| Resend accepted/delivered | NOT OBSERVED for formal mail. Automatic approval review rejected opening an unfiltered Emails list because it could expose unrelated metadata. No workaround or second attempt; no formal mail ID retained |
| OTP / provider identity | Author submitted privately; exact Auth0 identity shows Verified and Block User available, not blocked |
| Callback security | Persisted completed/consumed sign_up, exact configured client and exact identity/session link; email_verified true. Original unchanged signature/issuer/audience/state/nonce/connection/C1-password validators remained in force; raw token claims were not separately exported |
| First owner / history | One exact issuer+subject+email binding, one distinct ordinary user/active owner, different from A/B; zero reports and UI 0/5 |
| Default eligibility | No new-owner cost row, no eligible/positive allowance, zero cost operations; global false. This combines live default-state proof with the earlier global-enabled synthetic refusal test, not a live global-enabled test |
| Reentry | First normal Sign out completed. One Sign in at 13:04:52.981401Z completed 13:04:55.629015Z with the same exact identity and owner, no second owner. Provider SSO reuse was observed; no forced fresh-password/MFA claim |
| Final sessions / audit | By 13:08:57.021247Z both application sessions had user_logout revocation. Exact read 13:15:59.592515Z showed one binding, matching signup/signin identity links and succeeded activation, session issue, login and two session-revoked events |

GMI logout is not Auth0 global provider logout. Original Auth0 registration was
saved closed before the second signin and reload-confirmed checked afterward.
Closing signups does not delete existing identities or revoke in-flight grants.

At baseline 12:28:00.553692Z and final 13:10:24.456443Z, A remained ordinary
user/active, one binding, 14 session rows/one valid, four active reports,
eligibility false and 25 historical cost operations. B remained user/disabled,
one binding, three session rows/zero valid, no reports/cost row/operations.
Global remained false, spent_units 32454700, held 0 and active 0; A's matching
spend/held/active counters were unchanged. Only metadata of the four permitted
report IDs and the existing B session anchor were used; no other report body was
opened. A's pre-existing positive historical limit was not newly granted.

### Closure, counts and retained obligations

First Render closing save `dep-daoincrbc2fs73e6b1q0` began **13:05:55Z**,
duration 3m48s, unchanged runtime; startup at 13:09:44.296951Z remained closed.
It did not establish public flag false: a freshly loaded and then separately
created product page still displayed Create account. The hidden textarea edit
was not supported by the running result. Exact backend field value was not
read. This failed closure and the missed deadline remain PARTIAL.

The author explicitly approved **one additional closing deployment only**:
remove and re-add the same non-secret field as literal false using normal UI.
The replacement input was observed empty then visible with enteredFalse=true.
No Show secret or unrelated variable change. Deployment
`dep-daoitt0ae00c73cn1u2g` began **13:19:48Z**, reusing the same runtime;
its 13:23:15.574848Z startup record remained research closed. The deployment
failed after 15m00s with a port-scan timeout/no open ports, despite the same
instance logging Application startup complete and Uvicorn on 0.0.0.0:10000.
Those conflicting observations do not establish a product-code root cause.
The author then explicitly authorized diagnosis and repeated closure retries.
A first specific-commit dialog was canceled because it would turn off the existing
After CI Checks Pass auto-deploy policy. Saving the unchanged configuration
produced no new deployment. The authorized retry therefore explicitly selected
the original full runtime SHA, not latest docs main. Typing the SHA only filtered
the list; the disabled submit was not a deployment. Selecting its sole radio
result and submitting created `dep-daoja82d0e5s738gsrqg` at **13:46:08Z**.
That exact-runtime rebuild succeeded in 2m09s, with research closed at
13:48:09.888141Z. By the fresh **13:52:05Z** checkpoint, a newly created normal
origin page showed Signed out, only Sign in, and "Self-service registration is
not available." Navigation closure is now accepted; the earlier deadline failure
is not erased. The manual-deploy side effect changed Auto-Deploy to Off; it was
restored and read back as After CI Checks Pass. Existing ignored paths include
PROJECT_HANDOFF.md and docs/**, so this documentation does not require deployment.
No port, start command, runtime code, cache or unrelated environment field changed.
The platform-scan/root-cause limitation remains, despite successful retry.

Final transaction at 13:47:46.901834Z/13:47:47.269073Z confirmed the same A/B,
global/cost/report state above and the same single new owner/binding, no cost row
or reports, and both sessions revoked. Dev signup and both disabled app bindings
were also freshly rechecked; original signup remained closed throughout retries.

Actual totals: dev authorizations 2; GMI authorizations 2 (one signup, one signin);
new provider identities 2 (one dev, one formal); new GMI owners 1; GMI sessions 2,
both normally revoked. OTP triggers 2; OTP resend/provider test/reset 0.
Successful safe mail-state reads: dev 1, formal 0; one formal list action was
rejected before reading. Internal browser/Auth0/Resend retries/request/send totals
are unknown. Current Resend usage before formal mail was 2/3000 month, 2/100 day
including the historical provider test; no tenant-wide exactly-two-mails claim.
Render deployments **4**: three configuration deployments (opening, ineffective
closing, failed extra closing) plus one expressly authorized exact-runtime manual
retry. Restart/cache clearing 0. Production read-only transactions **7**;
agent SQL writes 0. Paid/source/model/research/report work and new allowance 0.

Another automatic review rejected a combined Render selection/Auth0 Cancel
because an OTP Save might still be pending. A new read proved Save disabled and
OTP selected; the same safe Cancel then succeeded. This did not authorize
discarding unsaved configuration. Old Show secret/direct-host observation limits
remain; no repeated challenge, provider test or old-host cookie/404 matrix.

The author keeps both controlled test identities for later R5, with no research
allowance; dev connection closed/unbound, formal connection closed. Test inbox
mail and limited private receipts have the separately approved deadline
**2026-09-28T16:00:00Z**. Identity/session/audit retention and future deactivation
are separate and have no automatic deletion authority. Native provider, GMI
sending key, From/domain/DNS, apex/www and accepted callback stay. Activated
Attributes/OTP/Identifier First stay; this is not an all-settings rollback.

Reviews/necessary receipts remain due Sep25 16:00Z; ITAD parent/child/necessary
receipts Sep27 16:00Z. Fresh Sep21 checks precede these deadlines. The original
active4/5 set was preserved without body/original/receipt access, extensions or
cleanup. Four missing old Neon branches remain unavailable, operation results
UNABLE TO VERIFY and condition C closed. D1-D4 remain deleted by the author;
baseline.json/final-files.json custody deadlines remain unknown; child PARTIAL
and capture gaps remain. No new recovery/PITR acceptance.

Only the next candidate is the minimum password-recovery/GMI opaque-session
safety implementation assessment: trusted event or bounded reconciliation,
issuer+subject mapping, replay/order/loss handling, revocation transaction and
in-flight cost settlement. Manual Sign out/Revoke and provider reset do not
implement that obligation. No reset was run, permanent public signup accepted,
or support/abuse/long-term mail entitlement closed. R4 and R6-R8, source expansion,
three nondevelopers/four games, G17AH sole34-row/DA and existing custody duties
remain as stated above; no old-origin browser/extension/download/200% acceptance
was transferred to the new origin.

Documentation changes are this appended record, handoff, milestone history and
the source matrix. AGENTS, README, architecture, demo walkthrough, positioning,
sample report and the original R5 code checkpoint were reviewed; their historical
or closed-access scope does not need rewriting. No product/test/schema/migration/
Action/CI change, full product/PG/Auth0 proof rerun, PR, remote feature, tag, Release
or automatic Project Sources upload. Native Git and normal exact-head docs CI
own delivery; product steps skipped are not new PASSED evidence.
