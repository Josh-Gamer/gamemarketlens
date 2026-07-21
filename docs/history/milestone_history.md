# Game Market Intelligence Agent - Milestone History

## Purpose and authority

This file is the single historical ledger for completed project slices and the
original MVP planning context. It preserves project evolution without making
historical timelines part of the stable contributor contract or current
operational handoff.

This file is historical, not current runtime authority.

- Current repository truth is GitHub pushed `main` at an explicitly resolved
  commit SHA.
- Current operational state is in
  [PROJECT_HANDOFF.md](../../PROJECT_HANDOFF.md).
- Stable contributor and coding-agent rules are in
  [AGENTS.md](../../AGENTS.md).
- Historical statements do not grant current approval.
- Older branch-local, uncommitted, unmerged, unpushed, or "at the time" states
  are superseded by later verified pushed facts.
- Proposed planning does not become runtime behavior without a separately
  approved implementation slice.

## Current authority pointers

1. Resolve the repository and fetch GitHub.
2. Resolve the exact pushed `main` SHA.
3. Read [AGENTS.md](../../AGENTS.md) for contributor rules.
4. Read [PROJECT_HANDOFF.md](../../PROJECT_HANDOFF.md) for current state.
5. Use this file only for historical milestones and original planning context.

## Release anchors

| Tag | Peeled target | Historical meaning |
| --- | --- | --- |
| `v0.1-mvp` | `dd349a2e718183c3444bbf7da50c491f7b80620b` | First offline MVP portfolio checkpoint. |
| `v0.2-feedback-json` | `644946b81b75435f23bd5ebece150ba606c91220` | Player-feedback themes and JSON export checkpoint. |
| `v0.3-openai-provider` | `da027aa66e76ddd9d92c2784ca259ff6ab821b96` | Optional OpenAI competitor-summary provider checkpoint. |
| `v0.4-opportunities-risks` | `886fa413717bf91669f968a94a0e4e5fc0edee5d` | Evidence-backed opportunities/risks portfolio checkpoint. |
| `v0.5-portfolio-demo` | `cadd587c563d4c0af7eabece190b13a1dcdec899` | Phase 2 offline portfolio demo after report/export hardening and release polish. |
| `v0.6-local-workspace` | `c2b5c7c3293324b69b8ee983b43271b87d8f45b7` | Local Analysis Workspace checkpoint for D2-era Streamlit, CLI, local FastAPI, React Examples and Custom Analysis, metadata-only Project Records continuity, schema `3c.3`, and mock-default behavior, with no raw-input or generated-snapshot retention. |
| `v0.7-intake-continuity` | `708caad3a40cf64ba0ba70d930e79aa153af55f2` | Analyst Intake and Continuity checkpoint after the C12-C16 Manual Intake sequence, D3/D4 governance, and D5 release preparation; Phase 4 closes at this fixed Release target while later D6 docs/governance may advance `main` without moving the tag. |

The `v0.5-portfolio-demo` target does not contain Phase 4C, the FastAPI wrapper,
React, or C10B, and later milestones did not move it.

Phase 4C-D2 was the release-readiness implementation and did not itself create a
tag or GitHub Release. A later separate action created the annotated
`v0.6-local-workspace` tag and GitHub Release `v0.6 — Local Analysis Workspace`
at the D2 delivery target shown above.

At the time of Phase 4C-D5, the v0.7 tag and GitHub Release had not yet been
created. A later separately authorized release action created annotated tag
`v0.7-intake-continuity`, tag object
`3f3cd510e66b5e23a8dc4311a8b10eee55d319d9`, and GitHub Release
`v0.7 — Analyst Intake and Continuity` (ID `354836133`) at the fixed peeled
target shown above. The Release is latest, non-draft, and non-prerelease; it was
created at `2026-07-16T02:30:16Z` and published at
`2026-07-16T02:41:14Z`.

The D5 implementation commit is 20 commits beyond the v0.6 target; the v0.7
Release target is 21 commits ahead and zero behind v0.6. Saved-context handoff,
completed-run metadata save and the ninth API operation, C12-C16 Manual Intake,
D3 repository governance, D4 release-history reconciliation, and D5 v0.7 release
preparation are post-v0.6 increments. At D6 start, pushed `main` equaled the v0.7
target. D6 implementation commit
`50cf3f0bd3bbf77737919af53450c43895edcaea`, with sole parent the fixed Release
target, was fast-forward merged and pushed; this status-only correction follows
it without moving the tag.

## Milestone ledger

The controlled change classes are `runtime`, `frontend-only runtime`,
`backend-only runtime`, `test-only`, `docs-only`, `release`, and `governance`.
A dash means the current authority documents and verified Git history did not
support a safer value. Final pushed/status SHAs record the later milestone
status commit when one was identifiable; they are not temporary branch-local
states.

### Phase 1 and Phase 2

| Phase | Date | Class | One-line outcome | Implementation SHA | Final pushed/status SHA | Schema | Tag impact | Compact verification | Boundary flags |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Phase 1 | 2026-06-22 | runtime | First sample ingestion, stable evidence IDs, mock cited summary, Streamlit, and Markdown slice. | `5de43d5caf1f10e0a3a3b384b15ca1f2a98ddb5f` | `dd349a2e718183c3444bbf7da50c491f7b80620b` | - | `v0.1-mvp` | Offline MVP checks recorded. | mock-default; bounded inputs |
| Phase 2A | 2026-06-23 | runtime | Added deterministic feedback themes, `fb-*` citations, JSON, and dual downloads. | `644946b81b75435f23bd5ebece150ba606c91220` | `361856cb4d619497148d79642bc36c275ca22f32` | - | `v0.2-feedback-json` | Offline gates recorded passed. | evidence-backed; no live calls |
| Phase 2B | 2026-06-24 | runtime | Added typed provider configuration and optional OpenAI behind mock default. | `da027aa66e76ddd9d92c2784ca259ff6ab821b96` | `dd9ab94723c2c1e51c626034e0459bb97f522f83` | `2b.1` | `v0.3-openai-provider` | Fake-client and offline gates recorded passed. | mock-default; OpenAI competitor-summary only |
| Phase 2C | 2026-06-24 | docs-only | Hardened public portfolio, architecture, positioning, and handoff docs. | `39835af303b4cfba8fb2190dff76e72961bb5afb` | `39835af303b4cfba8fb2190dff76e72961bb5afb` | `2b.1` | unchanged | Documentation and offline checks recorded. | no runtime change |
| Phase 2D | 2026-06-24 | runtime | Added bounded Streamlit custom CSV/TXT upload mode and shared orchestration. | `f9890ef9c6c95b350756a9965c1e4f63c8087e5a` | `f9890ef9c6c95b350756a9965c1e4f63c8087e5a` | `2b.1` | unchanged | Offline gates and upload errors recorded passed. | bounded custom input |
| Phase 2E | 2026-06-26 | runtime | Added deterministic cited opportunities and risks. | `abb860980c8267a614d18ec32d92a208f6ea11c5` | `886fa413717bf91669f968a94a0e4e5fc0edee5d` | `2e.1` | `v0.4-opportunities-risks` | Offline gates and UI acceptance recorded passed. | mock-default preserved |
| Phase 2F | 2026-06-27 | runtime | Added thin CLI sample/custom paths and Markdown/JSON file output. | `fc8d1c9730fcd4eb80f38cddb9355e291e786471` | `5e1e6df5c2c378d4d28e2adff13ae2366dd6af4f` | `2e.1` | unchanged | Offline gates and CLI smoke recorded passed. | thin CLI; no schema change |
| Phase 2G | 2026-06-27 | runtime | Added deterministic competitor comparison matrix with `cmp-*` references. | `4a19039739653fcba93c86005519637bd37751f9` | `1396b7c7ff45554ab6ce22079684c6e3c010a86c` | `2e.1` | unchanged | Offline gates recorded passed. | deterministic; no schema change |
| Phase 2H | 2026-06-27 | runtime | Added evidence audit / citation coverage in Markdown and Streamlit. | `155a74c69df3d9148ff7a35628a15cfa73061e08` | `438eed7c39977012744e5a7d3c260bd39e9ea6ff` | `2e.1` | unchanged | Offline gates recorded passed. | citation coverage only |
| Phase 2I | 2026-06-28 | runtime | Added bounded custom project context as user-supplied scope. | `df572eead939b727607d225166f4cc235909f43a` | `10367439cbbc6c4d2acc736e0dc4ce5617c0d1a1` | `2e.1` | unchanged | Offline gates recorded passed. | context is not evidence |
| Phase 2J | 2026-06-29 | runtime | Added deterministic cited recommendation candidates. | `b4fd4f697295fa24b56c284512c4f69c7799b43e` | `8864009380558ddb34a58ce4f65729132a383397` | `2j.1` | unchanged | Offline gates recorded passed. | deterministic; mock-default |
| Phase 2K | 2026-06-29 | runtime | Added structured JSON `evidence_audit` parity. | `51b76403bfb5922fc0db11ae57ae257e85c80802` | `05dec19dc11a3d97b747b30f5b3571d52684f4d7` | `2k.1` | unchanged | Offline export-contract gates recorded passed. | citation coverage only |
| Phase 2L | 2026-06-30 | runtime | Added deterministic executive snapshot and structured export. | `fd01ef4939ba70030395581f401487c0ac83b145` | `1dda721b90b4f2d72a01b5ba41fe56ade057fd59` | `2l.1` | unchanged | Offline gates recorded passed. | provider-independent |
| Phase 2M | 2026-06-30 | runtime | Added structured safe `analysis_trace` export metadata. | `e77784091d7b6710452396b4281911a507f8aafc` | `90476af1bd51f5cf49aee7866ef483ae8e0f9d83` | `2m.1` | unchanged | Offline gates recorded passed. | trace is not evidence |
| Phase 2N | 2026-06-30 | test-only | Hardened CLI/export contract regression coverage. | `a56a6042f95ba5b0da4fdc26e6cfb267fe42faa5` | `58a6f49990c7909ba14d93c3c16e1a2ef35efd3e` | `2m.1` | unchanged | Contract tests and full offline gates passed. | no runtime change |
| Phase 2O | 2026-07-01 | runtime | Added checked-in Trails JRPG remake example pack. | `86bf08cdfb768cf08644f14ecfa1e69e1b12d459` | `22c4a684428263756b78dd8474d51aa925d351ba` | `2m.1` | unchanged | CLI and offline gates recorded passed. | offline example only |
| Phase 2P | 2026-07-01 | runtime | Added Streamlit Hades/Trails example selector. | `f0b5c3b6fba6c5cd3d7b819bdf0bf3571110fda9` | `9a0e89be0a4938ec60e871ebf992c23438f0153e` | `2m.1` | unchanged | UI and offline gates recorded passed. | Streamlit-only selection |
| Phase 2Q | 2026-07-01 | runtime | Added checked-in custom upload starter templates and downloads. | `ddd4d850dc34ab128ee058533445947e06d6eccf` | `9e153faf746bda8db8b70b3d42e6d24ee91d775f` | `2m.1` | unchanged | Offline gates recorded passed. | templates are not scoring |
| Phase 2R | 2026-07-02 | runtime | Added CLI named example-pack list/run parity. | `09be8d988ef0c5bb9556f60075c8004417949d6e` | `4abd2aebf67811211dd8dbe4a8ec5b07b27ef472` | `2m.1` | unchanged | CLI smoke and offline gates passed. | shared registry; no schema change |
| Phase 2S | 2026-07-02 | test-only | Hardened Hades/Trails Markdown and JSON report/export contracts. | `62d23aa36e47d0ab395ee9970b5b42fa76e5badb` | `cadd587c563d4c0af7eabece190b13a1dcdec899` | `2m.1` | led to `v0.5-portfolio-demo` | Focused and full offline tests passed. | no runtime change |
| Phase 2T | 2026-07-02 | docs-only | Added portfolio demo walkthrough and reviewer routing. | `a4a58ff72bee248f5d0ee8e499e35aa5511ee716` | `53b3c6781975ee8023c6db67ec8d17ba8f7a9e19` | `2m.1` | unchanged | Documentation checks recorded passed. | no runtime change |

### Phase 3

| Phase | Date | Class | One-line outcome | Implementation SHA | Final pushed/status SHA | Schema | Tag impact | Compact verification | Boundary flags |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Phase 3A | 2026-07-02 | docs-only | Added post-v0.5 roadmap and decision planning. | `5ec83a50eee9938cf2c76745118f877606fd8049` | `4e81502e1d066235b5a51c8335f27f91fceb14e1` | `2m.1` | unchanged | Documentation/offline gates recorded passed. | no runtime change |
| Phase 3B-A1 | 2026-07-02 | docs-only | Added manual research packet format contract. | `a71671e065e650dd80398fa67fa764ac440e5d2f` | `6491e4fb3fa1cb93f0aaaecf0924b9b175f69440` | `2m.1` | unchanged | 80-test offline gate recorded. | planning/template only |
| Phase 3B-A2 | 2026-07-02 | docs-only | Added evaluation and acceptance framework. | `8857b3a545f9cfa5f8168af8b6ddae0d54b5182e` | `102acb8dbf956ed198d2f47a5f4dd3ebdec24adb` | `2m.1` | unchanged | 80-test offline gate recorded. | no runtime scoring |
| Phase 3C-A1 | 2026-07-02 | runtime | Added feedback CSV source metadata support. | `7ca16770c0c7175458f86ec04ef17cb303dc9d9b` | `eaec06da81dd958401d078e9e5b16cdfce2d230d` | `3c.1` | unchanged | 90-test offline gate recorded. | no collection/scoring |
| Phase 3C-A2 | 2026-07-03 | runtime | Added deterministic `source_register` export and rendering. | `37546ebe0941bffc639b29c7faf45b98278e59f9` | `26bdefcefd449f459459d0fd812ee804f78568a5` | `3c.2` | unchanged | 92-test and CLI smoke recorded. | source metadata, not evidence |
| Phase 3C-A4 | 2026-07-03 | runtime | Added optional competitor `source_type` metadata parity. | `386c6d4f668865c5fcf9b3e0c9552ef9321852f2` | `2aa1a7050e9a825d02abb7c625a090cb5d257ffe` | `3c.3` | unchanged | 94-test, CLI, and export inspection recorded. | no ID hashing change |
| Phase 3D-A0 | 2026-07-03 | docs-only | Repositioned roadmap toward bounded productization. | `ca95ab43021a2c33e8d820accb3239c8349f0215` | `9d481a385dd0f07e5bd642ea091938443f8d413c` | `3c.3` | unchanged | Documentation/offline gates recorded passed. | no runtime change |
| Phase 3D-A1 | 2026-07-03 | docs-only | Consolidated manual research packet workflow planning. | `1209514eab99fcea685f628ca6a11bfcf3420d76` | `68f4f1f90d80f5a880f8462286982fa0181d6bed` | `3c.3` | unchanged | 94-test offline gate recorded. | no runtime change |
| Phase 3D-A2 | 2026-07-03 | docs-only | Added manual research packet showcase closure. | `a7bb69a5f5cb5b7feff3a3cee6f0ee1faf818f18` | `2e77c2533367cd019e91fb6aa0bd0b071cc0c66f` | `3c.3` | unchanged | 94-test offline gate recorded. | no runtime change |

### Phase 4A and 4B

| Phase | Date | Class | One-line outcome | Implementation SHA | Final pushed/status SHA | Schema | Tag impact | Compact verification | Boundary flags |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Phase 4-A0 | 2026-07-04 | docs-only | Added future data-source strategy planning. | `e3bbcdc0f2d264dec618ed9d424ab13b60506a1f` | `3f974069663be2b501f45ddc9298b5bc6844da93` | `3c.3` | unchanged | Documentation/offline gates recorded passed. | no collection/runtime |
| Phase 4A-A1 | 2026-07-04 | docs-only | Added source connector contract and collection policy planning. | `6be1a414987dbe6d3bafee6faa87c9d25e1cd87d` | `0755f238a814addde0f81c0286813af98897a287` | `3c.3` | unchanged | Documentation/offline gates recorded passed. | no connector runtime |
| Phase 4A-A2 | 2026-07-04 | docs-only | Added source connector readiness checklist. | `49f6f0275dcc5456501f18dfb56af909e6914cd1` | `85840ea705dbab15ab5e631cab9f91c7a3302e6f` | `3c.3` | unchanged | Documentation/offline gates recorded passed. | no connector runtime |
| Phase 4A-A3 | 2026-07-04 | docs-only | Added Steam/store source-family feasibility planning. | `c48632046dbb35c494998b7e800ce038db55d9a5` | `69bd2b959292a646c9364c4b6d5d5cb29d60058a` | `3c.3` | unchanged | Documentation/offline gates recorded passed. | no Steam support |
| Phase 4A-A4 | 2026-07-04 | docs-only | Added SteamDB/third-party feasibility planning. | `2b9370823a1840ccb5e0c8ad75e52957a6d10f37` | `5b4a1facd08c9902dd7bd20d72b49234be25ef95` | `3c.3` | unchanged | Documentation/offline gates recorded passed. | no third-party support |
| Phase 4A-A5 | 2026-07-04 | docs-only | Added source compliance casebook and feasibility template. | `537b0734f8ac8a68f984b45355c112601f519cba` | `b2b00de2a726fc390734a7bbfc31bad778b202f4` | `3c.3` | unchanged | Documentation/offline gates recorded passed. | no compliance automation |
| Phase 4A-A6 | 2026-07-05 | docs-only | Added official Steam API / SteamKit feasibility planning. | `304e33092282ad504b7f06721a0718a88ca6c71f` | `9b8bbb240737f0cd2c0edf5a81c653d948096247` | `3c.3` | unchanged | Documentation/offline gates recorded passed. | no SDK/key/network behavior |
| Phase 4B-A0 | 2026-07-05 | docs-only | Added productionization architecture boundary planning. | `38bd8acc2933c7bcbff5fb953a66d549123970a8` | `edfbd04ac3b10a850ce3b317e694b2dfaf009fb4` | `3c.3` | unchanged | Documentation/offline gates recorded passed. | no runtime change |
| Phase 4B-A1 | 2026-07-05 | test-only | Added runtime boundary contract regression tests. | `22bb79649d8eaf6d309549ec6578f31e83c6fd8d` | `86c4125793d935e4104ee3e1510e00cb0374124f` | `3c.3` | unchanged | Offline contract/full gates recorded passed. | no runtime change |
| Phase 4B-A2 | 2026-07-05 | docs-only | Added local single-user persistence planning. | `587566418096e01ad110fd462bb2d48b2c66a972` | `21341796218efa2a01b7773e07baca2e4a144456` | `3c.3` | unchanged | Documentation/offline gates recorded passed. | planning only |
| Phase 4B-A3 | 2026-07-05 | docs-only | Added persistence implementation readiness checklist. | `b3b15ce5c87e031a35ea55553a92b6b399b0407f` | `d6c5a4a707225b7996691744180ad3fe6b279aa7` | `3c.3` | unchanged | 100-test offline gate recorded. | planning only |
| Phase 4B-A4 | 2026-07-05 | docs-only | Recorded local JSON storage design decision and bounded proposal. | `748691e9b0a98f0818be7a8a7ec81eb820bf523a` | `d9cd3e763a56ccf04291a03db15049aa397e2e7f` | `3c.3` | unchanged | Documentation/offline gates recorded passed. | no runtime approval |
| Phase 4B-B1 | 2026-07-05 | runtime | Added internal reference-only filesystem JSON storage foundation. | `1a3fc3345d8410b0d9f7200debdf4f8df2e55149` | `54efd3afabaf20a13108f582e986e84e785344f5` | `3c.3` | unchanged | Storage-focused and full offline tests passed. | internal; no UX/export |
| Phase 4B-B2 | 2026-07-05 | runtime | Added internal project persistence service facade. | `1b78dc81381f21cd2b4052e3c81a93a96d69a1e4` | `1055713728147b5b36c461853ffc605b2ccf0436` | `3c.3` | unchanged | Service/storage and full offline tests passed. | internal; no public UX |
| Phase 4B-C0 | 2026-07-05 | docs-only | Added local project persistence UX contract planning. | `029d184eb7cba6b583302af70f2f9c52b74aac92` | `fe4e54f0173bd658c6396393cc0cc669b3311de9` | `3c.3` | unchanged | Documentation/offline gates recorded passed. | no runtime behavior |
| Phase 4B-C1 | 2026-07-05 | test-only | Hardened internal persistence boundary contracts. | `55d04e541acaba1fd2011b98f444d40e00743a13` | `57dbaeb006c08886564e47dfb62a2423690a88b2` | `3c.3` | unchanged | Focused/full offline tests passed. | no UX/runtime expansion |
| Phase 4B-C2 | 2026-07-06 | runtime | Added CLI opt-in metadata persistence and projects list/show/delete. | `049cf7730dfdfd608876c8b71e910a67faf8385c` | `ad03a4a954913e31c56a0a3023902d069979bb31` | `3c.3` | unchanged | CLI persistence and full offline gates passed. | CLI-only; explicit root |
| Phase 4B-C3 | 2026-07-06 | test-only | Hardened CLI persistence contract tests. | `12febf742f480098d78078c863a5566c07f16c17` | `f8768c86597850bd6c9fcebd35abd13084ea8e7d` | `3c.3` | unchanged | 139-test offline gate recorded. | no runtime change |
| Phase 4B-D0 | 2026-07-06 | docs-only | Added post-C3 persistence/productization decision checkpoint. | `ac0407380c116f529c4c622cf07dcf2470e0b2ec` | `ababae44329b37b4962c345ef7fcc72182689372` | `3c.3` | unchanged | Documentation/offline gates recorded passed. | no runtime approval |
| Phase 4B-D1 | 2026-07-07 | docs-only | Added source-intake index and historical Sources budget policy. | `67d52be1d90327f9502bb033bfe06607fddf231e` | `cf188a371a483a09c432a232da998f2711185f4d` | `3c.3` | unchanged | Documentation checks recorded passed. | no runtime change |
| Phase 4B-D2 | 2026-07-07 | docs-only | Polished reviewer guidance for existing CLI persistence. | `391107923592809279f65258a969218140378f37` | `6e9cfc242b84dd677d7479951f1d0d5c35a35cf9` | `3c.3` | unchanged | Markdown checks and 139-test gate recorded. | no runtime change |
| Phase 4B-D3 | 2026-07-07 | governance | Consolidated reviewer baseline and froze further planning sprawl. | `0709f592d4986b5590c9c2a1297fa3dca3fd05da` | `3df8d7591fc3406f285f4b866ad5550333d2fee6` | `3c.3` | unchanged | Documentation checks recorded passed. | no runtime change |

### Phase 4C

| Phase | Date | Class | One-line outcome | Implementation SHA | Final pushed/status SHA | Schema | Tag impact | Compact verification | Boundary flags |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Phase 4C-A0 | 2026-07-07 | docs-only | Added Steam/store connector pre-approval planning. | `fc7279acf6de55552c81454de88e44390db81183` | `a67c95820659561af82ca4170b98f1a28782b14a` | `3c.3` | unchanged | Documentation checks recorded passed. | no connector approval |
| Phase 4C-A1 | 2026-07-07 | governance | Documented web Git follow-through prompt policy. | `fa9c79cf01a227ff67bc96fc94a6785800c702f2` | `7cc09122948f1c378dc0795c16a4788b4263ab34` | `3c.3` | unchanged | Documentation checks recorded passed. | no runtime change |
| Phase 4C-A2 | 2026-07-07 | governance | Audited scope boundaries and paused Steam planning at pre-approval. | `261baa4266d4cafd22c5da10b6f061458f31a45a` | `906644bca5e4dc6d7b0f2bf3722e05f15756b702` | `3c.3` | unchanged | Documentation and 139-test gate recorded. | no runtime approval |
| Phase 4C-A3 | 2026-07-07 | docs-only | Added future backend/API service-wrapper boundary planning. | `b0b5bcdd6a982244a416d76e2493d850ff385a53` | `0f2323d7ce3e6c13b05c340bff22f0e6b81e0810` | `3c.3` | unchanged | Documentation and 139-test gate recorded. | no backend runtime |
| Phase 4C-A4 | 2026-07-07 | docs-only | Polished reviewer/demo/portfolio documentation. | `40e02b3abc2b9cab9bd9af734155b37031f360df` | `311434663f8d757ae1b2714105a40774bb44586c` | `3c.3` | unchanged | Documentation checks recorded passed. | no runtime change |
| Phase 4C-B0 | 2026-07-08 | governance | Selected Source Intake / Evidence Review as the next planning track. | `b644b284d6bbabbf996bd4e86e1e9d4f1bb45cc4` | `58be55c3f2df718cfed11c49aeebeac17e92937a` | `3c.3` | unchanged | Documentation checks recorded passed. | no runtime change |
| Phase 4C-B1 | 2026-07-08 | docs-only | Added source-candidate lifecycle / evidence review planning. | `d52811b888eaa68b60a7896dc49e5863ecfb92fc` | `504313e34577bf3400f0d948ee8f69820d7d392b` | `3c.3` | unchanged | Documentation checks recorded passed. | candidates are not evidence |
| Phase 4C-B2 | 2026-07-08 | docs-only | Added assisted manual source-intake workbench planning. | `12cfe59d5f3859cad3d509ef5c83ca37e9e54f8b` | `e1f248206801bc25be856ab78b7da2cd72eb6618` | `3c.3` | unchanged | Documentation checks recorded passed. | no runtime workbench |
| Phase 4C-C1 | 2026-07-09 | runtime | Added Streamlit explicit-root metadata save/list/view/delete. | `e15be434f76cfd274baa49306b3ea681724373ad` | `759396d3d271ec5432b383fdf858f494700e45f6` | `3c.3` | unchanged | 141-test and Streamlit checks recorded passed. | metadata-only; no load |
| Phase 4C-C2 | 2026-07-09 | runtime | Hardened Streamlit/CLI local-record wording and focused tests. | `2b1d65fd317ee75f4a77ed85f01c9b3501eaac0f` | `c925cba32126d55eab278d15e0cebc0186b54e46` | `3c.3` | unchanged | 141-test offline gate recorded. | no new persistence capability |
| Phase 4C-C3 | 2026-07-09 | runtime | Added Streamlit factual Custom input review preview. | `3ee517fabd3382451bd6495ec354df152551e250` | `696216195b625bae791a45f6720dd37b9d10cc9d` | `3c.3` | unchanged | Preview tests and full offline gates passed. | display-only; no scoring |
| Phase 4C-C4 | 2026-07-09 | runtime | Added CLI `custom-preview` parity without analysis or writes. | `15472f2ea054dbf8df11e6182399b65f979f5a55` | `a3963153b80bc4c1cfba948f113f572f6c7e7ef2` | `3c.3` | unchanged | CLI preview and full offline gates passed. | no provider/report/persistence |
| Phase 4C-C5 | 2026-07-09 | runtime | Added display-safe completed-run input review metadata. | `1ef67c61265e714cb28dfb85b2695000074b0193` | `19e0c9251c360a6ddec9b3f7a205e24a0d7a65c7` | `3c.3` | unchanged | 157-test widened run and docs checks passed. | no raw data/export change |
| Phase 4C-C6 | 2026-07-09 | runtime | Added Streamlit saved-context restore for required re-link/re-upload rerun. | `6a99f78a286b013d7aecf722464526e81deade89` | `6a0655a96de6b03ec755d3502f50e3f2b6916b32` | `3c.3` | unchanged | Offline and Streamlit checks recorded passed. | saved metadata display-only |
| Phase 4C-C7 | 2026-07-09 | docs-only | Added backend API / React contract boundary planning. | `d1522fe6b915a8e35d3ed47922362ef84787b553` | `e06b0220f119714414cb5f09408768390ae195f3` | `3c.3` | unchanged | Documentation checks recorded passed. | no runtime change |
| Phase 4C-C8 | 2026-07-10 | backend-only runtime | Added local FastAPI health, examples catalogue, and example-run wrapper. | `d82d9de441cebdc2b4645f04c3e3f4d7543b4c87` | `3a8c803c811e740231ef68f60ddc02469b242d51` | `3c.3` | unchanged | Backend and full offline gates passed. | backend-only; three operations |
| Phase 4C-C9 | 2026-07-10 | frontend-only runtime | Added React examples shell over C8. | `7eb2b1ce077eacdc2c7a2a6392f5cc3041466b57` | `7801fe42f1236afbfb7f9f7c786889a952473f30` | `3c.3` | unchanged | 10 frontend tests, build, and Python gates passed. | frontend-only; examples |
| Phase 4C-C10A | 2026-07-11 | backend-only runtime | Added fresh-upload custom preview and custom run operations. | `8b1672fe94a052d23f802d60b474d45a95992891` | `7fde5fe893f335a2419b3880add7fa1e0f64d4f4` | `3c.3` | unchanged | Backend, API smoke, frontend regression, and 188-test gates passed. | backend-only; five operations total |
| Phase 4C-C10A.1 | 2026-07-11 | backend-only runtime | Hardened safe custom request, export validation, and upload-close contracts. | `8e275ec9af0fbb294c7353d6645a288e4424c6c8` | `1e6d28e4957418c81648c57ea4ae144a12e88f7e` | `3c.3` | unchanged | 98 backend, 262 full Python, and frontend gates passed. | no success-shape change |
| Phase 4C-C10B v2 | 2026-07-12 | frontend-only runtime | Added React Custom preview/run with gating, race protection, results, downloads, and reset. | `733f1d2e67692ff1042eb975fdc4aefda31a40f2` | `a6209bc5355cce5b534f81c3513571e5c36257c5` | `3c.3` | unchanged | 54 frontend tests across five files; full Python regression; user browser smoke passed. | frontend-only; Codex did not run browser smoke |
| Phase 4C-C11A | 2026-07-12 | runtime | Added display-safe backend/React Project Records list/show/delete. | `718196ae41b628f088f2334786e2a56e77329639` | - | `3c.3` | unchanged | Ruff, mypy, 107 focused backend, 271 full Python, 63 frontend, build, and Codex browser smoke passed. | explicit-root metadata only; eight operations; no schema/provider/tag change |
| Phase 4C-C11B | 2026-07-13 | frontend-only runtime | Added React saved-context handoff into a reset fresh-file Custom draft. | `e47cddeb00e95e56f8a29838ad1f7bce244f3d88` | - | `3c.3` | unchanged | Ruff, mypy, 271 Python, 73 frontend, build, Codex browser smoke, and docs checks passed. | frontend-only; fresh files/new preview; eight operations; no schema/provider/tag change |
| Phase 4C-C11C | 2026-07-14 | runtime | Added React completed-run metadata save through the ninth local FastAPI operation; previously recorded as Post-C11B; fast-forward merged and first pushed to `main`. | `a75bf50d13ff9bb1973f60ab5023c13ee0252c25` | - | `3c.3` | unchanged | Ruff, mypy, 318 Python, 85 frontend, 19 storage, deterministic concurrency, 100-root ungated probe, build, Chrome-extension smoke, and storage inspection passed. | metadata-only; stable capture-derived IDs; exact replay/safe conflict/atomic no-orphan behavior; Windows drive/UNC namespace correction; no raw inputs/snapshots/schema/provider/tag/Release change |
| Phase 4C-D0 | 2026-07-12 | governance | Consolidated stable rules, current operational truth, history, and GitHub-first Sources policy. | `2b6191a2f21418e3b0233ce62a092825e6c3122c` | `2b6191a2f21418e3b0233ce62a092825e6c3122c` | `3c.3` | unchanged | Markdown inventory, diff, links, milestone, SHA, encoding, and EOL checks passed; runtime gates intentionally omitted. | docs-only; no runtime/schema/provider/tag change |
| Phase 4C-D1 | 2026-07-12 | docs-only | Consolidated current public and reviewer documentation around shipped capabilities and boundaries. | `199714d75c752bf548962a095ab98b8714b72139` | `199714d75c752bf548962a095ab98b8714b72139` | `3c.3` | unchanged | Links, headings/anchors, Mermaid, terminology, stale phrases, encoding, EOL, compression, complete diffs, and diff check passed; runtime gates intentionally omitted. | four Markdown files only; no runtime/schema/provider/tag change |
| Phase 4C-D2 | 2026-07-13 | docs-only | Added a real-browser React workspace reviewer asset and v0.6 release-readiness proof. | `30117e96e9293464c4462b6766569bda84519013` | - | `3c.3` | unchanged | Ruff, mypy, 271 Python tests, 63 frontend tests, build, browser smoke, PNG/privacy, and diff checks passed. | three implementation files; no runtime/schema/provider/tag/Release change |
| Phase 4C-C12 | 2026-07-14 | frontend-only runtime | Added Phase 4C-C12 — React Ephemeral Manual Mapping Workbench; previously recorded without a C-number as React Ephemeral Manual Mapping Workbench; volatile candidates use explicit approved-only fresh CSV File handoff into existing Custom preview/run. | `d7e71d2780f39169322dbd558503c44bfad6ba90` | - | `3c.3` | unchanged | Ruff, mypy, 98 focused and 318 full Python tests, 96 frontend tests, build, Connected Chrome core/upload smoke, user-performed Chrome downloads, and diff checks passed; automated download detection remained blocked and native Save As was not covered. | frontend-only; volatile; approved for mapping is not evidence; no API/persistence/schema/provider/tag/Release change |
| Phase 4C-C13 | 2026-07-15 | frontend-only runtime | Added atomic tab-separated batch creation of volatile feedback candidates in Manual Intake while preserving explicit human approval and the existing Preview-before-Run path. | `406f64aad38b319cd66edb510b4212fc4522dca0` | - | `3c.3` | unchanged | 22 focused frontend tests, 107 full frontend tests, 318 Python tests, Ruff, mypy, frontend typecheck, production build, Connected Chrome acceptance, and diff checks passed. | frontend-only; atomic maximum-50 feedback batch; Candidate by default; no automatic approval; no API/persistence/storage-version/schema/provider/analyzer/evidence/tag/Release change |
| Phase 4C-C14 | 2026-07-15 | frontend-only runtime | Added exact Manual Intake mapping-readiness guidance with shared missing-field rules and approved-row blockers. | `873ae5d59bc63a0b7014f117d0152d57a104a321` | - | `3c.3` | unchanged | 27 focused Manual Intake tests, 8 mandatory component tests, 112 frontend tests, 318 Python tests, Ruff, mypy, TypeScript typecheck, production build, Connected Chrome acceptance, and diff checks passed. | frontend-only; exact readiness guidance; no field-requirement or C13 batch change; no API/storage/schema/provider/analyzer/evidence/tag/Release change |
| Phase 4C-C15 | 2026-07-15 | frontend-only runtime | Added shared Manual Intake review-state filtering with a derived Approved-with-blockers view, stable original numbering, focus recovery, filtered empty states, hidden-Candidate guidance, and full-array handoff. | `be2f2fa127396f3f066c7fc20cb70ccc4b30b232` | - | `3c.3` | unchanged | 34 focused frontend tests, 119 full frontend tests, frontend typecheck/build, Ruff, mypy, 318 Python tests, Connected Chrome acceptance, and diff checks passed. | frontend-only; presentation filtering only; Approved with blockers is derived; full-array readiness/handoff; no API/storage/schema/provider/analyzer/evidence/tag/Release change. |
| Phase 4C-D3 | 2026-07-15 | governance | Established repository LF normalization and Codex worktree governance. | `0ce953ce82e63d127c5a8288f2b77dc4150e513e` | - | `3c.3` | unchanged | Ruff, mypy over 37 source files, 318 Python tests, frontend typecheck, 119 frontend tests across nine files, production build, guarded alternate/real index proof, EOL review, and diff checks passed; browser smoke intentionally omitted. | governance-only; no runtime/provider/analyzer/evidence/storage/schema/tag/Release change; no second implementation commit. |
| Phase 4C-C16 | 2026-07-16 | frontend-only runtime | Added accessible per-card collapse/expand, compact summaries, and visible-only competitor/feedback section density controls with ID-keyed volatile state. | `86ba9fd858d4c56a6af6e7f1082ec575d20cdf2d` | - | `3c.3` | unchanged | 18 focused Manual Intake tests, 124 full frontend tests across nine files, frontend typecheck/build, Ruff format/lint, mypy over 37 source files, 318 Python tests, Connected Chrome acceptance on 8011/5173, console review, diff checks, and UTF-8 without BOM plus LF-only checks passed. | frontend-only; volatile presentation density; visible-only controls; full-array readiness/handoff preserved; no API/storage/schema/provider/analyzer/evidence/tag/Release change |
| Phase 4C-D4 | 2026-07-16 | governance | Reconciled existing v0.6 Release/tag history with current `main` while preserving D2 slice truth. | `12f05536b0daa0b8c19fc2e72df0b283b89531e4` | - | `3c.3` | unchanged | Direct GitHub Release/tag, repository-wide wording, Markdown structure/links/tables/SHA, encoding/EOL, complete-diff, and Git checks passed; runtime gates intentionally omitted. | three Markdown files only; no runtime/API/storage/schema/provider/analyzer/evidence/tag/Release change |
| Phase 4C-D5 | 2026-07-16 | docs-only | At that time, prepared the current Manual Intake-to-Custom analyst story, metadata-only continuity walkthrough, reviewed React screenshot, and preferred v0.7 identity; D5 itself did not create a tag or Release. | `49bd123b2d952b0e3ea1d5f966edec1720560f31` | - | `3c.3` | unchanged | Ruff format/lint, mypy over 37 source files, 318 Python tests, frontend typecheck, focused transient-timeout rerun plus 124-test clean full rerun, production build, Connected Chrome acceptance on 8011/5173, console review, PNG/hash/dimensions, Markdown link/heading, UTF-8/LF, complete-diff, and Git checks passed. | four implementation files only; no runtime/API/storage/schema/provider/analyzer/evidence/tag/Release/PR change; v0.7 was not created by D5, and a later separately authorized action created the current tag and Release |
| Phase 4C-D6 | 2026-07-16 | governance | Synchronized live v0.7 Release authority, closed Phase 4, defined capability-status vocabulary and delivery-surface strategy, and proposed but did not approve Phase 5. | `50cf3f0bd3bbf77737919af53450c43895edcaea` | - | `3c.3` | unchanged | Direct Release/tag/ref verification, repository-wide stale-phrase review, relative-link, heading/table, metadata, UTF-8/LF, complete-diff, attribute, and Git checks passed; runtime gates intentionally omitted. | six implementation Markdown files plus a two-file docs/status correction; no runtime/API/storage/schema/provider/analyzer/evidence/tag/Release/PR change |

### Phase 5A

| Phase | Date | Class | One-line outcome | Implementation SHA | Final pushed/status SHA | Schema | Tag impact | Compact verification | Boundary flags |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Phase 5A-A1 | 2026-07-16 | frontend-only runtime | Established the React MUI design-system foundation with typed theme/CSS variables, external CSS Modules, shared primitives, accessible overwrite dialog, and representative Title-field migration. | `98c8f2c588a7d7289629e8ae05b11e0b97aaa154` | - | `3c.3` | unchanged | Test-only prerequisite `cf20688d3398bd3e86ad449f76a52e14a8f4f298` split one overlong three-flow Manual Intake test without behavior/assertion changes; focused 20/20, ten repeated regressions, and three consecutive 126-test baselines passed before MUI. Final Ruff, mypy, 318 Python tests, frontend typecheck, 128 frontend tests, build, bundle/static/EOL/diff checks, and localhost in-app/Chrome acceptance passed. | frontend-only presentation/dependencies; external CSS only; no competitor batch, API/storage/schema/provider/analyzer/evidence/workflow/tag/Release/PR change |
| Phase 5A-A2 | 2026-07-16 | frontend-only runtime | Added bounded atomic competitor batch entry to React Manual Intake and aligned the unchanged feedback batch flow on an accessible shared MUI presentation with external CSS Modules. | `b6261adcf89773ee5968198a01173f8671372442` | - | `3c.3` | unchanged | Ruff format/lint, mypy over 37 source files, 318 Python tests, frontend typecheck, 58 focused and 145 full frontend tests, production build, bundle/static/link/encoding/EOL/diff checks, and localhost browser acceptance on 8011/5173 passed; 390 px and 640 px constrained layouts passed, while actual 200% zoom and the native picker were not exercised. | frontend-only volatile batch entry; strict 7/8-column, 25-row, atomic contract; no backend/API/storage/schema/provider/analyzer/evidence/report/tag/Release/PR change |
| Phase 5A-A3A | 2026-07-17 | frontend-only runtime | Migrated Manual Intake competitor/feedback candidate cards, fields, real MUI Select review controls, notes, readiness, collapse/summary/remove, and Add actions to controlled MUI components and external CSS Modules while retaining workspace state/focus/workflow ownership. | `6892199ca611afc050ab027a463ab543c9b5edc4` | - | `3c.3` | unchanged | Sole parent `ef236cc275742260cb2e46b85789b6b0b4f9528f`; 7 candidate-card, 49 workspace, and 33 pure-helper tests; 89 focused tests, three consecutive 176-test default-config full suites, ten repetitions of five critical regression groups, typecheck/build, Ruff, mypy over 37 files, 318 Python tests, browser acceptance, real 200% zoom, encoding/EOL/diff checks, and 520.55 kB JS / 160.46 kB gzip plus 18.11 kB CSS / 4.25 kB gzip bundle review passed; native Windows picker not exercised. | frontend-only presentation migration and test decomposition; default Vitest parallelism/timeout retained; exactly nine API operations and schema/provider/evidence/storage/privacy contracts unchanged; no PR/tag/Release action; A3B unapproved |
| Phase 5A-A3B | 2026-07-17 | frontend-only runtime | Migrated Manual Intake workspace chrome, review filters/counts, density, readiness/blockers, and handoff/reset/status to MUI/shared primitives and an external CSS Module while retaining existing workflow ownership. | `ded0d7e0d08d78d9f8f62ef50ddfe39a9f32502e` | - | `3c.3` | unchanged | 45 Custom Analysis, 47 Manual Intake Workspace, and 7 Candidate Cards tests; three consecutive default-parallel 175/175 frontend suites; typecheck/build, Ruff, mypy over 37 files, 318 Python tests, static/EOL/diff checks, and user-performed actual Chrome 200% acceptance passed. | frontend-only presentation migration; no API/storage/schema/provider/analyzer/evidence/report/retention or Environment change; no PR/tag/Release action |
| Phase 5A-A4 | 2026-07-18 | frontend-only runtime | Added controlled visible-only Manual Intake selection and confirmed atomic Candidate, Approved for mapping, Deferred, and Excluded review actions; fast-forward merged and first-pushed. | `bfb423b16fd7c9b0899b2cb97095804a4465c514` | - | `3c.3` | unchanged | Test-only prerequisite `fbb04010ceb7562cb2fc39b25b995da968ba001c` changed only App/Custom tests with two suite-scoped 15-second budgets; post-merge typecheck, 108 A4 focused tests including selected-actions 10/10, 55 App/Custom tests, the one canonical four-worker 198-test suite in 139.21 seconds, build, Ruff, mypy over 37 files, 318 pytest tests, and static checks passed. Same-hash 320/390/640, 25/50/75, focus/handoff/mock-run, and console/network evidence was reused; real Chrome 200% was not independently verified under the approved non-blocking criterion. | frontend-only volatile selection/actions; Approved fails closed with all exact blockers and zero partial mutation; no API/storage/schema/provider/analyzer/evidence/report/retention/package/Vitest-config change; no PR/tag/Release action |
| Phase 5A-A5 — Manual Intake Bounded Candidate Find | 2026-07-21 | frontend-only runtime | Added a bounded local Manual Intake find over approved competitor and feedback fields with trimmed case-insensitive substring matching AND the review-state filter, while preserving original order/numbering, full-array readiness/blockers, approved-only handoff, and process-memory-only query lifecycle; fast-forward merged and first-pushed. | `27b1dc635a981e83181678f5638a09a293bd94ad` | - | `3c.3` | unchanged | Ruff format/lint, mypy over 37 source files, 318 pytest tests, frontend typecheck, 45 helper tests, 60 existing workspace tests, 9 focused find tests, 187 compatibility tests, the canonical one-worker 16-file / 338-test suite, and the 586-module production build passed. Browser acceptance passed on FastAPI 8011 and Vite 5173 at 320/390/640 with clean console and expected network; Real Chrome 200% zoom was not independently verified. | frontend-only local presentation find; 11 files, 986 insertions and 91 deletions; zero extra network; exactly nine API operations; schema `3c.3`, mock default, OpenAI competitor-summary-only, normalized current-run evidence, provider/analyzer/report/export, C1 draft contract/storage key/retention, persistence, dependencies, and config unchanged; no PR, tag, or Release action |
| Phase 5A-A5.1 — Manual Intake Candidate Find Authority Alignment | 2026-07-21 | docs-only authority / contract correction | Aligned stable governance and current handoff with the pushed A5 bounded local find while keeping candidate sorting and broader/persistent/cross-workspace search deferred and preserving C1's distinct historical authority. | `6937290f2363f0c436ff1da95f3604143f55c81c` | - | `3c.3` | unchanged | Verified baseline and sole parent `94c6d188800dccfdeec1197d80807778d674c763`; complete two-file diff, stale-wording, Markdown heading/table/link/code-fence, strict UTF-8 without BOM, LF/final-LF/trailing-whitespace, file-mode, and Git static checks passed; runtime gates were omitted—not passed because this was a pure Markdown authority / contract correction. Fast-forward merge and first push completed with GitHub/local/remote read-back aligned to the implementation. | exactly `AGENTS.md` and `PROJECT_HANDOFF.md`; no runtime/test/dependency/config/API/schema/provider/analyzer/evidence/storage/privacy/retention/report/export change; no PR/tag/Release; compact status correction limited to `PROJECT_HANDOFF.md` and this history; final status SHA resolved from GitHub later |
| Phase 5A-A6 — Manual Intake Candidate File Import Contract Planning | 2026-07-21 | docs-only / planning | Completed and first-pushed the dependency-free React-local TypeScript parser contract for a proposed bounded competitor CSV and feedback TXT/CSV Candidate import, including exact UTF-8/CSV/TXT mapping, atomic append, duplicate/ID/order, Manual Intake-only File reading, C1/privacy, round-trip, accessibility, and acceptance boundaries; runtime remains unimplemented. | `f6383dd727a7cfe50e127c5654273630f6f38ce6` | - | `3c.3` | unchanged | Verified baseline and sole parent `3fc6114057d5801154be3720dd12d38f085ea9d0`; Markdown heading hierarchy, code fences, tables, relative links, duplicate headings, strict UTF-8 without BOM, LF/final-LF/trailing-whitespace, terminology, file-mode, complete diff, and Git checks passed. Runtime gates were intentionally omitted—not passed because Phase 5A-A6 is a pure Markdown planning slice with no runtime, test, dependency, configuration, data, asset, command, schema, report/export, or product behavior change. Fast-forward merge and first push completed with local/GitHub/remote read-back aligned to the implementation. | exactly four planning Markdown files; selected a dependency-free future React-local parser and narrow future Manual Intake File-reading exception; proposed A7 remains not approved or implemented; no runtime/API/storage/schema/provider/analyzer/evidence/report/retention change; no PR/tag/Release action |
| Phase 5B-B1 | 2026-07-19 | frontend-only runtime | Added a shared strict schema `3c.3` structured Review default for completed Hades, Trails, and Custom results, with fixed decision-review sections, safe unavailable fallback, and unchanged raw tabs/downloads. | `ee79f886dc6a6876ec7c4305f883bf3d77d6e6a8` | - | `3c.3` | unchanged | Sole parent `d627635e89ef553c58bea9ade7390b17d410ddce`; initial 233/234 exposed a stale Markdown-default test assumption, focused diagnosis reproduced it, and the test now explicitly selects Markdown before the unchanged sentinel. Final Ruff format/lint, mypy over 37 files, 318 pytest tests, typecheck, canonical two-worker 14-file / 234-test suite, build, static audit, and same-hash 320/390/640 Review/raw-tab browser acceptance with fallback, uploads, handoff, metadata save, downloads, clean console, and expected network passed; real Chrome 200% was not independently verified. | 17 approved frontend/docs/test/style files; minimal raw `<pre>` containment added `min-width: 0` to result/split containers; no Manual Intake runtime, dependency, backend/API/schema/report/export/persistence/provider/analyzer/evidence/storage/retention/PR/tag/Release change |
| Phase 5B-B1.1 | 2026-07-19 | governance/test-infrastructure | Recalibrated the Windows canonical full-suite worker cap from four to two using the expanded 14-file / 234-test B1 suite while preserving default Vitest semantics. | `a757d8e742e2afb8bcf43cd6b246eec0d6df84c9` | - | `3c.3` | unchanged | Four workers twice and three workers once passed all 234 assertions but exited 1 with the same `onTaskUpdate` RPC timeout; two workers passed 14/14 files and 234/234 assertions with exit 0 twice. Clean-main typecheck, canonical two-worker 12-file / 198-test suite, build, TOML/UTF-8/LF, and diff checks passed; Ruff, mypy, pytest, and browser acceptance were intentionally omitted—not passed. | two governance/environment files only; default pool, file parallelism, assertions, retry, timeout, tests, dependencies, production behavior, API/schema/export/persistence, tag, and Release unchanged; B1 was later independently restored, verified, committed, merged, and pushed |
| Phase 5B-B2 | 2026-07-19 | frontend-only runtime | Added interactive current-response normalized evidence trace navigation with one inline inspector, per-ID local fail-closed behavior, and unchanged raw tabs/downloads. | `bf3a012efbae265b2a2c7e6143b56183cdcdc248` | - | `3c.3` | unchanged | 106 focused tests; canonical two-worker 14-file / 246-test suite; typecheck/build; Ruff format/lint, mypy over 37 files, and 318 pytest tests passed. Browser acceptance passed at 320/390/640 with clean console and zero evidence-interaction network requests. Real Chrome 200% zoom was not independently verified because the available automation surface could not observe browser chrome. Deterministic reflow, keyboard, focus, interaction, console, and network acceptance were completed instead. Chrome file chooser API upload was exercised but the native Windows picker was not; download buttons were triggered but the browser download event, native download, and Save As were not verified. Existing >500 kB advisory only. | frontend-only and current-response-only; no API/schema/report/export/persistence/storage/retention/provider/analyzer/accepted-evidence semantics/dependency change; no PR/tag/Release action |
| Phase 5B-B2.1 — Evidence Detail Local Fail-Closed Contract Hardening | 2026-07-20 | frontend-only contract hardening | Hardened structured Review so shape-valid but locally unresolved evidence references fail closed per detail while strict core validation, raw views, and accepted-evidence semantics remain unchanged. | `f87dff92a1ec761b2817cae94e4c89568fe3d8f9` | - | `3c.3` | unchanged | Starting pushed baseline and sole parent `e439110314744c7d7ba55dc7d3ad111d06162039`; active one-worker contract plus `d8d185b2a2f70b8e11c1d382025994c2e3525334` reflow prerequisite. Ruff format/lint, mypy over 37 files, 318 pytest tests, typecheck, 61 focused tests, 124 five-file tests, two canonical one-worker 14-file / 264-test suites, build, and static checks passed. Combined-tree Chrome passed Hades/Trails/Custom evidence, keyboard/focus/lifecycle, zero interaction requests, clean console, and 320/390/640 reflow; Markdown/JSON completion events observed. Real Chrome 200% zoom, native Windows picker, disk-file readback, and Save As were not independently verified. | exactly four parser/renderer source/test files, 260 insertions and 55 deletions; no API/schema/report/export/persistence/storage/retention/provider/analyzer/accepted-evidence/dependency/package/lock/Vite/Vitest-config/PR/tag/Release change; exactly nine local API operations retained; Phase 5B-B3 unapproved |
| Phase 5B-B3 — Structured Review Local Navigation and Focus Continuity | 2026-07-20 | frontend-only runtime | Added a non-sticky semantic six-section Review index with deterministic heading focus, matching Back focus continuity, inspector coexistence, fallback exclusion, and scoped responsive wrapping. | `319bb7e9488d8c8a0c739c6e197f762b12720c3b` | - | `3c.3` | unchanged | 17/17 focused, 80/80 four-file regression, canonical one-worker 14-file / 268-test frontend suite, typecheck/build, Ruff, mypy over 37 files, 318 pytest tests, static checks, and Hades/Trails/real Custom browser acceptance at 320/390/640 passed. Unresolved detail had no real-browser fixture; download completion, disk readback, native Save As/picker, and real Chrome 200% were not independently verified. | exactly six approved frontend/docs files, 304 insertions and 22 deletions; stateless component-local navigation only; no sticky/fixed, hash/history, scrollspy, parser/schema/API/provider/analyzer/evidence/persistence/storage/retention/dependency/global-CSS/breakpoint/typography/Streamlit-parity/PR/tag/Release change |
| Phase 5C-C0 — Manual Intake Draft Persistence and Recovery Planning | 2026-07-20 | docs-only / planning | Selected a narrow versioned single browser draft contract with explicit Save/Restore/Clear and no autosave, API request, Project Records reuse, or evidence change; runtime remains unimplemented. | `146b087e563903b1524876389e41f57074a8bebc` | - | `3c.3` | unchanged | Verified baseline and sole parent `f4c59407fe3ff1fb0849d905304c85eeb5d6df26`; Markdown structure, code-fence, table, relative-link, duplicate-heading, targeted wording, UTF-8/LF/final-LF/trailing-whitespace, complete-diff, and Git static checks passed; runtime gates intentionally omitted—not passed. Fast-forward merge and first push completed, with local `main`, local `origin/main`, remote ref, and GitHub read-back aligned to the implementation. | exactly four approved Markdown files, 636 insertions and 24 deletions; one `localStorage` draft is planning only; current runtime still has no browser storage; schema/API/provider/analyzer/evidence/Audit/Sources/storage/retention/report/export/dependencies/configuration unchanged; C1 unapproved; no PR/tag/Release action |
| Phase 5C-C0.1 — Manual Intake Draft Conflict and Consent Contract Correction | 2026-07-20 | docs-only / planning contract correction | Corrected C0 conflict/Replace metadata, page-session privacy consent, and saved-versus-unsaved lifecycle contracts while preserving the selected single-browser-draft owner and all current runtime boundaries. | `5d70f8bb21b4d8081c66273f3145e52f10362e87` | - | `3c.3` | unchanged | Verified starting baseline and sole parent `54cb016644c0dd3bc760074bd276247443d39ff6`; Markdown hierarchy, code fences, tables, relative links, duplicate headings, required/stale wording, targeted searches, UTF-8/LF/final-LF/trailing-whitespace, complete-diff, and Git static checks passed; runtime gates intentionally omitted—not passed. Fast-forward merge and first push completed, with local `main`, local `origin/main`, remote ref, and GitHub read-back aligned to the implementation. | exactly four approved Markdown files, 566 insertions and 158 deletions; docs-only/planning-only with no browser-draft runtime or write; API remains exactly nine operations; schema/provider/analyzer/evidence/Audit/Sources/Project Records/storage-runtime/retention/report/export/dependencies/configuration unchanged; peeled v0.7 target unchanged; C1 unapproved; no PR/tag/Release action |
| Phase 5C-C1 — Manual Intake Saved Browser Draft MVP | 2026-07-21 | frontend-only runtime | Added one explicit same-origin saved Manual Intake browser draft with strict versioned validation, page-session consent, recovery, and best-effort two-tab conflict handling. | `98a815a7aa07ee0136932ac3b5a75386c2960013` | `c0c6c33b91e81c435415c13bea9863c9bac5a81f` | `3c.3` | unchanged | Exact tree passed Ruff format/lint, mypy over 37 files, 318/318 pytest tests, frontend typecheck, 105/105 focused tests, 59/59 compatibility tests, the canonical one-worker 15-file / 325-test suite, 586-module build, static checks, and real two-tab Chrome at 320/390/640; real Chrome 200% was user-performed and passed. | exactly 13 approved files, 2 new, 3,013 insertions and 297 deletions; one `localStorage` key/draft; explicit Save/Restore/Replace/Clear; no autosave/automatic restore; zero draft network requests; exactly nine API operations; Project Records, manifest/run `1`/`1`, schema, provider, analyzer, evidence, dependencies, PR, tag, and Release unchanged |
| Phase 5C-C1 Docs-only Authority Correction | 2026-07-21 | docs-only authority correction | Aligned stable governance, current handoff, and planning history with the completed and pushed C1 single-draft runtime while keeping broader persistence and adjacent runtime work unapproved. | `72cff99422844c24cd40e7679b9b8af8a1b1b496` | - | `3c.3` | unchanged | Baseline and sole parent `c0c6c33b91e81c435415c13bea9863c9bac5a81f`; complete four-file diff, targeted stale-wording, scope, UTF-8 without BOM, LF/final-LF/trailing-whitespace, code-fence, and `git diff --check` reviews passed. Runtime, frontend, typecheck, build, and browser gates were omitted because this was a pure Markdown-only correction. Fast-forward merge and first push completed, with local `main`, local `origin/main`, and direct remote ref aligned to the correction. | exactly four primary Markdown files, 157 insertions and 102 deletions; no files deleted/renamed/moved; no runtime/test/schema/API/frontend/backend/persistence-implementation change; compact status correction limited to `PROJECT_HANDOFF.md` and this history; remote correction branch absent; v0.7 tag and Release unchanged; no PR/tag/Release action; no C1.1 or adjacent runtime approval |
| Maintenance — Windows Canonical Vitest Worker Cap Recalibration | 2026-07-20 | governance/test-infrastructure | Recalibrated the active Windows canonical full frontend suite from two workers to one as the smallest evidence-backed stability mitigation while preserving default Vitest semantics. | `54d0534479bd31ea27e51a6837e0e006d90bfb3b` | - | `3c.3` | unchanged | Verified baseline `808ee887e096075943e5ca39ff019899311281ac`; the Partially conclusive investigation retained two direct maintenance two-worker runs with 14/14 files and 247/247 assertions but exit 1 on identical `onTaskUpdate`, plus the B2.1 two-worker 263/263 counterexample at 2/2 exit 0. One worker passed maintenance 3/3, B2.1 2/2, and clean implementation 2/2 at 14/14 files and 246/246 tests with exit 0 and no Worker/RPC or unhandled error. TOML/action validation, typecheck, build, UTF-8/LF/mode, and static checks passed; Ruff, mypy, pytest, and browser acceptance were intentionally omitted—not passed. | Implementation changed only `AGENTS.md`, `.codex/environments/environment.toml`, and `README.md`; compact correction is limited to the two status files. Default forks pool, file parallelism, isolation, assertions, retry, timeout, tests, dependencies, product/runtime/API/schema/provider/analyzer/evidence/storage/retention remain unchanged; both dirty feature worktrees preserved and unclosed; no PR/tag/Release action |
| Maintenance — React Custom Form 320px Reflow Hardening | 2026-07-20 | frontend-only maintenance | Removed intrinsic Custom form-grid widening at 320 CSS pixels with scoped shrinkable-grid, form-control, and long-filename wrapping rules plus a stable stylesheet regression contract. | `d8d185b2a2f70b8e11c1d382025994c2e3525334` | - | `3c.3` | unchanged | Pushed baseline `48fb38898c3b86c1faec6f84497ca3b79f6d027c` is the sole parent; Ruff format/lint, mypy over 37 files, 318 pytest tests, typecheck, 58 focused App/Custom tests, canonical one-worker 14-file / 247-test suite, build, and static checks passed. Connected Chrome passed the full Custom and adjacent navigation flows at 320/390/640 with no page overflow, clipping, out-of-bounds controls, overlap, console errors, or unexpected network behavior; Markdown/JSON completion events were observed. Real Chrome 200% zoom was not independently verified; native picker, disk-file readback, and Save As were not covered. | exactly `frontend/src/CustomAnalysis.test.tsx` and `frontend/src/styles.css`; no hidden overflow, package/lock/Vite/Vitest-config, backend/API/schema/report/export/persistence/storage/retention/provider/analyzer/evidence/dependency/PR/tag/Release change; Phase 5B-B2.1 preserved and unclosed |
| Maintenance — Browser Zoom, Reflow, and Responsive Acceptance Governance | 2026-07-19 | governance | Established mandatory deterministic 320/390/640 reflow and interaction acceptance, made real browser 200% a conditional manual gate, and prohibited proxy or emulation claims as real zoom proof. | `449f717e4493f37f80fde6f4e95c0f435eb1acfe` | - | `3c.3` | unchanged | Sole parent `01636ee486f4a6f20fb36149bcc17f100aa9b973`; complete Markdown diff, heading, relative-link, zoom-wording, A4-history, UTF-8/LF/final-LF/trailing-whitespace, and Git static checks passed; runtime gates intentionally omitted—not passed. | governance/docs-only; no runtime/product/test/config/API/schema/provider/analyzer/evidence/storage/privacy/tag/Release/PR change; Phase 5B unapproved |
| Maintenance — Manual Intake Suite Timing Stabilization | 2026-07-17 | test-only | Stabilized Manual Intake suite timing by splitting one combined filter-focus scenario into two independent tests and setting one explicit 30-second suite timeout. | `f0107111299816335ce82bde8dc8ece567707ffe` | - | `3c.3` | unchanged | `48/48 × 5` consecutive exact file runs, `176/176 × 3` consecutive default-parallel full frontend suites, frontend typecheck/build, Ruff format/lint, mypy over 37 source files, 318/318 pytest, and static UTF-8/LF/final-LF/diff checks passed. | test-only; no runtime/API/schema/provider/analyzer/evidence/storage/report/export or Environment behavior change; no PR/tag/Release action |
| Maintenance — Codex Environment Manual Action Root Resolution Hardening | 2026-07-18 | governance | Unified safe worktree-root resolution across five manual Actions, allowing repository-root CWD fallback only when `CODEX_WORKTREE_PATH` is blank while leaving lifecycle scripts unchanged. | `ef998b8f7028c575cccc64392e7efdcee8f6b817` | - | `3c.3` | unchanged | Static/TOML/encoding checks, the root-resolution matrix, exact Python/frontend/server/service/Cleanup bodies, and service health passed. Automatic Setup, actual Action UI, real terminal Ctrl+C, and automatic Cleanup were blocked or not independently verified under a user-approved one-time exception because Codex App workspace, terminal, branch, and lifecycle routing diverged. | config-only: five manual Actions; Setup/Cleanup/Services unchanged; no product/runtime/API/schema/provider/analyzer/evidence/storage/privacy/tag/Release/PR change |
| Maintenance — Codex Windows Environment Hardening | 2026-07-17 | governance | Hardened worktree-local Codex Windows Setup, quality, FastAPI/React acceptance, service-check, and Cleanup Actions without changing product behavior. | `5a85baa468b6451cee5ec3ff7269873ae55c77b3` | - | `3c.3` | unchanged | Clean-worktree Setup/editable/import, Ruff, mypy over 37 files, 318 Python tests, frontend typecheck, 176 frontend tests, build, 8011/5173 backend/frontend/proxy health, and Cleanup exact-body passed. | config-only: `.codex/environments/environment.toml`; no runtime/API/schema/provider/analyzer/evidence/storage/privacy/tag/Release/PR change |
| Maintenance — Codex Environment Repository Workflow Governance | 2026-07-17 | governance | Established the tracked Codex Environment repository workflow, proportional verification, explicitly authorized config-only validation, and fresh-worktree acceptance. | `48e4e6bb005467b6f9f0ba51b1d68d672522ad79` | - | `3c.3` | unchanged | Complete diff, UTF-8/BOM/LF/final-LF/trailing-whitespace, TOML parse, secret/machine-path, and Git checks passed; runtime gates intentionally omitted—not passed. | governance-only: `AGENTS.md` implementation; no product/runtime/API/storage/schema/provider/analyzer/evidence/privacy/tag/Release/PR change; A3B unapproved |
| Maintenance — Windows Vitest Four-Worker Verification Contract | 2026-07-18 | governance | Bounded the Windows canonical full Vitest suite at four workers in the contributor contract and Frontend quality Action without changing test semantics. | `9ba4b91fdf05656d42fa6dd1c30ad6156a203c00` | - | `3c.3` | unchanged | Three current-worktree 176/176 runs, exact Action body 176/176, and a four-worker 5/5 sample passed; primary typecheck first exposed a missing lockfile-declared local dependency, unchanged lockfile rehydration restored it, and typecheck passed; the first post-merge suite timed out at 175/176, then the single authorized unchanged retry passed 176/176 in 95.17 seconds; build, Ruff, mypy over 37 files, 318 pytest tests, and static checks passed. | Windows verification-only; package/lockfile, dependency versions, Vitest config/pool/file parallelism/timeouts/retry, non-Windows behavior, and product/API/schema/provider/analyzer/evidence/storage/report contracts unchanged; five Environment lifecycle surfaces not independently verified; A4 uncommitted/unmerged; no PR/tag/Release action |

## Original MVP planning context

The following material preserves the approved 2026-06-22 planning intent. It is
historical context, not standing approval for persistence expansion, source
collection, backend/API expansion, deployment, provider/analyzer changes, or
other deferred work.

### Primary user and job

The intended user was a game product, publishing, or market analyst evaluating
a game concept or existing title. They needed a concise, defensible brief
without manually reconciling competitor facts, player feedback, and regional
context.

### Proposed MVP workflow

1. Create an analysis project and enter target game/concept, market, platforms,
   genre, audience, and business question.
2. Add competitor records and bounded player reviews or research notes through
   CSV and text.
3. Validate and normalize inputs while preserving source labels and URLs.
4. Produce competitor positioning, player themes, opportunities/risks, bounded
   recommendations, and an executive summary with evidence links.
5. Review evidence and export Markdown plus reproducible JSON.

### Initial boundaries

The plan included one local user, local project storage, manual CSV/TXT input, a
single configurable provider behind an interface, deterministic preprocessing,
schema-validated output, evidence citations, Streamlit, an optional thin CLI,
sample data, tests, and Markdown/JSON export.

The plan deferred autonomous crawling or scraping, paid data integrations,
multi-user auth and cloud sync, queues and notifications, vector databases and
general RAG infrastructure, fine-tuning and multilingual evaluation, PDF/slide
export, interactive dashboards, production deployment, and statistically
representative market-sizing claims from small datasets.

Those initial inclusions were a plan, not blanket approval. Current implemented
state must be read from `PROJECT_HANDOFF.md`.

### Initial success criteria

- A new user could run the bundled demo in under five minutes after setup.
- Substantive recommendations would contain inspectable evidence or be labeled
  as inference.
- CLI and UI would reuse the same normalized input and service path.
- Missing credentials, malformed input, empty data, and provider failures would
  produce actionable errors without losing project data.
- Core normalization, schemas, evidence mapping, and report assembly would be
  covered offline.

### Modular-monolith rationale

The proposed architecture kept domain and analysis logic independent of
Streamlit. Delivery layers would remain thin over one application service.
Ingestion, normalization, analyzers, provider adapters, report rendering, and
storage would have typed boundaries. Empty scaffolding was not authorized before
an approved slice required it.

This rationale remains visible in the current modular monolith, but the current
module tree and runtime surfaces are authoritative only in
`PROJECT_HANDOFF.md` and `docs/architecture.md`.

### Initial dependency philosophy

The plan favored Python 3.12, Streamlit, Pydantic/settings, one official provider
SDK, Typer or a similarly thin CLI, pandas only if justified, Jinja2, and narrow
retry handling. Development tools included pytest, coverage/mocking support,
ruff, mypy, and pre-commit.

It explicitly rejected adopting LangChain/LlamaIndex, a vector database,
SQLAlchemy, a web framework, or orchestration infrastructure without a
demonstrated requirement. Later approved slices could and did alter concrete
dependencies; this paragraph is historical philosophy, not the current lockfile
or dependency authority.

### Original implementation sequence

1. Record architecture decisions and bootstrap packaging.
2. Define data contracts.
3. Build deterministic ingestion and stable evidence IDs.
4. Establish a fake-first provider boundary.
5. Deliver one end-to-end input-to-cited-Markdown slice in Streamlit.
6. Add local persistence and JSON export when separately approved.
7. Add feedback themes, recommendations, and localization-related analysis only
   through bounded approved slices.
8. Add a thin CLI over the shared service.
9. Add demo data, error UX, and safe observability.

### Approved MVP decisions

1. Start with a mock provider so Phase 1 runs without credentials.
2. Local JSON/filesystem persistence was acceptable in principle, subject to
   bounded implementation approval.
3. Pasted/imported CSV and TXT were sufficient; no live collection.
4. Markdown plus JSON satisfied the MVP deliverable.
5. The primary demo analyzed an existing game.
6. CLI was optional for Phase 1; runnable Streamlit was prioritized.
7. The first slice was limited to sample inputs, normalization/evidence IDs,
   mock cited competitor summary, Streamlit rendering, and Markdown export.

## Historical verification notes

- Milestone rows intentionally omit full merge/push transcripts and temporary
  branch-local states.
- Verification summaries are compact records from the former authority docs and
  Git history; they are not claims that those commands were rerun for this
  historical consolidation.
- Public schema evolved through `2b.1`, `2e.1`, `2j.1`, `2k.1`, `2l.1`,
  `2m.1`, `3c.1`, `3c.2`, and `3c.3`. Current schema is `3c.3`.
- Mock remained the default as OpenAI stayed optional and competitor-summary
  only.
- Accepted evidence remained normalized `cmp-*` / `fb-*`; `source_register`
  remained source metadata grouping and `evidence_audit` citation coverage.
- Windows verification later standardized widened execution for known
  Vitest/Vite spawn, pytest temp, mypy cache, and TypeScript build-info
  restrictions.
- C10B v2 preserved unchanged backend, export, provider, analyzer, evidence,
  persistence, and tag boundaries. It passed 54 frontend tests across five
  files and the full Python regression. The user, not Codex, performed the
  successful real-browser Custom smoke.
