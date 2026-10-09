# Research search clarity

Status: October9 implementation and bounded offline browser evidence.
This record supersedes only the ordinary search form's advanced inputs and
its two short explanatory paragraphs. The existing Goal continues; entry
fairness, authentication and A–D responsibilities are not closed by this slice.

## Cause and decision

The author reported premature wrapping on Research. On the hosted page,
the game-name helper and alternate-name paragraph inherited the global78ch
paragraph cap: about610/693CSSpx inside a1212CSSpx container. The correction
removes that cap only from the search form's helper/disclosure paragraphs.
Natural wrapping, mobile width, fonts, report prose and the previously restored
Methodology introduction remain unchanged.

The author explicitly approved removing the Platform, Region and Release or
edition inputs after their actual use was traced. These optional fields were
IGDB candidate-ranking hints, not strict filters; region referred to release
metadata rather than price/currency selection. The current protected search
passes the optional request through the trial identity service and provider
resolver. Title matching, explicit candidate selection, provider-ID binding,
edition checks and source exclusions remain authoritative.

The form now asks only for the game name. English, Simplified and Traditional
Chinese guidance suggests the full game name or a known alias and retains the
requirement for a supported match and explicit selection. Unused hint-grid
styles and the obsolete disclosure label were removed. Optional backend/API
fields and validation remain compatible; the ordinary empty-hint request is
still title plus language, with no fabricated defaults.

## Verification

Changed owners: GameResearchWorkspace markup/scoped styles, two dictionaries,
two owning UI tests and the workflow guide. No backend, schema, dependencies,
provider scope, fees, source scheduling or model-slot configuration changes.
SC23 remains adopted; no migration or paid generation is required.

Before execution, the worktree-local Setup marker, Python executable and both
Node dependency trees existed. Node24.21.0 and package metadata were healthy;
the process preflight found only the two existing task Vite servers and no
Vitest invocation. Local focused command from frontend:

```text
npm run test -- --run src/GameMatchTechnicalPreviewWorkspace.test.tsx src/App.reportOnly.test.tsx src/gameIdentityMatches.test.ts src/JointReportWorkspace.test.tsx src/i18n/TraditionalChinese.test.ts
npm run typecheck
```

All64tests/five files passed once in43.24s; typecheck passed. Coverage includes
empty/invalid input, three UI languages and nine name/language combinations,
title-only request shape, explicit selection, joint-source guards and preserved
optional wire-field validation. No assertion, worker, isolation or timeout was
weakened. Full applicable suites/build are CI-owned, NOT RERUN locally.

Chrome used the existing private-access synthetic fixture with the actual
protected workspace components. The author separately confirmed100% and200%
in this test tab; in-page acceptance followed each confirmation. All three
languages passed at both settings. A separate nine-cell320/390/640CSSpx matrix
reported no page overflow or clipped/overlapping form controls. The viewport
override was reset, leaving the author's zoom unchanged.

Keyboard navigation goes from the name input to Search, Clear and the help
disclosure. Empty Enter performs no search. A synthetic name search focuses
results; selection performs identity verification before exposing Generate.
Cancellation ignores the late verification result. A later explicit selection
completes preparation; Clear focuses Search. No Generate action was executed.
Fixture calls were session/reports/search/prepare only. Console inspection was
empty.155observed reload resource requests used loopback/data origins; the
CDP buffer was truncated, so it is not a complete network-capture claim.
The fixture transport and offline tests independently provide the no-provider
boundary.

Native PNG signatures/IHDR/chunk bounds/SHA256 were checked before visual review.
Three100% screenshots and corrected200% card captures show complete text.
The first200% card captures used unscaled CDP coordinates and are superseded;
the correction uses the observed page zoom, with no image conversion or stitching.
The accepted Simplified200% PNG is1820x898/112575bytes, SHA256:
1433d289344a4156a9e7300fe7c8219de313a818e1f72f2d46da5d148d284244.
All artifacts remain in the external task directory, outside Git.

A CSS edit initially failed its short-fragment readback count because
".actions," also occurs in ".form > .actions,". Immediate full diff and unique
surrounding-context readback confirmed the intended bytes; no repeated write
or restoration occurred. A browser read-only probe used an unavailable
performance object; the supported CDP observation above replaced that probe.
Neither harness issue is recorded as product acceptance.

## Delivery scope

Fresh native fetch, FETCH_HEAD, local main/origin/main, direct remote and
GitHub connector agreed on03430ef3 before editing. Direct FF delivery uses
codex/research-search-clarity; actual material CI/deployment and the compact
status correction belong in PROJECT_HANDOFF and the milestone ledger.
No PR, tag or Release is implied.

The public entry, architecture, positioning, sample and walkthrough were
reviewed; only the affected workflow guide changes. Existing source limits,
saved-report/PDF behavior, account isolation, ordinary-account/data-exit/recovery
and Release duties remain. Unchanged PDF/native-download and backend/database
acceptance are not rerun or newly claimed.
