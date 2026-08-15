# Phase 6G-G12.2 — Automatic-Report History Capture and API

## Classification and authority

G12.2 is a backend-led runtime slice: explicit configuration, successful-report
capture, three history API operations, and only the minimal React response-contract
and truthful-status alignment. Provider verification is offline-only. Recent
reports list/reopen/download/delete UI is not part of this slice.

The starting pushed-main authority is commit
`39641cc22dd115dc9f9d1a27357940e69b0670e7`, tree
`8cf6aa3e077e33278780861c738eff4c7170b180`, with sole parent
`b40f7bc56d18263d23c1b39fd127161d9e18ad68`. G12.2 depends on the G12.1
storage/service contract and does not alter its bundle, index, transaction,
reconciliation, locking, lineage, global-latest-five, or plaintext-retention
semantics.

## Configuration and ownership

`AppSettings.report_history_root` is controlled only by
`GMI_REPORT_HISTORY_ROOT`. Unset or blank configuration is `None`; there is no
default, home, repository, CWD, Project Records, frontend, or browser fallback.
FastAPI starts and health succeeds without the root, no service or directory is
created at startup, selected-report success uses `not_configured`, and history
routes return a safe 503.

The injected service takes precedence in tests. Otherwise one app instance lazily
constructs and shares one `AutomaticReportHistoryService` from the configured
root for generation capture and history routes.

Automatic Report History is not Project Records:

- it never uses `GMI_PROJECT_STORAGE_ROOT`, `/api/projects`, or
  `ProjectPersistenceService`;
- it has separate public models and `report_history_*` error categories;
- it stores eligible automatic-report publications, not Custom Analysis metadata;
- neither service calls the other.

## Eligible capture and ordering

Only these successful selected-game operations are eligible:

1. `research_report_igdb_game_profile_run`
2. `research_report_wikidata_game_profile_run`
3. `research_report_igdb_wikidata_game_profile_run`
4. `research_report_igdb_steam_store_profile_run`
5. `research_report_igdb_steam_store_browser_page_run`
6. `research_report_igdb_steam_store_player_feedback_run`
7. `research_report_igdb_steam_store_player_feedback_browser_page_run`

Checked-in examples, Custom Analysis, pairing begin/cancel, validation failures,
provider/source failures, cancellations, oversized responses, and malformed public
projections are not captured. Lawful combined `combined`, `igdb_partial`, and
`wikidata_partial` publications are eligible. Browser-assisted capture occurs only
after a successful submit/publication and stores no capsule.

The frozen ordering is:

```text
source/report service success
-> operation-specific public projection and relationship validation
-> final public response candidate
-> worst-case 1 MiB success-envelope validation
-> one history save attempt
-> successful HTTP response with actual capture status
```

Worst-case sizing includes `history_capture=save_failed`, every existing warning,
and the appended safe capture-failure warning. An oversized response calls no
history service and retains no history artifact. Capture never reruns or retries a
source, provider, model, or history save.

The save request is reconstructed from the validated public data through strict
JSON-mode typed validation. Operation metadata comes only from that public result.
Combined coverage selects source IDs through the exact outer coverage-to-nested-
Source-Record relation. Browser operations validate the exact safe handoff
projection. Player-feedback metadata validates the English/Simplified-Chinese
order, zero/one/two collected pairs, and two/four/six Source Records. New entries
use only initial lineage; same-scope refinement remains G12.4 work.

## Capture outcomes

`history_capture` is appended after every existing selected success-data field and
is not written into the report JSON, Markdown, run metadata, source records, facts,
claims, or sections.

| Outcome | Status | Warning |
| --- | --- | --- |
| No configured root | `not_configured` | none |
| New save or exact replay | `saved` | none |
| Committed save with pending cleanup | `saved` | `report_history_cleanup` |
| Expected validation/storage save failure | `save_failed` | `report_history_capture` |

The cleanup warning is:

> The report was saved, but automatic-report history cleanup remains pending.

The capture-failure warning is:

> The report was generated successfully, but it could not be saved to automatic-report history.

Both cases preserve the successful current report. Warnings expose no exception
subclass, root, path, transaction, payload, or content. Existing operation warnings
retain their order and any history warning is appended last.

## History API

The current inventory is exactly 26 FastAPI method/path operations and 26 health
capabilities. G12.2 adds exactly:

```text
GET    /api/research-reports/history
GET    /api/research-reports/history/{report_id}
DELETE /api/research-reports/history/{report_id}
```

Health adds exactly:

```text
research_report_history_capture
research_report_history_list
research_report_history_read
research_report_history_delete
```

There is no public save route. Every history success and error uses the existing
`data` / `warnings` / `errors` envelope and `Cache-Control: no-store`. Query
parameters, bodies, content types implying a body, and malformed IDs are rejected.
No CORS, authentication, pagination, filtering, ETag, bulk delete, undelete, or
download route is added.

List returns at most five summaries in exact storage order, global-latest-five
retention metadata, and cleanup state under a 64 KiB response cap. An empty
configured list is a read-only 200 and does not create storage.

Read returns the public summary, exact stored Markdown, the typed parsed ordinary
or combined public JSON in canonical field order, safe source/section/provider/
operation/lineage/retention metadata, and cleanup state under a 4 MiB response cap.
It does not return manifests, hashes, byte counts, scope hashes, parent snapshots,
transactions, or paths.

Delete returns only operation, report ID, `deleted=true`, and cleanup state under a
64 KiB cap. It has no cascade and makes no secure-erase claim.

Error mapping is independent from Project Records:

| Condition | Category | HTTP |
| --- | --- | --- |
| Root not configured | `report_history_root` | 503 |
| Invalid ID, query, or body | `report_history_input` | 400 |
| Inactive, deleted, evicted, or absent | `report_history_record` | 404 |
| Invalid, corrupt, or unsupported state | `report_history_record` | 409 |
| Delete/write/cleanup failure | `report_history_record` | 500 |

Messages are fixed safe projections and never include internal exception text.

## Retention and privacy

History contains the already-public validated report Markdown/JSON and G12.1 safe
metadata. It adds no raw provider body, review text or reviewer identity, browser
HTML/capsule, pairing token, bridge nonce, Cookie/session/account/payment state,
credential, `.env`, prompt, OpenAI raw request/response, stack, or internal path.
Bounded public excerpts already present in Source Records remain part of the exact
public artifact rather than new raw retention.

Storage is plaintext on the local filesystem. There is no application-layer
encryption, automatic TTL, or secure-erase guarantee. Deletion is best-effort;
operating-system backup or cloud-sync retention is outside application control.

## Minimal React alignment

The seven selected-result interfaces require exactly one of `saved`,
`not_configured`, or `save_failed`; exact-key guards reject missing and unknown
values. The checked-in synthetic example has no capture field and continues to
show `Current response only`.

The selected-result header maps statuses to:

- `saved`: **Saved to automatic-report history**
- `not_configured`: **Current response only**
- `save_failed`: **Current response available; history save failed**

The status is authoritative. Storage requires the explicit backend root; browser
storage is not used, and raw provider/review/browser material is not retained.
React cannot browse or reopen history in G12.2.

Saved work still has exactly two cards. Recent reports remains **Not available
yet**, has no action, and opening Saved work performs no history request. It now
truthfully states that a configured backend may retain eligible reports while the
React browse/reopen/download/delete experience is absent. G12.3, refinement, and
history frontend state are not implemented.

## Verification and delivery contract

Verification uses fixture/mock providers, injected services, repository-external
GUID-scoped temporary roots, the worktree-local Python, strict Ruff/mypy/pytest,
canonical hostile-environment CLI verification, frontend and unchanged
WebExtension gates, responsive browser acceptance, and real Chrome at user-visible
200% zoom. Live IGDB/Twitch, Wikidata, Steam, OpenAI, other market providers,
Docker, deployment, auth, multi-user, and native Windows Save As are omitted, not
passed.

Delivery uses the approved direct fast-forward path with a material commit, a
post-first-push compact status correction, and final native/direct/GitHub
reconciliation. No pull request, remote feature branch, merge commit, force push,
tag, or GitHub Release action is part of G12.2.

The fixed v0.9 authority remains the annotated tag
`v0.9-provider-neutral-game-research` (tag object
`3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled target
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`) and published latest Release
`v0.9 — Provider-Neutral Game Research` (ID `370723421`, draft false, prerelease
false, zero custom assets).
