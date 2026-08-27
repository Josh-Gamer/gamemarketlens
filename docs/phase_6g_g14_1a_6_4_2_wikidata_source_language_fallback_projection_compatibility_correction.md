# Phase 6G-G14.1A.6.4.2 — Wikidata `source-language` Fallback Projection Compatibility Correction

## 1. Classification, approval, and authority

Phase 6G-G14.1A.6.4.2 is an explicitly user-approved bounded runtime contract
correction. The user approved this exact slice with `批准上述 6.4.2`. That
approval activates the repository's direct fast-forward delivery envelope for
this slice. It does not authorize another live provider request, private raw
payload retention, a report or model call, a tag, or a GitHub Release.

The slice starts from clean GitHub pushed `main`
`cc7dabdbce62145f6254a94c415daf1100cbd887` (`docs: record Phase
6G-G14.1A.6.4 push status`), tree
`fc504aa36e8033256cc860b6aa920baeeac75a72`, with sole parent
`f02f8785ef3a794136f1f9c1bb41352f91a1c6ab`. Native fresh fetch,
`FETCH_HEAD`, local `main`, `origin/main`, direct remote `main`, and GitHub
read-back agreed before implementation with ahead/behind `0/0` and a clean
worktree. No transport recovery was required.

## 2. Triggering live observation and evidence boundary

The separately approved, repository-write-free Phase 6G-G14.1A.6.4.1 live
execution searched exactly `Resident Evil 4` with `platform=PC`,
`release_or_edition=2023 remake`, and `language=zh-Hans`. Its one aggregate
request used exactly six successful provider calls: Wikidata search and one
match-enrichment request, plus IGDB token, validation, games, and revoke. There
were no retries, repair calls, reports, OpenAI calls, Steam calls, or
WebExtension calls.

The user confirmed fresh targets `I1` and `W2`. IGDB I1 projected the 2023
remake, while Wikidata W2 and every other returned Wikidata record remained
`discovery_only` with null year and entity class. The Wikidata enrichment HTTP
response was successful but the service emitted `identity_partial`; I1 and W2
therefore formed no safe group and the live terminal remained **Valid Fail**.

The frozen live protocol discarded raw provider payloads in the same process.
This repository does not reconstruct, retain, or claim access to that private
payload. The precise presence of one offending field in that response is
therefore not independently proven. The correction below is supported by the
combination of the sanitized live symptom, the public Wikibase response
builder contract, current repository code, and an offline minimal
reproduction.

## 3. Root cause and corrected ownership

Wikibase language fallback may add `source-language` to serialized labels or
descriptions when the returned value was converted or derived from another
language. The existing term projector allowed only `language`, `value`, and
optional `for-language`. It rejected a valid `source-language` member before
the exact-QID projector reached P31, P577, or P5794.

Aggregate match enrichment deliberately reuses that exact-QID projector. A
term rejection therefore omitted the whole affected entity, incremented the
privacy-safe omission count, retained the discovery candidate, and surfaced
only `identity_partial`. The public null year and entity class meant
“enrichment was not safely projected,” not “Wikidata proved that these values
do not exist.”

The high-confidence compatibility diagnosis was reproduced offline:

- an otherwise identical `zh-Hans` fallback term projected successfully
  without `source-language`;
- adding a syntactically valid `source-language=zh` caused the pre-correction
  projector to reject the entity; and
- no provider request or raw live payload was required for that reproduction.

## 4. Minimal correction contract

The shared exact-QID term projector now recognizes exactly one additional
optional key: `source-language`. Its value passes through the same bounded
MediaWiki-language-code validator used for the term key, `language`, and
`for-language`. The metadata is validated and discarded; it does not become a
new public field, title, alias, fact, claim, source locator, or match signal.

All other strict behavior remains unchanged:

- unknown term keys, including `source`, still reject the entity;
- invalid `source-language` values still reject the entity;
- term language-count, text, byte, HTML, entity, claim, statement, datatype,
  rank, qualifier, reference, QID, URL, and property bounds remain unchanged;
- P31 Q7889 remains the only authority for entity class `video game`;
- P577 remains the only authority for the bounded first-release year;
- P5794 remains the only Wikidata authority for an IGDB game identifier; and
- no value is inferred from a title, description, search hint, or requested
  edition.

The correction changes no transport parameter, timeout, response cap, call
count, retry behavior, provider, endpoint, public schema, operation inventory,
health capability, frontend contract, or WebExtension contract. Inventory
remains exactly 30 FastAPI method/path operations and 30 health capabilities.

## 5. Deterministic acceptance

Offline acceptance proves:

- exact-QID projection accepts valid `for-language` plus `source-language`
  metadata on a `zh-Hans` fallback label;
- valid `source-language` without `for-language` is also accepted on a
  fallback description;
- the accepted entity still publishes structured P577 and P5794 values;
- aggregate matching accepts the same metadata and projects the 2023 year,
  `video game` class, game-likeness, titles, and IGDB ID;
- an invalid source-language code fails closed and aggregate matching retains
  the discovery candidate with `identity_partial`; and
- an unknown `source` member remains rejected.

No fixture weakens the existing malformed-response, fail-soft, safe-edge, or
provider-specific schema assertions. No test is skipped, retried, or relaxed.

## 6. Verification result

All implementation verification was offline:

- focused Ruff, strict mypy, and 62 source/identity projection tests passed;
- repository-wide Ruff formatting and lint passed across 208 backend files;
- strict mypy passed across 200 backend source and test files;
- full pytest passed 2,240/2,240, exactly five tests above the predecessor
  baseline;
- frontend typecheck, 53-file / 871-test canonical Vitest, and the 639-module
  production build passed with the existing chunk-size advisory; and
- WebExtension typecheck, 12-file / 69-test Vitest, production build, and
  acceptance build passed.

Two initial isolated test collection commands imported the exact-profile test
module before the identity package had established its existing import order
and therefore produced a circular-import collection error before any test ran.
They are excluded diagnostic invocations, not passed gates. The focused runs
with the repository's established import order and the canonical full 2,240
test run both completed successfully. No production or test change was made to
hide that pre-existing isolated-import characteristic.

Browser, real-Chrome 200%, screenshot, native-download, and live-provider/model
gates are **OMITTED — NOT PASSED**. This implementation slice made zero IGDB,
Twitch, Wikidata, Steam, OpenAI, or other live-provider calls.

## 7. Status and next live boundary

This correction closes the identified projector compatibility gap but does not
retroactively convert the 6.4.1 live execution into a Pass. A separately
explicitly approved post-correction live acceptance must prove that the actual
W2 response projects the expected P31/P577/P5794 data, that I1 and W2 form the
intended safe group, and that the combined runtime report becomes selectable.

Until that new live evidence exists, G14.1A remains **Valid Fail**, its
profile/identity Gate-1 portion and overall Gate 1 remain not accepted, and
G14.1B remains blocked, not eligible, and not started.

No pull request, remote feature branch, merge commit, force push, tag, GitHub
Release, asset, or repository-metadata action is part of this material change.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.
