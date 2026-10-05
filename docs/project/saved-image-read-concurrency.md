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
Production SC12 migration, independent catalog readback and hosted acceptance
remain required before this repair is called live.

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
database-only behavior. Actual production image delivery is a separate gate.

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
presentation behavior. Runtime baseline remains at its separately adopted SC11
until a real SC12 transaction and independent readback have succeeded.
