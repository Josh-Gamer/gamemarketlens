# Wikidata game-profile response bound

Role: narrow implementation contract and dated verification evidence.
Observation: October 1, 2026. Base: ea235b0eb642947db62b027b8e91e34859ef83d7.
The author approved completing the research backlog and asked whether the 512 KiB
ceiling should be relaxed after Genshin's source failed. This slice fixes that
bounded response incompatibility; production schema adoption is a separate final
operation requiring fresh migration credentials.

## Exact amendment

New exact-QID game-profile acquisition/projection accepts at most 1,572,864 bytes
(1.5 MiB), superseding only the primary 524,288-byte response ceiling in G11B and
G11B.1. The retained projection remains 32,000 bytes, the separate linked-label
response remains 262,144 bytes, and the existing request count, timeouts, exact
QID, field/type, game-identity and source-use checks remain. No extra search,
linked-reference fetch, AI identity guess, retry or model allowance is introduced.
Other providers retain their existing bounds.

Joint runs use the exact server-admitted source permit. An old SC4 source-ready
response has no new hint and retains a 524,288-byte permit. SC5 returns the fixed
1,572,864-byte value; the service accepts only these two integers and passes the
chosen value to both the HTTP boundary and durable permit. Client input cannot
choose it. A missing hint never silently retries a failed request. Existing
request/byte budgets and nonrefundable occupation remain authoritative.

The forward r4wb0033 migration starts only from the exact admitted r4ni0032/SC4
catalog. It alters one permit constraint and five function bodies: the source
command, security marker and three existing password-profile guards. Only
wikidata/entity may exceed the existing table-wide 1 MiB cap, and only at exactly
1,572,864. Other stream/key pairs cannot gain the larger permit. Existing roles,
ACLs, RLS, accounts, reports, membership, source/model allowances and old migration
bytes remain unchanged. There is no startup migration or direct downgrade.

SC5 is gml-security-v5-wikidata with frozen fingerprint
ee485d168d030c7610aab79d8d931bd1dc6fdf4b595147d6ed0c4ddf48b64460.
Application, password, operator, cost and session consumers retain independently
fixed predecessor fingerprints and explicitly recognize the successor.

## Live trigger, not complete new acceptance

After the author's ordinary A login, one native Wikidata Q65059474 selection
was verified at 15:12:51Z and generated/saved about 15:16Z. Library showed one of
five slots. IGDB evidence was complete, OpenCritic partial, Wikidata was rejected
as invalid upstream response, and unbound Steam/ITAD remained missing. This proves
a native canonical selection can save; IGDB was present, so it does not establish
an IGDB-independent live report. Native report artwork returned 404 and remains
a separate open issue. No report was deleted or regenerated to obtain this record.

A bounded diagnostic located the primary receive ceiling. One existing discovery
enrichment request at 15:22:14.995548Z returned 644,802 bytes; the existing
statement-context projector retained 15,548 bytes successfully. That diagnostic
used discovery props and is not an identical full-profile request. No raw response
body was retained/printed; no linked-label or model call was made by that probe.
The earlier diagnostic import cycle was corrected in its external helper before
HTTP. No production cap or schema change is established by this observation.

## Local verification and retained failures

- Isolated PostgreSQL 18.6 catalog migration preserved every pre-existing synthetic
  data row. A complete catalog comparison showed only the five function bodies
  and one constraint above; ownership/ACL/RLS and remaining entries were identical.
- Restricted application/auth/pre-auth, password receiver/checker and operator
  admission passed for both SC4 and SC5. Actual protected HTTP saved and reopened
  native reports, generated same-scope children, preserved parents, rejected
  cross-owner/replayed requests and honored membership revocation.
- The corrected large-response HTTP flow acquired 644,802-byte Wikidata entities
  for a root and child without any IGDB credentials or allowance. Durable receipts
  recorded exactly one 1,572,864-byte entity permit per generation, the actual
  644,802 received bytes, and unchanged 262,144-byte label permits. Retained
  projections stayed below 32,000 bytes. All providers and models were synthetic.
- 192 focused backend tests passed, including old-schema small/large responses,
  exact new ceiling and ceiling+1, invalid hints, exact identity/label restrictions,
  existing source transport and immutable linear migration history.
- Initial tests used a dataclass as a Pydantic model: three assertion errors were
  corrected to inspect canonical_dict; the 13 bound cases then passed. The first
  full task-PG HTTP run correctly rejected a synthetic Wiki fixture missing P31
  video-game classification. The fixture was corrected, without weakening the
  identity assertion, and the fresh full flow passed.
- Read-only lint found import/wrapping issues, corrected by literal edits.
  Initial focused mypy ran from the wrong cwd, then exposed duplicate test-module
  discovery through a verifier import. The fixture's existing TYPE_CHECKING
  convention and typed transport were corrected; canonical typing is recorded
  by the handoff/CI receipt. No dependency or environment configuration changed.
- A PowerShell brace-expansion command failed parsing before execution; several
  literal edit guards rejected unchanged/embedded old spans before writing.
  These were corrected to unique literal boundaries. No alternate permissive
  mutation or historical migration rewrite was used.

Material CI/deployment and production adoption receipts belong to the handoff
and subsequent dated adoption section. Production remains SC4 until an explicit
successful migration/readback. No fresh live provider/model report, browser
layout/real200%, native file download or Release acceptance is claimed here.
Task synthetic containers/artifacts are retained; no unrelated cleanup occurred.
