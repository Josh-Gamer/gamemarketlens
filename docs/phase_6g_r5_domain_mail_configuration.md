# Phase 6G — R5: Game Market Lens Domain and Native Mail Configuration

## Current cutover and native-provider result — 2026-09-21

The author approved one additional configuration deployment and replaced the
earlier key choice with the newly author-created **GMI** key. Fresh continuation
authority at06:00:59Z was9aaadafe3fe3b7a58ad82a151903acd2a28bf796,
tree1df05f8bfe5025a19a73f946348e1f82eda2f8ef, parent6c5e8d10.
Native fetch/FETCH_HEAD/main/origin/main/direct remote and GitHub agreed; both
worktrees were clean0/0. The same approved local branch continues this slice.

**The application now uses https://gamemarketlens.com.** The corrected three
Render values below were individually visible and read back before the second
Save and deploy. Deployment dep-daocgpp42hec739aj140 became Live on the existing
fdd24a883629752e732b5b71f9d772dde3c818fe runtime. No rebuild or source
change was needed. The sole Auth0 callback was changed to
https://gamemarketlens.com/api/v1/auth/callback and reload-confirmed.

The original05:38–06:08Z cutover window was retained. Before06:07:47Z,
the apex rendered the protected application over HTTPS; www navigation landed
on the apex; one ordinary Sign in reused the existing provider session and
entered the existing author workspace showing capacity4/5. Confirmed Sign out
returned to Signed out and self-service registration unavailable. No report
body/history export, game search, generation or second login was performed.

Limits: direct navigation to the public capability URL and old onrender root
both returned client-side ERR_BLOCKED_BY_CLIENT. No alternate transport or
bypass was attempted. Therefore the exact old-host HTTP404/Location/Cookie
matrix and direct capability HTTP/no-store response were NOT VERIFIED here.
The actual anonymous product UI showed registration unavailable. Automatic
approval review rejected a four-field Render Show secret readback because
those controls could expose sensitive values; the action was not executed or
retried. Post-save plaintext environment readback is NOT VERIFIED. Evidence is
the exact pre-submit values, successful deployment, reloaded Auth0 callback and
actual new-origin login/logout. These limits are not unconditional G18K acceptance.

The author reports entering and saving GMI in Auth0. A provider-page reload
confirmed Use my own email provider enabled, Resend selected, From
`Game Market Lens <noreply@mail.gamemarketlens.com>`, disabled Save and enabled
Send Test Email. The agent did not inspect or compare secret values. GMI key
metadata IDda21b4cf-56bf-4eb5-9e6a-c9b406eae3e6 was narrowed from Full access/
All domains to Sending access/mail.gamemarketlens.com; reopening its edit dialog
confirmed both saved values. The older Onboarding key remains unused and was
not deleted or reused. No agent-created or rotated key.

On 2026-09-21 the author explicitly authorized sending the same maximum-one
native test to the author-controlled console mailbox. One Send Test Email
activation was performed around 10:00Z; no resend. Resend's first message-status
read showed Delivered for "Email Provider Configuration Test"; the GMI key row
also showed new activity. Message metadata ID:
01a0c369-519c-74e9-9196-f94ed14445c4. The author subsequently confirmed receipt.
This establishes one actual native-provider send and human receipt, not inbox
placement, template/OTP/registration/recovery acceptance or broad deliverability.
The earlier unmatched Playwright selector did not click; no duplicate send.
No secret value, raw email body or private mailbox was read or retained.

The native button has no recipient input; [Auth0's support answer](https://community.auth0.com/t/how-to-edit-the-email-recipient-of-send-test-email-in-email-provider-setup/183305)
describes its console-account destination. The fresh recipient authorization
resolved the earlier blocker. Native configuration follows the
[Resend integration](https://auth0.com/docs/customize/email/smtp-email-providers/resend).
No receiving mailbox or effective Reply-To is claimed. Cumulative slice counts:
mail 1, resend 0, message-status read 1 of maximum 2, existing-author login 1 of
maximum 2, public signup/reset 0, incremental paid spend 0. No additional
deployment or configuration mutation occurred during this mail-only follow-up.
The bounded domain/native-mail outcome is complete with the validation limits
above retained; full R5 and public registration remain outside this result.

Mail follow-up began from native/direct/GitHub main
3a169a922a1fe623a18ef12dd04b432ffbc657fb, tree
b926bb5e63b80a402d2feca016fb0ea30ecc3083, parent 7009813, with both worktrees
clean 0/0. The same seven documentation owners receive the result. AGENTS,
positioning and sample report were reviewed unchanged because contributor,
product-scope and schema boundaries did not change. Per-file literal edits,
encoding, local-link/whitespace/privacy checks and normal docs CI own this
documentation delivery; runtime/PG/native/200% suites are NOT RERUN.

This continuation changes seven documentation owners only: this record, README,
demo_walkthrough, architecture, source matrix, handoff and history. Existing
C1/issuer/owner/session/research/SQL/source/model/schema contracts and old custody
remain unchanged. The earlier preparation/delivery facts below retain their dates.

## Earlier scope and authority

2026-09-21 UTC. The author purchased gamemarketlens.com and approved the exact
six-record DNS manifest, existing Render apex/www binding, three Render fields,
the existing Auth0 client's sole callback replacement, native Resend, and
restriction of the existing author-held Sending access key to the sending domain.
A prior separate approval created only mail.gamemarketlens.com to obtain its
actual provider-generated DNS records. No account, key or domain was purchased
or created by the agent beyond that one approved Resend sending-domain object.

Fresh incoming native FETCH_HEAD/main/origin/main, direct remote and GitHub
agreed on c39c70c1e6bcb6da74e9400efd5d946a96f585a4,
tree 4011db92aff878093d8d58734dc709443da96fb6, parent
8c05c481c47dd3ba275dc4aa3e4f6c8a652c8213. Assigned/main worktrees were
clean0/0 with no moved main. Local branch:
`codex/phase-6g-r5-domain-mail-configuration`.
Runtime remains fdd24a883629752e732b5b71f9d772dde3c818fe; this slice
uses the previously shipped G18K custom-origin entry without source edits.

Approved limits: extra paid spend0; initial configuration deployment1 and
failure restoration deployment1; a fixed30-minute cutover window after DNS/TLS
readiness; existing-author login flows at most2; one test email only to the
author test recipient and at most2 message-status reads. A test control that
cannot target that recipient must not be used. No public signup/new identity,
password reset, research, source/model/report operation or production SQL.
The private recipient address and credentials remain outside this repository.

## Verified DNS and domain preparation

Cloudflare Registrar freshly showed Active after the author's contact-email
verification; the earlier warning is resolved. The account login email and
registrant contact email were separate observations. The zone started empty.
Exactly these six records were saved and read back, all TTL Auto and DNS Only:

| Type | Relative name | Content |
| --- | --- | --- |
| CNAME | @ | gmi-portfolio.onrender.com |
| CNAME | www | gmi-portfolio.onrender.com |
| CNAME | rsend.mail | rsend.forge.rmta.net |
| CNAME | send.mail | send.forge.rmta.net |
| TXT | resend._domainkey.mail | Exact public DKIM value generated for Resend domain7bae39c7-1a78-4ca7-a017-52a6f2b8cce8; matched the approved value and Cloudflare readback |
| TXT | _dmarc | v=DMARC1; p=none; |

The provider's actual two CNAME records are authoritative; older generic
MX/amazonses SPF examples were not substituted. No root MX, inbound mailbox,
Cloudflare proxy/delegation, custom redirect rule or unrelated record was added.
DNS UI had asynchronous/stale selection and one detached-node/wait failure;
fresh state was used to resolve it. No duplicate records were created.

Render service srv-daj0dkm7bikc73aac6g0 now binds gamemarketlens.com and
www.gamemarketlens.com, with the latter redirecting to the apex. Both read
Verified / Certificate Issued. The Hobby workspace had0/2 included domains
before these two bindings; no paid upgrade. The old onrender binding remains
enabled for recovery.

Resend domain7bae39c7-1a78-4ca7-a017-52a6f2b8cce8 is
mail.gamemarketlens.com, us-east-1, Return-Path send. It reached Verified.
Sending is enabled, receiving disabled. Configuration offers to configure a
tracking subdomain; none was configured. No tracking/receiving action occurred.
Existing key Onboarding remains Sending access; its saved domain restriction
was freshly reopened and read as mail.gamemarketlens.com. No key value was read,
copied or retained; no key creation, rotation or deletion occurred.

## Cutover execution and current checkpoint

Window start2026-09-21T05:38:00Z; original end06:08:00Z.
The first Render Save and deploy created dep-daoc5p142hec73998c90, but
fresh field readback showed the three original values. Edits to initially
hidden values did not persist. This attempt is not a successful cutover.
Auth0's callback had saved the new origin, so the approved recovery restored
its original sole callback; a subsequent reload confirmed the old value.

The three replacement values were then entered into individually revealed,
allowlisted non-secret value fields and read back before submission:

- GMI_RENDER_INGRESS=tls-only-free-custom-origin
- GMI_BFF_EXPECTED_ORIGIN=https://gamemarketlens.com
- GMI_BFF_CALLBACK_URI=https://gamemarketlens.com/api/v1/auth/callback

An additional configuration deployment requires the author's explicit budget
extension; the prepared form is not delivery evidence. Auth0 issuer, other
origin/logout lists, C1, RENDER_EXTERNAL_HOSTNAME and research closure remain
unchanged. Final website/login outcome is pending execution.

Native Auth0 Resend was selected and From prepared as
`Game Market Lens <noreply@mail.gamemarketlens.com>`.
The author must enter and save the existing key in the provider console.
No API key was entered by the agent. Final saved-provider and mail-test outcome
are pending. No working Reply-To or receiving mailbox is claimed.

## Preserved boundaries

Current-host acceptance does not retroactively pass the historical G18K
six-flow proposal or its unrun gates. No session-cookie/token migration,
wildcard callback, second app origin, runtime/CI/Blueprint change or custom
mail Action/SMTP writer is introduced. Signup/OTP entitlement, C1 immutable
version/binding re-verification, abuse/recovery and reset-event-to-session/cost
settlement remain separate work. Existing native-mail checkpoint observations
retain their dates rather than being rewritten as present state.

Old custody remains unchanged: Reviews/necessary receipts due
2026-09-25T16:00:00Z; ITAD parent/child/necessary receipts due
2026-09-27T16:00:00Z. Four archived Neon terminal operations remain UNABLE TO
VERIFY with condition-C review closed; old recovery copies unavailable,
D1-D4 user-deleted, independent baseline.json/final-files.json deadlines unknown,
archive4/5 and child PARTIAL preserved. No old private artifact access,
reconstruction, deadline extension or automatic cleanup.

## Verification and delivery ownership

The seven-file Markdown manifest is this record, PROJECT_HANDOFF, milestone
history, README, G18K's dated successor pointer, the earlier native-mail record
and v1_source_support_matrix. Full per-file diffs were reviewed; UTF-8/no BOM/LF,
whitespace and private-recipient/key exclusion passed. Added local links resolve.
No runtime/test/configuration/dependency or CI input changed; runtime/PG/native
acceptance suites are NOT RERUN, not new passes. Required normal docs CI owns
checkout, whole-push classification and required-step validation.

At2026-09-21T05:48:14Z, both known custody deadlines remain future; no old
artifact access or disposition occurred. Website remains on the old canonical
origin; the corrected Render form and author-key entry are handoff work.
Test email0, message-status reads0, author logins0, signup/reset0, paid spend0.
The first configuration deployment is Live on fdd24a8 and did not change the
canonical values. Additional deployment and final provider/test acceptance
are not implied by this record's Git delivery.

Direct fast-forward/main-only delivery is authorized. Its actual material,
normal docs CI and post-push evidence belong to the compact handoff/history
status correction. No PR or remote feature branch. Delivery was authorized,
but no executable tag or Release contract was part of this slice.
