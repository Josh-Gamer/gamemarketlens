# Saved artwork for provider-native reports

Role: implementation and bounded verification record. Observation: 2026-10-01.
Approved scope: item19's Wikidata/Steam reports must use a verified IGDB association
for existing Web/PDF artwork, while retaining the independent report identity.
Base: f4d20fe24eeca72de4822c55e8e6effd07ed6bc1. The implementation checkpoint
used r4wb0033/SC5. The October1 production receipt below supersedes that adoption
status only; the other independent acceptance limits remain.

## Cause and correction

The saved presentation route, PDF projection and private visual admission each
required a canonical IGDB identity. A native Wikidata report therefore returned
404 even when its saved, validated scope carried an official IGDB cross-ID.
The shared resolver now uses that exact binding; a recorded IGDB identity conflict
still excludes its images. An unbound QID or numeric Steam AppID never becomes an
IGDB ID. Canonical IGDB behavior remains unchanged. No title inference, new search,
report rewriting, model call, placeholder ID or broader source permission is added.

The forward r6nv0034 migration admits only the active owner's native manifest with
the exact IGDB official_cross_id binding. It changes five function bodies and the
security marker to gml-security-v6-native-visual. Frozen catalog:
78bb579a47d92add353330ad250d679526b267f8174b5c3e40c65452c9817543.
All old profiles retain their own exact fingerprint. Startup accepts both SC5
and SC6; it never runs this migration automatically.

Canonical digest, active owner/session, membership and current release checks stay.
Separate Web/PDF finite acquisition claims, 8 MiB limit, one-hour acquisition and
30-day display windows remain. Cached reads do not replenish claims; closed grants
stay closed. This narrowly supersedes the old canonical-IGDB-only saved artwork
restriction, not image custody or source evidence rules. Preparation artwork
(item6), translations, age-gate decisions and other backlog work remain open.

## Verification

- Exact worktree Setup/interpreter/editable-install authority was checked.
- Restricted PostgreSQL18.6 migration preserved all existing rows. Independent
  catalog comparison proves exactly five prosrc changes; owners, signatures, ACLs,
  constraints and all other catalog entries stayed unchanged.
- SC5 and SC6 application/auth/preauth/password/operator admissions passed.
- Actual protected HTTP against isolated task PostgreSQL generated native reports:
  two owners' Wikidata/IGDB Web artwork and PDF images; foreign Web/PDF denial;
  durable cache reuse with zero new image requests; membership revocation; closed
  grants refusing renewal; exact expired-cache cleanup; unchanged JSON/Markdown.
- An unbound numeric Steam identity returned no image, and its image-free PDF
  succeeded. All provider/model transports were synthetic; production SQL zero.
- 247 focused backend regressions passed. After adding the explicit auxiliary
  identity-conflict guard, the affected22 tests passed. Complete local strict mypy
  passed658 source files. Material CI/deployment receipts belong to the handoff.
- Backend-only behavior; new layout/real200%/native-download tests are omitted,
  not passed. Existing PDF layout and browser controls are unchanged.

The first full PG run stopped at startup admission because three structural
profile sets lacked SC6; they were corrected, then a fresh full run passed.
Initial focused mypy omitted existing test import roots; canonical src/tests typing
passed without suppressions. Read-only Ruff checks found import/wrapping issues,
fixed with literal edits. Prospective embedded-span guards rejected several edits
before writing; a malformed script-assembly attempt exited1 without a write.
Synthetic containers/artifacts are retained, with task processes stopped after use.
No account credentials or production migration were used for that implementation.
Delivery is authorized; no executable tag/Release contract belongs to this slice.

## October1 production adoption

The author supplied the existing migration-role credential in the private TTY
helper, confirming MIGRATE. Its 30-minute window opened17:23:17.960654Z.
Read-only predecessor admission passed17:24:42.465123Z: r4wb0033/SC5 and its exact
catalog plus durable visual admission. Render then visibly reported Suspended.
One migration committed17:25:44.871093Z; an independent new-connection readback
passed17:26:26.821012Z at r6nv0034/gml-security-v6-native-visual, matching the frozen
78bb579a47d92add353330ad250d679526b267f8174b5c3e40c65452c9817543 catalog.
Credential closure was confirmed17:26:43.866188Z; no password was displayed or
written, and no retry or additional credential window was used.

Render resume dep-dav9fpe7bikc73f9j84g succeeded/Live from ed6af8b, displayed
October1 13:27:01EDT with duration1m30s. This changes no account, report,
membership or allowance rows; full private rows were not read. The restricted
preflight's unchanged-row proof and prior failures remain recorded above.
Only the adopted saved-artwork restriction is superseded. Preparation images,
independent live generation without IGDB and the remaining backlog stay open.
After resume, the existing browser first reported session unavailable; one normal
session recheck then reported signed out. The normal login route reached the
branded credential page and was handed to the author. Post-adoption real artwork
acceptance was pending login at that checkpoint; no report was generated,
deleted or downloaded for that receipt.

After the author renewed account A's login, normal Library navigation opened its
latest saved Genshin root (16:45:17Z save). The reader automatically displayed its
IGDB promotional image; DOM image readback confirmed complete1920x1080 pixels and
the screenshot visually confirmed the artwork. The report remained read-only and
capacity stayed2/5. No generation, deletion or download occurred. This closes the
post-adoption saved-artwork readback, not preparation-image or without-IGDB-evidence
acceptance. The task-owned screenshot uses its actual JPEG byte format.
This Markdown-only receipt omits runtime suites, new layout/real200% and native
PDF download gates; none is claimed passed. The current public workflow's
old blanket native no-image sentence was aligned with the verified-binding rule.
README, architecture, positioning and historical sample boundaries were reviewed
unchanged. The requested old sample path no longer exists; its maintained legacy
sample and classification guide were used. No stale delivery wording was found.
