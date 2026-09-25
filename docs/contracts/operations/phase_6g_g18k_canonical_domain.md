# Phase 6G-G18K — Canonical Application Domain and Controlled Origin Cutover

2026-09-21 successor: the author has purchased gamemarketlens.com and separately
approved its exact website/mail configuration. The
[R5 domain/mail record](../identity/phase_6g_r5_domain_mail_configuration.md) owns actual
DNS/TLS, configuration, cutover and recovery observations; it does not turn the
historical proposal below into completed acceptance.

Historical 2026-09-14 decision: **The author then deferred custom-domain purchase
and hosted cutover.** Keep the prepared custom-origin code and
regressions, while the application continues on
[GMI on Render](https://gmi-portfolio.onrender.com) with `tls-only-free`.
[G18L](phase_6g_g18l_check_gated_deploy.md) proceeds with necessary CI and deployment
after checks on this existing origin. A domain is neither pending selection nor
a prerequisite; no DNS or domain action is authorized by this successor.

G18K delivered only material M `27a83b8cbaee4f55c0afb1f0250018c61f28ff81`.
The supplied independent review accepts its bounded preparation, recorded 842
focused/6,848 full-backend, Ruff/mypy and correction evidence. That review did not
rerun tests or inspect cloud consoles. There was no G18K S or second push and no
custom-domain acceptance. The cutover/rollback proposal below is retained as an
unexecuted historical plan; G18L does not manufacture a domain-success record.

## Baseline and accepted predecessor

Native fetch, direct remote main and GitHub connector agreed on B
`7f0de4133d1d54b7d05eb964022ccd5849e9f4fd`,
title `docs: record Phase 6G-G18J cloud acceptance status`,
tree `56fe5d6b5f135a8292fd7899d2d7623fe19ed1b7`,
sole parent `26eb1d016c880ef860335f5993c0d237eaee45f9`.
The supplied AGENTS, Render entry, G18J and G18J.2 blob identities matched.
The assigned clean detached worktree matched B; the approved local feature and
authority path were unused. Feature: `codex/phase-6g-g18k-canonical-domain`.

The supplied bounded independent G18J Pass and
[recorded cloud evidence](phase_6g_g18j_cloud_acceptance.md) remain accepted:
one real free deployment, two verified controlled first PG bindings, bounded
session/rotation/logout/cross-account denial, one restart, research closure and
natural cold access. This task does not reclassify that as report isolation,
cost control, recovery/deletion, peak memory, bounded total shutdown or commercial
acceptance. Both actual source corrections and their failures remain unchanged.

The last accepted running revision is
`0a0deae36f383a9ff381c7847ca3b1e2257f7c4a`; later G18J M/S changed only documents.
No redeployment is required merely to catch up with those documents. Current
provider-console state and running revision have not been reobserved in G18K.

## Exact entry change and preserved ownership

The only production change is `api/render_entry.py`. The finite ingress choices
are `tls-only-free` and `tls-only-free-custom-origin`. Missing or unknown choice
fails for enabled mode. The original choice still requires the exact default
onrender host. The explicit custom choice requires one non-onrender application
hostname. `RENDER_EXTERNAL_HOSTNAME` remains the platform-provided, strictly
validated onrender service identity and must never be manually replaced.

`GMI_BFF_EXPECTED_ORIGIN` remains the sole application-origin authority. The
entry reuses the original canonical HTTPS origin validator and additionally
rejects every explicit port, including 443. It derives the one admitted Host
only after validation. No wildcard, alias array, suffix-based request matching,
Unicode conversion, automatic www/apex alias, arbitrary path, user-info, query,
fragment or forwarding-header authority is introduced. Punycode remains subject
to the existing validators; this is not a new general IDNA implementation.

The original BFF configuration requires the callback to equal expected origin
plus `/api/v1/auth/callback`. Invalid configuration fails before Engine/client
acquisition. Disabled mode reads only its mode and retains zero resource I/O.
The selected Free TLS topology must still be verified in the actual service:
Render terminates public TLS and forwards HTTP; its bound port is not directly
public and Free cannot receive private traffic. The adapter admits exactly one
raw Host and incoming HTTP scheme, changes only ASGI scheme to HTTPS, and
preserves Host/raw_path/client/headers and original lifespan ownership.
[Render port and TLS topology](https://render.com/docs/web-services),
[managed TLS](https://render.com/docs/tls).

No authentication handler, issuer, client, connection, C1 Action/claim namespace,
scope, state/nonce/PKCE, session/CSRF/other keyring, PG binding, owner, schema,
migration, role or RLS implementation changes. Generic and controlled activation
retain their original behavior. The 25 business operations, finite protected
bundle, three database resources, single worker, proxy_headers=False, disabled
access logs and 25-second request-drain remain. Total cleanup within the platform
shutdown window remains unproved. All research/continuation barriers and their
decoded-path handling retain the fixed 503, with no environment enable switch.
No frontend, extension, dependency, lock, Environment or Blueprint change.

Old-host requests reaching the app return fixed 404 without Location or Cookie
headers, including callback code/state queries and POST/DELETE. No redirect,
query transfer, token migration or duplicate private-workspace entry is added.
A new host requires normal Sign in for the two already bound users; host-only
Cookies are not copied or widened. Stop starting old-host authorization flows
before cutover; unfinished flows expire/fail under their existing rules.

## Official platform check and pending concrete confirmation

Checked 2026-09-13: Free supports custom domains and managed TLS. Render's custom
domain guide lists two included domains for Hobby and $0.25/month per additional
domain; actual remaining quota and any billable side effects are unverified.
Adding apex automatically adds www and vice versa with platform redirection.
Prefer an already owned ordinary subdomain, and enumerate any automatic pair
before approval. Do not infer ownership, availability, zero cost or certificates.
[Custom domains](https://render.com/docs/custom-domains),
[Free boundaries](https://render.com/docs/free).

For an ordinary subdomain the documented record is CNAME to the service's actual
onrender hostname, read again from the selected service. Apex requires the
provider-specific alternative and its paired-domain review. Inspect existing
records before changing only the approved hostname; retain original values for
rollback. The provider guide's broad AAAA advice does not authorize removing
records across the zone, MX/TXT/CAA, other hosts or nameservers. Check relevant
CAA compatibility if present. No Cloudflare proxy/CDN is approved.
[DNS configuration](https://render.com/docs/configure-other-dns).

Before any cloud write, show one exact approval package: canonical hostname and
ownership; current dedicated Render service identity/plan/domain quota; exact
DNS old/new records, provider, automatic aliases and fees; the new expected
origin/callback and same Auth0 application's precise allowed callback; verified
pushed M; short maintenance/rollback steps; and the bounded identity test budget.
Use existing Render gmi-portfolio / srv-daj0dkm7bikc73aac6g0, existing dedicated
Neon database and original Auth0 resources only after rechecking current state.
Purchases, terms, payment and secret/password/MFA entry remain user actions.

After approval and M push/readback: add the domain and exact DNS; verify platform
domain status and certificate; stop old auth flows; coordinate the compatible
origin/callback configuration and exact Auth0 callback in a short window; deploy
M manually; verify the actual running SHA and protected cloud build. Inspect the
current Render save/deploy options so new values do not reach old incompatible
code. DNS/TLS success with application 404 before origin cutover is an intermediate
state, not complete acceptance or proof the DNS operation failed.

Only adjust Auth0 callback fields required by the existing flow. Do not change
issuer/C1 or populate unrelated CORS/logout URLs. Keep the default Render domain
binding as recovery infrastructure; the application still accepts one host.
Rollback coordinates compatible code, ingress mode, expected origin, application
callback, Auth0 callback and saved DNS state. Code-only rollback with incompatible
configuration is invalid. No new service, region, database, paid plan, migration,
root certificate, proxy/hosts/Windows change or private .env read is authorized.

## Verification and delivery state

Ruff format/check and full mypy `src tests` passed: 410 formatted Python files,
384 mypy files, zero final errors. Focused entry/config/resources/bundle/auth/
session regression passed 842 tests in 18.04 seconds. Complete canonical offline
backend passed 6,848 tests in 254.48 seconds, exit 0, with 123 additional cases
over the accepted 6,725-test predecessor. Both runs reported only the existing
Starlette deprecation warning. No full suite failed or required a test retry.

The first new-test format probe required literal formatting corrections. Initial
full mypy found one test import/export error (`render_entry.os`); an explicit
test-owned os import corrected it before the complete zero-error rerun. These
results are retained, not counted as passes. No timeout, retry, assertion removal
or dependency/configuration change was used.

Tests use the current worktree's verified editable Python, canonical backend cwd,
the existing child-isolation helper and collection-early network/OpenAI guards.
All temporary files, logs and mypy caches are external; a child audit guard
prohibits opening private .env outside synthetic task fixtures. Task process
preflight found no overlapping verification. Initial restricted native Git
HTTPS read failed before a remote response, restricted process inspection was
denied, and the sandbox identity could not establish primary-checkout ownership.
Supported host execution completed these reads without a safe.directory or other
configuration change. Allowlisted Process/User/
Machine proxy and Git-specific transport variables were unset, with no matching
system/global/local Git proxy configuration. DNS returned a synthetic-range
address; that alone does not establish the failure's cause. Normal host Git
succeeded with no proxy override or persistent setting change. Failed attempts
are excluded environment incidents and grant no provider access.

Frontend/extension/CLI/native-browser/200%/exclusive-PG/migration/cloud-build/
new-domain login and cold-start gates are NOT RERUN in this backend preparation.
No real database, login, email, source or model operation ran. No console secret,
Cookie/token/code or raw HAR was read. Existing G18J data custody and retention,
resource/identity/key preservation and known limitations continue unchanged.

Material manifest: the Render production entry; existing Render unit and
controlled-activation integration tests; new `test_render_custom_origin.py`;
backend README; architecture; this authority; G18J's successor pointer; and
prepared pointers in PROJECT_HANDOFF and milestone history (ten files total).
AGENTS, root README, sample_report, project-positioning and demo_walkthrough were
reviewed unchanged: stable contributor rules, hosted workflow, schema `3c.3`,
`automatic_research_report_v1` and source/provider boundaries do not change.
Public URLs continue to describe the existing deployment, not the synthetic host.

M is the material preparation commit with sole parent B. Its approved title is
`feat: support a canonical portfolio application domain`. Delivery is direct
fast-forward, main-only, with native/direct/GitHub reconciliation. The local
feature stays at M. No PR, remote feature, tag or Release. Prepared M is allowed
without a chosen domain; it does not authorize an unconfirmed deployment.

Only after actual cloud acceptance does status S, sole parent M, update
[PROJECT_HANDOFF.md](../../../PROJECT_HANDOFF.md) and
[milestone history](../../history/milestone_history.md) with actual hostname, deployed
M, configuration changes and observations, followed by the second main-only push.
S title: `docs: record Phase 6G-G18K domain cutover status`. Do not deploy docs-only
S or record later cloud observations as pre-M evidence. Subsequent factual results
are linked through those two status files. A source defect after M requires
preserved failure/safe state and a newly approved minimal correction, never
amend/force-push or invented two-commit history. With no confirmed domain, S and
complete G18K cloud closure remain pending.

Cloud acceptance must separately confirm certificate/root/JS/CSS/protected marker,
anonymous same-origin bootstrap, both existing users' normal Sign in and original
PG owners without duplicate bindings, session/rotation/logout/reload-anonymous,
old-host/wrong-origin/encoded-path refusal, all fixed research barriers, actual
deployment SHA and Auto Deploy/Blueprint Auto Sync remaining off. Its proposed
new budget is at most six explicit auth flows, only existing A/B, zero new users,
zero new mail and zero source/model calls; it requires the cloud confirmation
above and does not reset G18J's 15 historical flows. No forced 17-minute cold
start, report generation, Steam Send, download or recovery test belongs here.

The author's successor order is necessary CI/check-passing automatic deployment,
minimal durable cost control, controlled report generation only after an explicit
budget, then public registration and compliant mail/recovery/deletion capability.
G18L alone authorizes this first step and records its actual deployment switch.
The other capabilities remain unapproved. Blueprint Auto Sync, PR previews, public
signup and research remain closed; domain purchase is not a scheduled prerequisite.

Delivery was authorized, but no executable tag or Release contract was part of this slice.
