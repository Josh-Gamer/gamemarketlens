# Saved-image configuration read concurrency

Role: implementation and bounded verification record for backlog items12/21.
Observation: October5,2026. The author placed this repair after the two completed
entry corrections and before item29. [Handoff](../../PROJECT_HANDOFF.md) owns
delivery status; [runtime baseline](runtime-baseline.md) owns actual adoption.

## Observed defect and correction

Request0847c6a7-269f-4d3a-b023-549ba599fa92 returned503 at07:04:55Z during
configuration/database/lock_unavailable, before image acquisition. An isolated
SC11 protected-HTTP reproducer returned200 without an owner membership lock,
503 while that row was held, and200 after release. Replacing only the candidate
function made the same cached-image request return200 under that held lock.
This identifies the reproduced contention path; the original October4 missing
image's first acquisition cause remains unknown.

The predecessor private_report_visual function took an owner-wide write lock
before checking whether the immutable report image configuration already
existed. Concurrent reading of unrelated reports belonging to one account could
therefore wait on a write lock that the read did not need.

The successor first reads an existing configuration without that owner lock.
Owner/session/password eligibility, exact report digest and IGDB game ID,
closure and independent cache/delivery checks remain. A missing configuration
still serializes creation, rechecks eligibility after waiting, and checks for
an intervening creation before adopting a finite grant. No old grant or consumed
claim is renewed. Closed or expired custody does not gain new image permission,
and a previously missing image is not guaranteed to become recoverable.

## Schema and security compatibility

r6vc0042 succeeds r12lv0041 and adopts gml-security-v12-visual-read (SC12).
Its exact PostgreSQL18.6 catalog fingerprint is
6a5cfadea7d7ffbde1c09c4821f2c0c50b08055207d666b206832f3c31fba5de.
Only five function bodies change: private_report_visual, the security marker
and three password-adoption marker checks. Tables, ACLs, function signatures,
existing accounts/reports/translations/memberships, costs, grants and claims
remain unchanged. Older migrations and their frozen fingerprints are untouched.
Application, password, operator, account-disablement, test-account and discovery
consumers explicitly admit the exact successor; SC11 remains supported for
deploy-before-adoption. Unknown and mixed catalogs fail closed.

No public signup, source permission, model call, limit, UI geometry or PDF
layout change. Runtime deployment alone does not apply this database migration.
Production adoption and hosted acceptance are recorded below; the completed
migration and exact readback are separate from the code deployment.

## Verification

- Focused Windows regressions cover166 distinct cases across15 files. The
  original75-case migration/new-catalog run had73 passes/two graph failures;
  correcting the omitted predecessor assertions made all9 cases in those two
  files pass. The other91 application/database/native-image/password cases
  passed independently. No assertion, timeout or worker was weakened.
- Strict focused mypy passes25 changed source/test files. Ruff format/check
  passes28 changed Python files; two final graph edits are checked separately.
  Complete backend/platform typing/offline CLI remain actual material CI gates.
- The repository-owned tools.verification.visual_read_pg verifier runs with
  offline provider/model guards against a labelled task PostgreSQL18.6 cluster
  and restricted migration/application/password/operator principals.
  At SC11 it saves three synthetic reports, acquires finite fake images and
  exercises both owners' Web/PDF, cross-owner denial, durable cache reuse,
  revocation, closed-grant denial and precise expired-byte cleanup.
- With those populated rows and consumed grants present, a transactional
  upgrade rollback restores the exact predecessor functions and revision.
  The committed upgrade preserves every existing row and changes exactly five
  functions. SC11 and SC12 consumers both pass independent catalog admission.
- Under a held owner-membership write lock, the existing cached image returns200;
  foreign/revoked requests return404. Configuration, claims and cache bytes
  remain identical, with no extra acquisition. Native QID/IGDB boundaries,
  image-free Steam PDF and immutable JSON/Markdown pass. The verifier exited0
  on October5 at approximately08:15Z. Six mock model calls; zero real provider
  or model calls and no production SQL.

No frontend/native200% or new PDF-layout acceptance is triggered by this
database-only behavior. Actual production image delivery is recorded below.

## October5 production adoption and hosted acceptance

Material f3141d66c25bc7bcd77120bc4964f16c14aecd9a passed complete
CI37283326858/job111676275371:11313 backend cases/two existing skips,
806-file Linux/win32 typing,1040-file Ruff and two guarded offline CLI paths.
Unchanged frontend/extension suites were scope-skipped. Render
dep-db1lvttg1s2s739psej0 deployed that exact material, Live08:31:07Z.
Status-only7e62bbe7e97a7ed81b8d6c3ac59f062b69da7279 passed CI37284624402.

The exact external helper SHA
2dfa98f81eddff45a4fe0fcdb238fcf00e6901bf49ba94649eb90cb4290a2eb1
was rehearsed against populated restricted PostgreSQL18.6 before credentials.
The rehearsal verifies quiescence enforcement, transaction rollback, replay
denial, independent catalog/data readback and removal of temporary inspection
policies, followed by held-lock protected-image200/foreign and revoked404.
The finite production digest scope is the15 prior language-adoption tables
plus saved_report_visual_admissions and prepared_identity_visual_claims.
Translation revisions already live in the existing attempt/artifact tables.

A fresh migration-only credential process started08:38:37Z; its credential
window was30 minutes. Read-only preflight08:40:13.594139Z verified r12lv0041/SC11.
Render visibly reported Suspended before the one migration command.
The transaction returned committed08:43:09.763570Z. A fresh independent
connection read back r6vc0042/SC12 at08:44:55.881724Z, with the exact catalog
fingerprint above, all17 table digests matching, precisely five function-body
changes and no added functions or retained inspection policies. Registration,
qualifications, reports, translations, usage, recovery, grants and cache stayed
unchanged. Only server-side digests were compared; private rows and credentials
were not printed or stored in Git.

Credentials closed08:45:42.076357Z; both exact Python wrapper/child processes
were subsequently absent. Resumed Render dep-db1m7q60tbcc73bh5m00, source7e62bbe,
started successfully08:47:51.590213Z and reported Live08:47:56Z.
The expected original account A completed ordinary Chrome saved-credential login.
Library remained six saved reports, with five rows loaded: four image responses
returned200/image-jpeg and decoded264x352, while the previously missing
report9e71ed4b983d image returned404. No503 occurred among these five responses.
Reopening existing Denshattack Deluxe reportd67bb2dae711 returned200 for the
saved report, translation state and presentation; the cover decoded264x352
and the existing English report remained readable.

Hosted acceptance observes ordinary existing-image reads after real adoption;
it does not inject a production lock. Deterministic held-lock behavior is proved
by the restricted synthetic HTTP/PG cases. No report, translation, live source
collection, image-grant refill or provider/model call was initiated for this
adoption. The old missing-image cause and expired-claim limitations remain.
JPEG screenshots of resumed Render and the loaded saved-report cover are held
in the scoped external migration receipt directory; these are UI observation
evidence, not native-PNG or new layout/200% acceptance.

## Retained failures and limits

An initial external probe could not import tools because its module path was
missing; a corrected invocation then exposed an incomplete Wikidata fixture.
The accepted probe used the existing explicit synthetic Q7889 fixture.
Initial catalog-only upgrade/rollback passed. The first full successor run
then failed BFF database admission because several SC11-only schema branches
had not admitted SC12. Those branches were corrected before the successful
populated SC11-to-SC12 run. Migration graph tests initially replaced the old
head assertion without retaining its predecessor step; both now assert all42
nodes, unchanged ancestry and predecessor hashes. One focused command used
backend-relative Git pathspecs from backend and selected only four explicit
files; the corrected inventory ran all11 changed test files separately.
Literal insertion guards rejected ambiguous retained-old spans before writes.
No failed result is relabelled as passed.

The repair does not extend image deadlines, refill expired claims, diagnose
the missing October4 response retrospectively or authorize new live reports.
Production migration requires a fresh scoped credential process; old credentials
are not retained or reused. No credentials or private image contents are in Git.

## Documentation review

Affected evidence/navigation: this record, backlog, docs index, handoff/ledger.
Reviewed unchanged public overview, architecture, positioning, workflow, sample
classification and AGENTS: no newly public feature, supplier permission or
presentation behavior. The runtime baseline now records the separately verified
SC12 adoption while preserving the earlier SC11 receipt as history.
