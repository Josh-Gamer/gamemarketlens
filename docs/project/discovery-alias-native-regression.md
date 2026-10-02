# Discovery alias fallback and native permission regression

Role: implementation evidence and scoped correction for approved items24/26.
Observed: October2,2026. Starting pushed main:
07c300cd7e217334dfe33894b0df7f98c8d13025.
Delivery, complete CI and production adoption receipts belong to the handoff.
This is not a new item27.

## Why the previous checks missed it

The SC7 recovery migration reconstructed discovery permission SQL from a
pre-native predecessor. Its recovery tests proved the new quarantine exemption
but did not exercise later native Steam permission or provider-independent
admission against that resulting function. A strict catalog hash faithfully
accepted the reviewed function; it did not prove its behavior was correct.

The user's Undertale diagnostic a042fb07-5d9d-40b3-9be3-1ad9eb92776a began
identity_prepare at16:14:29.371549Z. The filtered existing Render log shows
internal_contract at16:14:29.786827Z in the Steam identity transport's durable
permission command, then HTTP503 at16:14:29.787405Z. No supplier HTTP dispatch
appears before that permission failure. This is an application regression,
not evidence that Undertale is absent from Steam or requires an age check.

A separate frontend mistake reused search-pending state during selection
verification, causing the misleading searching/previous-results panel.

## Scoped audit and correction

Comparing SC7's discovery function with the adopted native predecessor found
four lost native changes: the shared trial-row lock, provider-specific allowance
locking without an upfront IGDB requirement, the steam:store provider mapping,
and its exact1048576-byte permission. SC8 restores those native semantics while
retaining SC7's exact append-only recovery-receipt exemption. Old migrations and
catalog hashes remain immutable. Recovery's typed projection also gains the
already-supported Steam stage and the new alias stage.

SC7's other reconstructed configuration function is configure_private_research;
the native configure_research_trial is a different function and was not replaced.
The primary Wikidata1.5MiB bound remains. The SC7→SC8 catalog comparison changes
only six function bodies: discovery permission, recovery inspection, three
password-adoption compatibility markers, and the security marker. Existing
tables, indexes, constraints and ACLs are unchanged. The rehearsal snapshots
all existing rows before/after migration and requires exact equality.

This scoped audit found no additional account, report, membership or image-catalog
changes. It is not a claim that the entire application is bug-free.

## Bounded source-derived alias lookup

Under private SC8 only, an empty successful Wikidata query can use one unambiguous
IGDB main-game canonical Latin name for one extra English Wikidata lookup. Failed,
partial, ambiguous, parent/version, same-name and overlong cases do not trigger it.
The original input and interface-language enrichment remain. A source-derived
name is only a discovery aid: cross-source merging requires exact independent
identifiers and preserves conflicts; title/year similarity cannot establish this
fallback's link. Search still makes no model call.

The existing operation, owner permissions, byte/request counters and aggregate
deadline remain. The alias response cap is131072 bytes; existing enrichment uses
its exact1572864-byte cap. No retry loop or arbitrary query expansion is added.
A late optional alias/enrichment returns optional_timeout before permission/HTTP
dispatch, preserving other results without creating a failed durable operation.
A real dispatched failure or unknown cleanup retains the existing failure policy.
Recovery inspection handles13 finite stages; duplicate, wrong-cap and unknown
requests remain rejected.

The successor is r8da0037 / gml-security-v8-discovery-alias. Its frozen reviewed
catalog SHA256 is
80f3889b4ed616c05e46c5c1f347d9458ac9bb2ba903e38df084ab177357a183.
Runtime enables alias lookup only after exact SC8 admission. Existing SC7 startup
remains supported. No production SQL or credential window was used during the
implementation checkpoint; the later explicit adoption is recorded below.

## Undertale interaction corrections

Item26 now separates searching from verifying: selecting a result keeps completed
provider statuses, announces verification, disables conflicting actions and offers
Cancel game verification. Cancellation retains results and returns keyboard focus;
successful selection focuses preparation.

Item24 recognizes an input whose AppID equals the selected verified Steam binding.
It reports Already linked without another source request. Other IDs still require
record inspection and explicit relationship confirmation; existing IDs cannot be
overridden. This shortcut does not replace the restored server permission.

The optional extension workflow remains collapsed as Need help reading the Steam
page? before collection, with automatic-reading guidance. An actual store access
decision offers the extension steps. Once Store is acquired the redundant
supplement entry is hidden. No game-title/age assumption decides visibility,
and no speculative page request is added merely to decide which controls to show.

## Verification and failure history

- Focused alias, cancellation, exact-ID, timeout, recovery, provider failure,
  transport and migration graph regressions passed after the scoped corrections.
  The97-case backend run initially had two stale sequential migration assertions;
  the corrected owning files passed9/9. A missing literal type in one new test
  failed focused mypy, then six-file strict mypy passed.34 changed Python files
  passed Ruff and formatting.
- Frontend selection, manual binding, supplement and workspace cases passed.
  The first47-case run exposed an invalid synthetic main-game fixture carrying a
  parent; the corrected selection file passed22/22. TypeScript passed.
- Restricted PostgreSQL rehearsal ran under the guarded offline child with no
  real supplier/model calls. Initial full rehearsal found three missing SC8
  startup-profile memberships; after correction, all application/auth/preauth/
  password/operator profiles passed.13 finite permits, independent Steam/Wikidata
  with no IGDB allowance, private-only alias admission, strict catalog tamper
  rejection, optional timeout then next search, recovery replay, retained usage
  and byte-identical pre-migration rows passed.
- An initial catalog-only draft incorrectly retained the SC7 pre-native base.
  That catalog was discarded as authority; the native-base reviewed fingerprint
  above and subsequent full restricted rehearsal are the accepted local results.
- Synthetic IAB on loopback64417 used the actual components and guards with
  injected IO. Selection did not search again; cancellation and preparation focus
  worked; repeated391540 verification emitted no request. English/Simplified/
  Traditional each passed320/390/640 CSS-pixel overflow checks. Disclosure and
  button keyboard interaction passed. The final fresh tab had no console errors.
  An earlier fixture language mismatch and hot-reload duplicate-root warning were
  fixed/isolated before that fresh-tab acceptance; neither was a production error.
- Final native PNG640x900 passed signature/IHDR/chunk inventory and SHA256:
  17ed5d389bd9a6cad3b0ada97b14ddbf184b49f16021cf2bab636395a07b612f.
  Viewport overrides were reset. No global scaling/navigation/dialog changes
  trigger mandatory real200%; actual Chrome200% was not independently verified.
- Complete backend/Linux-win32 typing/CLI/frontend/build gates are CI-owned and
  were not duplicated locally. Native Save As/PDF, installed extension Send,
  production migration and real-account acceptance were not rerun here.
  No reports were generated or deleted.

Future discovery-permission migrations must be reviewed against the latest adopted
native and recovery semantics together. The restricted13-stage behavioral replay
and the no-IGDB native case are the regression evidence; catalog equality alone
cannot replace them. Wide-image acceptance (item25) and translation (item14)
remain separate open work.

## October2 production adoption

The author opened a fresh30-minute migration window at17:47:11.969724Z and
explicitly authorized the short service suspension. The exact reviewed helper
was first rehearsed under the equivalent restricted migration principal:
post-DDL rejection rolled back to SC7 with all old rows identical; the successful
transaction preserved usage and recovery receipts; a simulated lost local
acknowledgement was resolved by independent readback, and replay was denied.
The production helper contains no recovery-release or quota-reset operation.

Production predecessor review passed at17:49:54.474882Z with exact SC7 catalog.
Render confirmed Suspended before the single migration command. The transaction
committed at17:51:44.962716Z; an independent connection read back r8da0037/SC8 at
17:52:44.822776Z with the exact frozen fingerprint above. Durable saved-artwork
and preparation-artwork catalogs also passed admission. This function-only
migration issued no account, report, membership, quota or recovery-receipt DML;
full private rows and raw provider bodies were not inspected in production.
The helper closed and released its credential at17:53:31.460183Z.
Service resumption and real-account acceptance are recorded in the handoff.

For clarity, the two database regressions are (1) missing native Steam request
admission and (2) lost provider-independent allowance/shared-lock behavior.
Selection displaying Searching is a separate frontend state error. Contextual
plugin help is the associated item24 interaction refinement. None was dropped
or replaced by that categorization; all remain within items24/26, not27.

## October2 real-account follow-through

After final deployment32857d8 reached Live (dep-davv2ahpmdkc73afmjlg,1m59s),
account A completed the following hosted checks without generating/deleting a
report. Saved inventory stayed3/5.

- Undertale search returned the exact Wiki/IGDB match. Selection retained completed
  provider statuses and announced verification; it did not display Searching.
  Re-entering the already-bound391540 store URL returned Already linked.
  Extension instructions stayed collapsed beneath automatic-reading guidance.
- A separate Steam-native identity request, without an existing selection, really
  exercised the restored server permit. It verified Undertale391540 at
  18:29:15.753318Z and prepared Steam Store/Reviews/ITAD. Missing IGDB/Wikidata and
  unverified OpenCritic remained explicit. This is independent of the UI shortcut.
- Spaced Simplified33 号远征队, unspaced33号远征队, English with trailing spaces,
  and Traditional33號遠征隊 all returned WikidataQ126462072 and IGDB305152.
  Spaced Simplified, English and Traditional selections prepared all six source
  associations, including Wikidata/OpenCritic. Repeated search completed normally.
  Source display language can differ; matching relies on exact native IDs.
- Successful selection focused the preparation title. Expedition33 artwork was
  nonblack but remained a264x352 cover in the456x256.5 frame. Item25's wide-image
  exit therefore remains open.

The duplicate-link native1920x799 PNG passed signature/IHDR/chunk inventory,
disk SHA256 and visual inspection:
b48806d137b88b733c5bc7a1c5f36c962cc5ff2eef013bdec033c7a96e1beee8.
The ordinary browser capture was JPEG and was correctly renamed before recording;
one initial3s CDP capture timed out, then its bounded follow-up succeeded.
Two later15s CDP captures of the separate native preparation timed out. Its
visible DOM success is retained; no second PNG proof is claimed. A rapid automated
fill/click initially left the input-changed state; the separately submitted
stable form completed, without a reported service fault. Neither observation was
silently relabelled as a successful first attempt.

This closes the reported item24/26 interaction and cross-language association
cases within the tested games and private account. Full report generation,
installed extension Send, PDF, all supplier failure modes and whole-application
correctness are not newly accepted by these checks. Earlier restricted-PG
provider-independence/shared-lock and recovery preservation evidence remains the
behavioral proof for those database rules.
