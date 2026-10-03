# Phase 6G-G14.1A.6.4.13 — Wikidata P9043 Qualifier Projection and Pair-Relative Parent-Context Correction

## 1. Status and scope

Current narrow amendment (October3,2026): the
[qualified IGDB-pair correction](../../project/report-language-translations.md#concentrated-qualified-igdb-pair-correction--october3)
supersedes only section5's blanket multiple-numeric-ID ambiguity for a complete
statement-local numeric-ID/URL map whose selected main-game pair is independently
verified. It retains all alternative IDs and records, rejects incomplete mappings,
and preserves one-to-many QID, version, type and parent constraints. Its native
Wikidata path uses the existing bounded exact-ID read, not a larger budget.
The original slice's dated evidence and other constraints below remain unchanged.

This explicitly user-approved backend runtime correction starts from clean
pushed `main` `f7cb5578033dc619c1ade06a963dc196c7aec03f`, tree
`5c58cb316124951cf82b594a2f1a3f72306b7fe6`, sole parent
`62919cabfc0fb34d3305fff2834c0ab99584e520`. Local `main`, tracking,
fresh-fetch, and native direct-remote authority agreed at that commit before the
local-only feature branch was created.

The slice changes exactly two coupled backend behaviors:

1. the existing strict Wikidata profile projector obtains numeric IGDB game IDs
   from P9043 qualifiers attached to ranked P5794 statements rather than treating
   the P5794 slug as a numeric ID; and
2. an exact reverse IGDB-ID edge may override only an IGDB `parent_game`
   presence veto for that same pair.

No request, endpoint, call budget, retry, provider, public schema, operation,
health capability, title matcher, report schema, persistence, frontend, or
WebExtension boundary changes. Inventory remains exactly 30 FastAPI method/path
operations and 30 health capabilities.

## 2. Diagnostic basis

The separately approved repository-write-free post-G14.1A.6.4.12 acceptance
completed one frozen aggregate search, exactly six provider/token-lifecycle
calls, and zero retry. Both providers completed with five bounded records, and
the target Wikidata entity projected its label, 2023 year, and video-game class.
The target IGDB record projected as a 2023 remake with `parent_game` present, but
the Wikidata record exposed zero projected numeric IGDB IDs and the pair remained
unmatched.

A subsequent separately approved read-only relationship diagnosis used temporary
minimum non-redaction only for public identity and relationship fields. It found:

- the public Wikidata record carries a P5794 slug with a P9043 numeric qualifier
  equal to the target IGDB record ID;
- the public Wikidata record separately relates the remake to its original work;
- the runtime read the P5794 main value but filtered it as though it were the
  numeric ID, so it discarded the actual P9043 qualifier; and
- the matcher independently treated any `parent_game` presence as proof that the
  IGDB member and every Wikidata candidate were distinct, including an otherwise
  exact reverse-ID pair.

No provider response, raw claim value, credential, token, private exception,
machine-specific path, or diagnostic artifact enters the repository. Checked-in
regressions use synthetic values only.

## 3. Upstream identifier contract

Wikidata defines P5794 as the URL-safe Internet Game Database game identifier and
P9043 as the numeric Internet Game Database game identifier. P9043 is used as a
qualifier on P5794. IGDB separately documents `parent_game` as a reference to a
related main game or bundle and exposes remake as its own game type.

Primary references:

- [Wikidata P5794 — Internet Game Database game ID](https://www.wikidata.org/wiki/Property:P5794)
- [Wikidata P9043 — Internet Game Database numeric game ID](https://www.wikidata.org/wiki/Property:P9043)
- [IGDB API game fields and game types](https://api-docs.igdb.com/#game)

This slice does not ingest a new Wikidata claim property, query a second entity,
or infer remake identity from titles or relationship prose. It interprets only
the already received P9043 qualifier within the existing P5794 claim envelope.

## 4. Strict P9043 projection

The shared exact-QID projector continues to rank and bound P5794 statements using
the existing preferred-over-normal rule and twelve-value projected cap. Each
selected P5794 main value must remain a valid bounded external-ID string, but the
slug is not published as `igdb_game_ids`.

Only a qualifier under exact key P9043 is interpreted. Every received P9043 snak
is validated before rank selection and must retain the closed snak member set,
exact `property=P9043`, exact `datatype=external-id`, `type=string`, and a positive
one-to-six-digit decimal value. Unknown members, wrong property/datatype/value
shape, zero, leading sign, non-decimal text, unsafe text, and receive-bound drift
fail atomically at the existing `igdb_external_identifier_claims` stage.

`somevalue` and `novalue` P9043 qualifiers remain non-identifying and are omitted
with typed limitations. Selected numeric values are stable-deduplicated and
bounded to twelve; overflow publishes the existing privacy-safe projected-bound
limitation against P9043. Other qualifiers and references remain structurally
validated but uninterpreted and retain the existing limitation behavior. Raw
P5794/P9043 structures and values are not retained.

The public `igdb_game_ids` field and its schema do not change: it continues to
contain only bounded positive decimal strings, now from the correct upstream
numeric-identifier location.

## 5. Pair-relative parent context

The deterministic matcher retains its existing identifier ambiguity checks,
non-game conflict, one-to-one requirement, and exact identifier reason codes.
For one unique reverse edge where the Wikidata numeric IGDB ID exactly equals the
current IGDB provider record ID, `parent_game` no longer proves that those two
members are distinct. The pair may form the existing `strong_match` and retains
the existing parent relationship note or edge to a third provider record.

The exception is deliberately narrow:

- `version_title` and `version_parent` remain hard distinct-work vetoes even when
  an exact reverse IGDB ID exists;
- `parent_game` remains a hard veto for title-only and title-plus-year edges;
- an exact Wikidata-QID edge alone does not receive this exception;
- multiple or one-to-many numeric-ID edges retain their existing ambiguity
  behavior; and
- no title, year, class, remake, transliteration, fuzzy, or model signal can
  manufacture this exception.

## 6. Product, privacy, and gate effect

The correction allows already requested and already bounded provider data to
express one exact cross-provider identity edge without erasing the IGDB record's
relationship to its parent work. Provider records remain non-destructive and
volatile. No raw response, qualifier object, relationship payload, credential,
token, public warning, log, evidence item, report field, history record, or
persistence object is added.

Offline implementation does not predetermine the live gate. G14.1A remains
**Valid Fail** until a separately approved post-delivery one-search acceptance
reaches a terminal result on final pushed `main`. Profile/Identity Gate 1 and
Overall Gate 1 remain not accepted; G14.1B remains blocked, not eligible, and not
started.

## 7. Offline regression contract

Synthetic coverage proves:

- a P5794 slug with a valid P9043 qualifier projects the numeric ID and does not
  publish the slug or qualifier metadata;
- an unqualified P5794 slug produces no numeric IGDB ID;
- malformed P9043 member, property, datatype, datavalue, or identifier shapes
  fail at the fixed identifier stage without leaking hostile values;
- P9043 values are stable-deduplicated and bounded with a typed limitation;
- match enrichment consumes the corrected numeric projection;
- an exact reverse ID plus `parent_game` forms the existing strong match and
  retains the unseen-related-record note;
- title/year without an exact ID remains blocked by `parent_game`; and
- exact reverse ID does not override `version_parent`.

The expanded source/identity/aggregate/report owner-family suite passes 649/649
tests. Ruff format and lint pass over 208 files; strict mypy passes over 200
source and test files; and clean plus exact seven-variable-hostile full pytest
each pass 2,315/2,315. The exact operation/capability inventory gate passes 2/2
and retains 30/30. The hostile run triggers neither the network nor OpenAI
construction guard.
Frontend, WebExtension, browser/real-Chrome, native-download, Steam, model, and
live-provider gates are omitted—not passed—because their contracts do not change
and no live-provider permission is part of this implementation slice.

## 8. Documentation review

`AGENTS.md`, this handoff, `README.md`, architecture, sample report, positioning,
and demo walkthrough are reviewed. Architecture changes because current
identifier and pair-relative matching ownership changes. This subject contract,
the handoff, and milestone history record the slice. README, sample report,
positioning, and walkthrough require no change because user workflows, public
schema, report presentation, operation inventory, and demo steps remain fixed.

## 9. Delivery

Delivery uses the default direct fast-forward path: local feature branch,
verified material commit, fresh moved-main guard, fast-forward of local `main`,
push of `main`, compact pushed-status correction, and second push. No pull
request, remote feature branch, merge commit, force push, tag, GitHub Release,
asset, or repository-metadata action is part of the slice.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.
