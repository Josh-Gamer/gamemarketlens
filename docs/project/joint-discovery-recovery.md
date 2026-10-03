# Joint acquisition after acknowledged discovery recovery

Role: item26 implementation/evidence record. Observation: October3, 2026 UTC.
Production remains r9rt0038/SC9 until a separately verified adoption.
This extends [discovery recovery](search-consistency-recovery.md); its exact
acknowledgement, token-cleanup uncertainty and custody rules remain.

## Reproduced live failure

After SC9 adoption and account A login, existing reports remained readable and
007 First Light preparation defaulted to Simplified Chinese. The author approved
one new report. That single attempt returned503, diagnostic
d7974b49-53ab-4428-8fc6-cff59dc960ad. The complete filtered four-event log showed
start03:51:33.482301Z, IGDB admission stop dispatch_unknown03:51:35.353256Z,
boundary failure and response completion03:51:35.373543Z. There was no provider/
model dispatch event for this request; SQL rejected admission before acquisition.
No new report or translation was saved. Refreshed Library capacity remained A3/5.
No automatic retry or deletion followed; real translated PDF acceptance is open.

SC7 recovery was honored by discovery but not the joint-source wrapper. The latter
rejected every preserved failed discovery row, including the exact closed operation
already acknowledged by the author. SC8 restored native permissions/independent
quotas and SC9 preserved this wrapper. Successful searches did not prove subsequent
report acquisition was restored.

## Bounded successor

Append-only r10jr0039 follows r9rt0038, with gml-security-v10-joint-recovery.
After admitting the frozen SC9 catalog it makes one literal replacement in the
actual joint function. A closed failed operation with its exact recovery receipt
no longer blocks acquisition. Unclosed operations, unacknowledged failures and
unfinished permits still block. Serialization, cleanup, quotas and native/source
bounds remain. No tables, grants, membership, policy or accounting DML is added.

Only joint_source_command, three existing security-version adoption guards and
security_contract_version change. All other function definitions, metadata, ACLs,
policies, triggers and existing rows must match. Startup/password/operator consumers
admit the exact frozen successor while retaining SC9 support. Reviewed PG18.6 hash:
d18dc573903ffbfefbecd08d7c61edc3a6fe45c0a4e7035b08285e3dfc6f9066.

## Verification and retained failures

The offline verifier backend/tools/verification/joint_recovery_pg.py requires an
isolated task-labelled loopback PG18.6 database and makes no live provider/model
calls. It reproduces six SC9 failures using an actual synthetic approved receipt,
then checks restricted-role rollback/migration, unchanged prior rows/permissions,
startup profiles and restored six-stream admission. Future active/failed discovery,
unfinished IGDB/Steam permits, shared Steam Store/Reviews serialization, independent
provider quotas and token cleanup remain protected. Old failures, receipts, usage
and saved originals are retained.

External task roots use gml-joint-recovery under the author's Temp:

- faf9e84f-84c1-41fc-b067-495fc83b7ab4: fixture failed before migration due to
  host/database clock skew; manifests now use database time.
- 080f2d68-bdfb-4db1-aee6-2f28b2bf2c32: reproduced SC9 failure; migration42501
  because function lookup preceded the schema-owner role switch. A rollback-only
  synthetic diagnostic identified it; moving the existing switch fixed it.
- e7109584-07cb-459d-8969-40f492eb460f: restricted migration/rollback and exact
  five-function catalog difference passed; its fingerprint was independently reviewed.
- 10e413a3-726e-4a8f-91f5-9930159c9c51: migration passed but startup rejected SC10;
  missing constant-based profile branches now enforce the same structural checks.
- 4aaed820-5ccc-4582-9211-096701adf404: complete restricted migration/rollback,
  retained-row, startup and six-stream/negative/quota regression passed.

All five task containers stopped; synthetic artifacts remain. Earlier failures
are retained.26-file Ruff/format and13-source-file focused strict typing passed.
180 focused migration/database/resource/security/recovery tests passed in9.09s.
Final verifier formatting splits identical SQL literals only, with no changed SQL
or assertions after the PG pass. Initial new-file newline/function-name and exact
edit pre/postcondition failures made no partial replacement; bounded corrections
preserved successful earlier edits. A lint inventory initially truncated untracked
paths; native Git full-name output fixed the invocation.

Full backend/Linux/win32 typing/CLI are CI-owned and not duplicated locally.
New UI/native200%/download gates do not apply to this database fix; item14 native
PDF gates remain separate. No production SC10 migration or renewed report request
is claimed. AGENTS, public README, architecture/positioning/workflow compatibility
guides and relocated legacy sample were reviewed; their source/private-access
limits remain accurate. Actual schema adoption stays in runtime-baseline.
