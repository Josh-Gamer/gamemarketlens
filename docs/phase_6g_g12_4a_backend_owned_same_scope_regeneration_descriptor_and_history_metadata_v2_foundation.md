# Phase 6G-G12.4A — Backend-Owned Same-Scope Regeneration Descriptor and History Metadata v2 Foundation

## Classification and starting authority

Phase 6G-G12.4A is a `backend-only runtime foundation`, `offline-only`, and
`private history-contract evolution`. It gives each of the seven eligible
selected-game automatic-report families one strict backend-owned request-intent
descriptor, writes new successful history bundles with metadata v2 and lineage
v2, and keeps exact metadata-v1/lineage-v1 bundles readable without rewriting
them.

Implementation started from pushed `main`
`c20614309f006fc701495f3eaa8cd18467a9dcb7`, tree
`79dad45a1f4cbea3e03295626d83fd47d1c84b11`, with sole parent
`c572f316a38947c3fb2fdc773566ddad504400d4`. G12.1 remains authority for the
four-file bundle, v1 index/manifest/transaction protocol, reconciliation, and
global-latest-five retention. G12.2 remains authority for capture and the three
history operations. G12.3 remains authority for read-only React reopen, exact
stored downloads, and confirmed deletion.

The runtime inventory remains exactly 26 FastAPI method/path operations and 26
health capabilities. Public response models, automatic-report schemas, provider
requests, source acquisition, frontend code, WebExtension code, and the fixed v0.9
tag/Release authority do not change.

## Private descriptor contract

Every descriptor is a frozen strict Pydantic model with `extra="forbid"`,
`str_strip_whitespace=False`, `descriptor_version=1`, and an `operation`
discriminator. The exact operation/report-family pair is part of the descriptor,
so two report methods over the same selected identity remain different scopes.

| Eligible family | Frozen request intent |
| --- | --- |
| IGDB game profile | IGDB ID, selected title, research-object revision |
| Wikidata game profile | QID, selected title, selected match ID, aggregation revision, selection revision, canonical requested language |
| IGDB + Wikidata game profile | selected match ID/title, match classification, aggregation/selection revisions, exact Wikidata-then-IGDB member references, canonical requested language |
| IGDB + Steam Store profile | IGDB ID/title, Steam AppID/expected title, research-object revision |
| Browser-assisted IGDB + Steam Store profile | the same stable selected identity and Steam binding, under its distinct browser operation/family |
| IGDB + Steam player feedback | the same stable selected identity and Steam binding, under its distinct direct feedback operation/family |
| Browser-assisted IGDB + Steam player feedback | the same stable selected identity and Steam binding, under its distinct browser feedback operation/family |

The combined descriptor fixes member order and shape:

```text
member_source_references = (
  Wikidata(provider, record_id, provider_record_id, selected_record_title),
  IGDB(provider, record_id, provider_record_id, selected_record_title),
)
```

Full combined, IGDB-partial, and Wikidata-partial publications use the same
descriptor because the descriptor records the confirmed input scope, not the
provider outcome. Browser descriptors deliberately exclude capsule, pairing ID,
token, nonce, URL, HTML, handoff lifecycle, and age-gate outcome. Operation
metadata continues to describe the safe public result/outcome; the descriptor is
private request intent.

## Builder timing and side-effect boundary

Small side-effect-free builders consume only an already strictly validated request
or the already validated browser composite. Each FastAPI selected-report handler
builds the descriptor before source/provider acquisition. No builder reads
configuration, storage, credentials, browser state, provider state, or a raw
response, and no builder performs I/O.

The descriptor travels privately with the successful publication candidate. It is
persisted only after the ordinary report has succeeded, public relationships have
been validated, and the existing worst-case public response-size check has passed.
Provider/source/model failure, validation failure, cancellation, oversize failure,
or disabled history therefore persists no descriptor. Capture adds no public field
and does not change the worst-case public envelope calculation.

## Exact metadata-v2 scope digest

New metadata v2 computes its lowercase SHA-256 digest from exactly:

```json
{"scope_version":2,"regeneration_descriptor":<descriptor JSON>}
```

Serialization uses `descriptor.model_dump(mode="json")`, UTF-8, `ensure_ascii=false`,
sorted keys, compact separators, and `allow_nan=false`. No public result field,
provider outcome, generated claim, saved timestamp, report ID, browser handoff
material, or filesystem value enters this digest.

Metadata v1 retains its original scope-v1 formula over report family, research
object, and operation metadata. G12.4A does not reinterpret, recalculate into v2,
upgrade, or rewrite a v1 bundle.

## Version dispatch and exact old-bundle compatibility

Result metadata and lineage now have explicit v1 and v2 models and discriminated
unions. Storage dispatches by `metadata_version`, then validates the exact matching
lineage version and canonical bytes. Unknown integer metadata or lineage versions
raise the typed unsupported-version error; missing, malformed, mixed, or otherwise
invalid versions fail strict validation.

New saves always write metadata v2 plus lineage v2. Existing v1 bundles keep:

- their exact `result-metadata.json`, `report.md`, `report.json`, manifest, and
  index bytes;
- list/read/download/delete/evict behavior;
- reconciliation and cleanup-pending behavior;
- read-only list and read semantics with no version upgrade or write.

The index, manifest, and transaction schemas remain version 1. A result bundle
still contains exactly four files. Global active ordering remains `saved_at DESC`,
then `report_id ASC`, across mixed v1/v2 records, with the same global latest-five
eviction policy.

## Same-scope lineage foundation

G12.4A does not add a regeneration operation. It hardens the existing private save
lineage path so a future authorized caller can create `rerun_same_scope` only when
the parent is active, fully valid metadata v2, uses a different report ID, and has
exactly equal operation, report family, descriptor, and descriptor-derived scope
hash. A lawful child inherits the parent's root report ID, increments generation
by one, and records the validated parent snapshot.

A v1 parent produces the dedicated safe error:

```text
Same-scope regeneration is unavailable for this history record.
```

The message contains no descriptor, identity, title, report ID, or path. A changed
v2 descriptor is rejected as a changed bounded research scope. A same report ID
across metadata versions is a conflict and never upgrades or rewrites the existing
bundle. Only a same-version exact v2 replay, including descriptor, artifacts,
metadata, and lineage request, remains a no-op.

## Private descriptor read

The storage/service boundary exposes the smallest private
`read_regeneration_descriptor(report_id)` method. It first performs the ordinary
full active-bundle read and all artifact/metadata/relationship validation. It then
returns the exact typed descriptor for metadata v2 or raises the same dedicated
safe unavailable error for metadata v1.

This method performs no write and has no FastAPI operation, capability, frontend
client, public response projection, or regeneration side effect.

## Public, API, and privacy invariants

G12.4A changes no current or historical public response key, history list/read/
delete projection, report JSON/Markdown schema, filename, download byte, warning,
status, HTTP route, health capability, response limit, or frontend validator. The
descriptor and scope hash remain private history metadata and are not returned by
the existing history API.

Descriptors retain bounded already validated request intent only. They contain no
credential, token, Cookie, account/session/payment state, `.env`, prompt, raw
provider body, raw review, browser capsule/HTML, pairing secret, internal path, or
stack. Plaintext local storage, no automatic TTL, no application-layer encryption,
best-effort deletion, and backup/cloud-sync limitations remain unchanged.

## Verification contract

Offline verification covers:

- all seven builders and exact operation/family discrimination;
- strict/frozen/extra-forbid models, canonical language, fixed combined member
  order, and browser ephemeral-field exclusion;
- independent canonical scope-v2 hash recomputation;
- all seven new v2 saves and all combined publication modes sharing one descriptor;
- exact independently serialized v1 list/read/download bytes with zero read write;
- mixed v1/v2 latest-five ordering, delete, eviction, reconciliation, and
  cleanup-pending behavior;
- v1-parent unavailable, changed-v2-scope rejection, cross-version ID conflict,
  exact-v2 replay, and unknown-version failures;
- unchanged public history projection, 26/26 inventory, public report schemas,
  response-size checks, and all selected-report failure/success paths;
- full clean and hostile-environment backend suites, Ruff, strict mypy, canonical
  offline CLI, frontend preservation gates, and unchanged WebExtension gates.

Browser, real-provider/live-source, and native Windows Save As acceptance are
intentionally omitted, not passed: this backend-only slice adds no browser-visible
behavior and has no permission for live acquisition.

## Non-goals and delivery

G12.4A adds no public regenerate/rerun/refine action, route, capability, request or
response field, frontend UI/client/validator, WebExtension change, provider/source/
model call, history download route, storage root, bundle file, retention change,
schema migration, v1 rewrite, Project Records integration, auth, deployment,
background job, multi-user behavior, PR, remote feature branch, merge commit,
force push, tag, Release, or repository metadata action.

Delivery uses the approved direct fast-forward envelope: one local-only material
branch/commit, fresh moved-main check, fast-forward local main, first push of main,
compact pushed-status correction limited to the two status ledgers, second push of
main, and final native/direct/GitHub reconciliation. Any user-facing same-scope
regeneration action remains separately gated.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.
