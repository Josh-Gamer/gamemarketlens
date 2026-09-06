# Maintenance — jsdom Test Dependency Chain Upgrade

Date: 2026-09-06

## Decision and authorized scope

Both workspaces now declare the exact development dependency `jsdom: 27.4.0`. The complete lock graphs and actual installed trees contain no `whatwg-encoding`. The separately user-approved frontend Browserslist security repair selects the first patched version, 4.28.7. Production source and configuration are unchanged, and all three production/acceptance build inventories are byte-identical to baseline. This upgrades the test runtime; it does not assert that jsdom semantics are unchanged.

The original approved five-path maintenance scope was extended by the user's explicit approval to repair the high-severity report and subsequent instruction to continue until repaired. That extension covers the four-node Browserslist security closure and the minimal correction of a real baseline focus assertion race in `frontend/src/CustomAnalysis.test.tsx`. After concrete local timeouts were reproduced, the user separately allowed relaxing those specific waits because the local machine is slow. This adds five case-specific deadlines in that same file and one navigation wait in `frontend/src/ManualIntakeCandidateFind.test.tsx`. The expected material scope is therefore **seven paths**, not the original five: two manifests, two npm-owned locks, those two test files, and this new record. Status remains exactly `PROJECT_HANDOFF.md` plus `docs/history/milestone_history.md`; the aggregate is **nine unique paths**. The assertion still requires the same heading to receive focus; it now waits for the React focus effect after the lazy destination appears. All behavior assertions and snapshots remain. Only the six explicitly documented local wait/deadline values changed; global and suite defaults, workers, pool, retry, reporter and configuration files remain unchanged.

This is bounded development/test dependency maintenance with offline runtime acceptance, zero business-source change, zero authentication/IaC implementation and zero live provider acceptance. It is not Release-qualified and receives no authentication phase number. No jsdom 28/29/30 selection, `@types/jsdom` upgrade, direct `@exodus/bytes` dependency, override, alias, test-environment replacement, broad framework update, `audit fix`, force option or manual `node_modules` change was made.

## Starting authority and bounded G17X closure

| Object | Full identity |
| --- | --- |
| Starting B | `758ecdf889e695bbeeaf986526e6decca145c586` |
| B title | `docs: record Phase 6G-G17X push status` |
| B tree | `c785c259328f36a20430ed4a1afaf84d6926cb13` |
| B sole parent / G17X material | `389d8d509daa35c345a7f6d2285759f4aca10a8a` |
| G17X material title | `docs: freeze Auth0 IaC and secret-state contract` |
| G17X material tree | `17ea32334ed2a718055353f50d9ea1c0d6568620` |
| G17X material sole parent | `b2bcab0c3240228d168a9a757a688d32626923fc` |

Native Git objects and GitHub read-back independently matched these identities. G17X material is four paths, 910 additions / zero deletions; its status is two paths, 149 additions / two deletions; aggregate is two linear commits, six paths, 1,059 additions / two deletions. Initial native `main`, `origin/main`, `FETCH_HEAD`, direct remote and GitHub authority agreed at B with 0/0 ahead/behind. All 19 actually registered worktrees were checked clean with no operation/lock/branch ownership conflict before the local maintenance branch was created; this is an observed count, not a permanent repository invariant.

The supplied independent review disposition is: **Pass — G17X bounded docs-only/planning-only delivery and reviewed core contract accepted; actual provisioning and executable secret-exclusion proof remain unverified.** That review inspected GitHub authority/diff, the core planning contract and public sources; it did not inspect Windows worktrees or run Terraform, Setup or tests. This maintenance does not redo G17X or implement its successor.

## Version rationale, dependency ownership and security

Primary sources were retrieved on 2026-09-06: [jsdom 27.4.0 release](https://github.com/jsdom/jsdom/releases/tag/27.4.0), [exact jsdom manifest](https://github.com/jsdom/jsdom/blob/v27.4.0/package.json), [27.0.0 changes](https://github.com/jsdom/jsdom/releases/tag/27.0.0), [27.0.1 corrections](https://github.com/jsdom/jsdom/releases/tag/27.0.1), [sniffer 6.0.0 manifest](https://github.com/jsdom/html-encoding-sniffer/blob/v6.0.0/package.json), [whatwg-encoding deprecation](https://github.com/jsdom/whatwg-encoding), [npm install](https://docs.npmjs.com/cli/v11/commands/npm-install/) and [npm audit](https://docs.npmjs.com/cli/v11/commands/npm-audit/). The documentation's v11 URLs are references, not a claim that npm 11 executed; the actual CLI remained npm 10.9.3.

Each workspace previously had both `jsdom 26.1.0 -> whatwg-encoding 3.1.1` and `jsdom 26.1.0 -> html-encoding-sniffer 4.0.0 -> whatwg-encoding 3.1.1`, converging on one installed package per workspace. The downstream chain was `whatwg-encoding -> iconv-lite 0.6.3 -> safer-buffer 2.1.2`. The two Setup deprecation messages were the same package source repeated across two workspaces.

Each workspace now has `jsdom 27.4.0 -> @exodus/bytes 1.15.1` and `jsdom 27.4.0 -> html-encoding-sniffer 6.0.0 -> @exodus/bytes 1.15.1`. Both upstream byte dependencies are normal `^1.6.0` ranges; the actual selected version is 1.15.1, not the preliminary 1.6.0 metadata candidate. Workspace-local module resolution, complete lock-node/edge enumeration, and an independent installed-package scan all agreed. The installed scans inspected 316 frontend and 107 WebExtension package manifests under their own `node_modules`; neither contained `whatwg-encoding`. Shared npm cache contents were not treated as installed dependencies.

Baseline and candidate `npm ls --all --json` both exited zero in each workspace with no invalid, unmet or extraneous dependencies. Actual installed lock-node counts changed from 215 to 222 in frontend and 90 to 97 in WebExtension. Both root declarations remain devDependencies. Every unrelated direct declaration and locked identity remains unchanged, including React, MUI, Emotion, Vite, Vitest, TypeScript and WebExtension `@types/jsdom`. Conservative production reachability retained the same 85 frontend nodes and zero WebExtension package dependencies, with identical name/version/integrity/resolved identities. The production builds below provide separate evidence beyond lockfile `dev` flags.

Both exact jsdom updates were npm-owned `install --save-dev --save-exact jsdom@27.4.0 --package-lock-only --ignore-scripts --no-audit --no-fund` operations in the corresponding workspace. Necessary lock changes were reviewed, not accepted wholesale. The WebExtension manifest's incidental npm field reordering and EOF newline were restored by verified literal edits, leaving only its jsdom value changed.

### Approved high-severity repair

Baseline frontend full audit returned exit 1 for one high-severity affected package, Browserslist 4.28.5, reached through `@babel/helper-compilation-targets` outside the jsdom closure. Two advisories apply: [GHSA-c83g-rgw3-j3cx](https://github.com/advisories/GHSA-c83g-rgw3-j3cx) (CVE-2026-73089, unbounded cache memory exhaustion) and [GHSA-73wf-gq98-2v4g](https://github.com/advisories/GHSA-73wf-gq98-2v4g) (CVE-2026-73088, custom-statistics crash/prototype write). Both identify <=4.28.6 as affected and 4.28.7 as patched; the [4.28.7 release](https://github.com/browserslist/browserslist/releases/tag/4.28.7) confirms those fixes. Retrieval date is 2026-09-06.

After the explicit user scope extension, one named-only npm update used `browserslist --package-lock-only --ignore-scripts --no-audit --no-fund --before=2026-07-21T17:30:55.000Z`. The publication cutoff selected the first fixed 4.28.7 rather than the available 4.28.9. This is the single approved exception to the original maintenance prohibition on npm update; no broad update occurred. The new minimum data ranges require only three further upgrades: baseline-browser-mapping 2.10.42 -> 2.11.0, caniuse-lite 1.0.30001803 -> 1.0.30001806, and electron-to-chromium 1.5.389 -> 1.5.394. Existing node-releases 2.0.51 and update-browserslist-db 1.2.3 already satisfy their minima and are unchanged. [npm 10 update semantics](https://docs.npmjs.com/cli/v10/commands/npm-update/) and [before configuration](https://docs.npmjs.com/cli/v10/using-npm/config/#before) were checked against the actual npm CLI source.

| Audit on 2026-09-06, npm 10.9.3, explicit public registry | Baseline | Candidate |
| --- | --- | --- |
| Frontend full graph | Exit 1; one high affected package, two advisories | Exit 0; zero reports at every severity |
| Frontend production-only | Exit 0; zero reports | Exit 0; zero reports |
| WebExtension full graph | Exit 0; zero reports | Exit 0; zero reports |
| WebExtension production-only | Exit 0; zero reports | Exit 0; zero reports |

Only public package names/versions were sent to registry metadata/advisory endpoints. No npm token, private registry credentials, actual `.env`, private source or report data was read or submitted. A removed deprecation is not vulnerability proof; zero audit findings are a dated registry result, not proof of absolute security or closure of overall Gate 3.

### Placement and peer/engine acceptance

The selected graph's engines were checked package by package against Node 22.23.2, including the stricter `^20.19.0 || ^22.12.0 || >=24.0.0` requirement of jsdom, sniffer and @exodus/bytes. There were zero incompatible installed engines in either graph. Required CSS tokenizer/parser peers resolve to 4.0.0 and css-tree to 3.2.1. The optional canvas ^3 peer is absent without an unmet-dependency error; @exodus/bytes' optional @noble/hashes peer is not added as a root substitute. npm's actual installed-tree health, not only metadata inspection, passed.

Frontend keeps Babel's unrelated root lru-cache 5.1.1. The three jsdom-closure consumers have nested lru-cache 11.5.2; WebExtension deduplicates those consumers to root 11.5.2. Frontend replaces its root parse5/entities with 8.0.1/8.0.0. WebExtension keeps root parse5 7.3.0/entities 6.0.1 for unchanged @types/jsdom and adds jsdom-local 8.0.1/8.0.0. Both retain root whatwg-mimetype 4.0.0 for jsdom and add data-urls-local 5.0.0. These are explained dependency-range/placement changes, not unrelated production upgrades.


### frontend lock-node delta

40 changed lock paths. Paths below are relative to this workspace.

| Path | Before | After | Reason |
| --- | --- | --- | --- |
| `node_modules/@asamuzakjp/css-color` | 3.2.0 | 4.1.2 | New cssstyle color-processing closure. |
| `node_modules/@asamuzakjp/css-color/node_modules/lru-cache` | 10.4.3 | 11.5.2 | New css-color, cssstyle and selector cache ranges; placement explained below. |
| `node_modules/@csstools/color-helpers` | 5.1.0 | 6.1.1 | Required by the new color-parser peer/dependency closure. |
| `node_modules/@csstools/css-calc` | 2.1.4 | 3.3.0 | New color-processing dependency range. |
| `node_modules/@csstools/css-color-parser` | 3.1.0 | 4.2.2 | New css-color dependency range. |
| `node_modules/@csstools/css-parser-algorithms` | 3.0.5 | 4.0.0 | New CSS parser peer/dependency ranges. |
| `node_modules/@csstools/css-tokenizer` | 3.0.4 | 4.0.0 | New CSS tokenizer peer/dependency ranges. |
| `node_modules/baseline-browser-mapping` | 2.10.42 | 2.11.0 | Browserslist 4.28.7 requires ^2.10.44; old 2.10.42 is insufficient. |
| `node_modules/browserslist` | 4.28.5 | 4.28.7 | Separately user-approved security repair to first patched 4.28.7. |
| `node_modules/caniuse-lite` | 1.0.30001803 | 1.0.30001806 | Browserslist 4.28.7 requires ^1.0.30001806; old data is insufficient. |
| `node_modules/cssstyle` | 4.6.0 | 5.3.7 | jsdom 27.4.0 CSSStyleDeclaration dependency range. |
| `node_modules/data-urls` | 5.0.0 | 6.0.1 | jsdom 27.4.0 data URL dependency range. |
| `node_modules/electron-to-chromium` | 1.5.389 | 1.5.394 | Browserslist 4.28.7 requires ^1.5.393; old 1.5.389 is insufficient. |
| `node_modules/entities` | 6.0.1 | 8.0.0 | parse5 8 dependency; separate 6.x branch retained where still required. |
| `node_modules/html-encoding-sniffer` | 4.0.0 | 6.0.0 | jsdom 27.4.0 requires ^6.0.0; switches byte decoding to @exodus/bytes. |
| `node_modules/iconv-lite` | 0.6.3 | removed | Removed with its only whatwg-encoding consumer. |
| `node_modules/jsdom` | 26.1.0 | 27.4.0 | Exact approved 27.4.0 test-runtime target. |
| `node_modules/nwsapi` | 2.2.24 | removed | Old jsdom selector dependency removed. |
| `node_modules/parse5` | 7.3.0 | 8.0.1 | jsdom requires ^8.0.0; WebExtension @types/jsdom retains its separate 7.x branch. |
| `node_modules/rrweb-cssom` | 0.8.0 | removed | Old jsdom/cssstyle CSSOM dependency removed. |
| `node_modules/safer-buffer` | 2.1.2 | removed | Removed with iconv-lite. |
| `node_modules/tldts` | 6.1.86 | 7.4.11 | tough-cookie 6 public-suffix dependency. |
| `node_modules/tldts-core` | 6.1.86 | 7.4.11 | tldts matched core dependency. |
| `node_modules/tough-cookie` | 5.1.2 | 6.0.2 | jsdom 27.4.0 cookie dependency range. |
| `node_modules/tr46` | 5.1.1 | 6.0.0 | whatwg-url 15 dependency. |
| `node_modules/webidl-conversions` | 7.0.0 | 8.0.1 | jsdom/whatwg-url updated Web IDL dependency range. |
| `node_modules/whatwg-encoding` | 3.1.1 | removed | Removed after both incoming jsdom/sniffer edges disappear. |
| `node_modules/whatwg-url` | 14.2.0 | 15.1.0 | jsdom 27.4.0 URL dependency range. |
| `node_modules/@acemir/cssom` | absent | 0.9.31 | Replacement CSSOM dependency used by the new jsdom/cssstyle closure. |
| `node_modules/@asamuzakjp/dom-selector` | absent | 6.8.1 | New jsdom selector engine. |
| `node_modules/@asamuzakjp/dom-selector/node_modules/lru-cache` | absent | 11.5.2 | New css-color, cssstyle and selector cache ranges; placement explained below. |
| `node_modules/@asamuzakjp/nwsapi` | absent | 2.3.9 | Selector-engine dependency of @asamuzakjp/dom-selector. |
| `node_modules/@csstools/css-syntax-patches-for-csstree` | absent | 1.1.12 | Required by new cssstyle parsing. |
| `node_modules/@exodus/bytes` | absent | 1.15.1 | Normal ^1.6.0 dependency of jsdom and sniffer; no root dependency or override. |
| `node_modules/bidi-js` | absent | 1.0.3 | New selector-engine bidirectional-text dependency. |
| `node_modules/css-tree` | absent | 3.2.1 | Required by new cssstyle/selector parsing. |
| `node_modules/cssstyle/node_modules/lru-cache` | absent | 11.5.2 | New css-color, cssstyle and selector cache ranges; placement explained below. |
| `node_modules/data-urls/node_modules/whatwg-mimetype` | absent | 5.0.0 | data-urls 6 requires ^5.0.0; jsdom root 4.0.0 remains. |
| `node_modules/mdn-data` | absent | 2.27.1 | css-tree data dependency. |
| `node_modules/require-from-string` | absent | 2.0.2 | bidi-js dependency. |

### webextension lock-node delta

34 changed lock paths. Paths below are relative to this workspace.

| Path | Before | After | Reason |
| --- | --- | --- | --- |
| `node_modules/@asamuzakjp/css-color` | 3.2.0 | 4.1.2 | New cssstyle color-processing closure. |
| `node_modules/@csstools/color-helpers` | 5.1.0 | 6.1.1 | Required by the new color-parser peer/dependency closure. |
| `node_modules/@csstools/css-calc` | 2.1.4 | 3.3.0 | New color-processing dependency range. |
| `node_modules/@csstools/css-color-parser` | 3.1.0 | 4.2.2 | New css-color dependency range. |
| `node_modules/@csstools/css-parser-algorithms` | 3.0.5 | 4.0.0 | New CSS parser peer/dependency ranges. |
| `node_modules/@csstools/css-tokenizer` | 3.0.4 | 4.0.0 | New CSS tokenizer peer/dependency ranges. |
| `node_modules/cssstyle` | 4.6.0 | 5.3.7 | jsdom 27.4.0 CSSStyleDeclaration dependency range. |
| `node_modules/data-urls` | 5.0.0 | 6.0.1 | jsdom 27.4.0 data URL dependency range. |
| `node_modules/html-encoding-sniffer` | 4.0.0 | 6.0.0 | jsdom 27.4.0 requires ^6.0.0; switches byte decoding to @exodus/bytes. |
| `node_modules/iconv-lite` | 0.6.3 | removed | Removed with its only whatwg-encoding consumer. |
| `node_modules/jsdom` | 26.1.0 | 27.4.0 | Exact approved 27.4.0 test-runtime target. |
| `node_modules/lru-cache` | 10.4.3 | 11.5.2 | New css-color, cssstyle and selector cache ranges; placement explained below. |
| `node_modules/nwsapi` | 2.2.24 | removed | Old jsdom selector dependency removed. |
| `node_modules/rrweb-cssom` | 0.8.0 | removed | Old jsdom/cssstyle CSSOM dependency removed. |
| `node_modules/safer-buffer` | 2.1.2 | removed | Removed with iconv-lite. |
| `node_modules/tldts` | 6.1.86 | 7.4.11 | tough-cookie 6 public-suffix dependency. |
| `node_modules/tldts-core` | 6.1.86 | 7.4.11 | tldts matched core dependency. |
| `node_modules/tough-cookie` | 5.1.2 | 6.0.2 | jsdom 27.4.0 cookie dependency range. |
| `node_modules/tr46` | 5.1.1 | 6.0.0 | whatwg-url 15 dependency. |
| `node_modules/webidl-conversions` | 7.0.0 | 8.0.1 | jsdom/whatwg-url updated Web IDL dependency range. |
| `node_modules/whatwg-encoding` | 3.1.1 | removed | Removed after both incoming jsdom/sniffer edges disappear. |
| `node_modules/whatwg-url` | 14.2.0 | 15.1.0 | jsdom 27.4.0 URL dependency range. |
| `node_modules/@acemir/cssom` | absent | 0.9.31 | Replacement CSSOM dependency used by the new jsdom/cssstyle closure. |
| `node_modules/@asamuzakjp/dom-selector` | absent | 6.8.1 | New jsdom selector engine. |
| `node_modules/@asamuzakjp/nwsapi` | absent | 2.3.9 | Selector-engine dependency of @asamuzakjp/dom-selector. |
| `node_modules/@csstools/css-syntax-patches-for-csstree` | absent | 1.1.12 | Required by new cssstyle parsing. |
| `node_modules/@exodus/bytes` | absent | 1.15.1 | Normal ^1.6.0 dependency of jsdom and sniffer; no root dependency or override. |
| `node_modules/bidi-js` | absent | 1.0.3 | New selector-engine bidirectional-text dependency. |
| `node_modules/css-tree` | absent | 3.2.1 | Required by new cssstyle/selector parsing. |
| `node_modules/data-urls/node_modules/whatwg-mimetype` | absent | 5.0.0 | data-urls 6 requires ^5.0.0; jsdom root 4.0.0 remains. |
| `node_modules/jsdom/node_modules/entities` | absent | 8.0.0 | parse5 8 dependency; separate 6.x branch retained where still required. |
| `node_modules/jsdom/node_modules/parse5` | absent | 8.0.1 | jsdom requires ^8.0.0; WebExtension @types/jsdom retains its separate 7.x branch. |
| `node_modules/mdn-data` | absent | 2.27.1 | css-tree data dependency. |
| `node_modules/require-from-string` | absent | 2.0.2 | bidi-js dependency. |

### Exact new or changed package integrities

All 33 distinct selected name/version pairs below matched the public registry's exact-version tarball and integrity metadata on 2026-09-06. Duplicate placements share an integrity. Registry metadata advertised 14 provenance references; these references were inspected, not independently cryptographically verified. No selected metadata reported deprecation, and the exact changed-closure advisory response was empty.

| Package | Selected version | Registry / lock integrity |
| --- | --- | --- |
| `@acemir/cssom` | 0.9.31 | `sha512-ZnR3GSaH+/vJ0YlHau21FjfLYjMpYVIzTD8M8vIEQvIGxeOXyXdzCI140rrCY862p/C/BbzWsjc1dgnM9mkoTA==` |
| `@asamuzakjp/css-color` | 4.1.2 | `sha512-NfBUvBaYgKIuq6E/RBLY1m0IohzNHAYyaJGuTK79Z23uNwmz2jl1mPsC5ZxCCxylinKhT1Amn5oNTlx1wN8cQg==` |
| `@asamuzakjp/dom-selector` | 6.8.1 | `sha512-MvRz1nCqW0fsy8Qz4dnLIvhOlMzqDVBabZx6lH+YywFDdjXhMY37SmpV1XFX3JzG5GWHn63j6HX6QPr3lZXHvQ==` |
| `@asamuzakjp/nwsapi` | 2.3.9 | `sha512-n8GuYSrI9bF7FFZ/SjhwevlHc8xaVlb/7HmHelnc/PZXBD2ZR49NnN9sMMuDdEGPeeRQ5d0hqlSlEpgCX3Wl0Q==` |
| `@csstools/color-helpers` | 6.1.1 | `sha512-gLNsunvwf3mCi5u5o46/Z/JcJMnhbHSaZ69rkgPzNM3J4s8hWwpPUQB6/tt0EDFyCiWzxANlx+2LJwpYj4zS1w==` |
| `@csstools/css-calc` | 3.3.0 | `sha512-c5ihYsPkdG6JCkU2zTMm4+k6r7RXuGxtWYhu5DHMIiF1FHzrfmHL5so11AoFpUv/tu61xfcmT4AmKoFfMPoqdQ==` |
| `@csstools/css-color-parser` | 4.2.2 | `sha512-3QKjR/vxyjcSXBLgb6lP0S3MGdvwbmqSsvLPbYdVORqPDc8FX1HAJ0Spk38bxaRXgvENTA47tlhhbb5Z2e8hEg==` |
| `@csstools/css-parser-algorithms` | 4.0.0 | `sha512-+B87qS7fIG3L5h3qwJ/IFbjoVoOe/bpOdh9hAjXbvx0o8ImEmUsGXN0inFOnk2ChCFgqkkGFQ+TpM5rbhkKe4w==` |
| `@csstools/css-syntax-patches-for-csstree` | 1.1.12 | `sha512-3vLQK+dXxhBMR2Wx99PTCifE+vHtW2ndZWyla8yK813ev6oGhyn8Lja8jCyGAWTJ+LEYZK7EVtJxrDj8ztevJw==` |
| `@csstools/css-tokenizer` | 4.0.0 | `sha512-QxULHAm7cNu72w97JUNCBFODFaXpbDg+dP8b/oWFAZ2MTRppA3U00Y2L1HqaS4J6yBqxwa/Y3nMBaxVKbB/NsA==` |
| `@exodus/bytes` | 1.15.1 | `sha512-S6mL0yNB/Abt9Ei4tq8gDhcczc4S3+vQ4ra7vxnAf+YHC02srtqxKKZghx2Dq6p0e66THKwR6r8N6P95wEty7Q==` |
| `baseline-browser-mapping` | 2.11.0 | `sha512-oCu2wfipvX3AePSgmOuKkIywOu+8n9psz7hXYmk56ghpu3+7KzNIBopaOs4c9BrtdnTtW30unG9GTfHo7EwERQ==` |
| `bidi-js` | 1.0.3 | `sha512-RKshQI1R3YQ+n9YJz2QQ147P66ELpa1FQEg20Dk8oW9t2KgLbpDLLp9aGZ7y8WHSshDknG0bknqGw5/tyCs5tw==` |
| `browserslist` | 4.28.7 | `sha512-JxV13hNrFxqjOc8alRbq9dK1MM79NEXYpma2B2J4wAtpWS5zIEIKqWPGCl7N4o7Uc7B7itylh7SuDujATRyyTw==` |
| `caniuse-lite` | 1.0.30001806 | `sha512-72Cuvd95zbSYPKq6Fhg8eDJRlzgWDf7/mtoZv6Qe/DYNCEBdNxoA3+rZAU2ZhGCpZlns3EssFavaZomckT5Uuw==` |
| `css-tree` | 3.2.1 | `sha512-X7sjQzceUhu1u7Y/ylrRZFU2FS6LRiFVp6rKLPg23y3x3c3DOKAwuXGDp+PAGjh6CSnCjYeAul8pcT8bAl+lSA==` |
| `cssstyle` | 5.3.7 | `sha512-7D2EPVltRrsTkhpQmksIu+LxeWAIEk6wRDMJ1qljlv+CKHJM+cJLlfhWIzNA44eAsHXSNe3+vO6DW1yCYx8SuQ==` |
| `data-urls` | 6.0.1 | `sha512-euIQENZg6x8mj3fO6o9+fOW8MimUI4PpD/fZBhJfeioZVy9TUpM4UY7KjQNVZFlqwJ0UdzRDzkycB997HEq1BQ==` |
| `electron-to-chromium` | 1.5.394 | `sha512-Wmt2Gm0o8JWBuGgmc4XZ0u9s1RaCRqhxP47phplmfg04+qypTUurpeJGP45A7Fhv7jdrrVH44PLlR9qXo37cVQ==` |
| `entities` | 8.0.0 | `sha512-zwfzJecQ/Uej6tusMqwAqU/6KL2XaB2VZ2Jg54Je6ahNBGNH6Ek6g3jjNCF0fG9EWQKGZNddNjU5F1ZQn/sBnA==` |
| `html-encoding-sniffer` | 6.0.0 | `sha512-CV9TW3Y3f8/wT0BRFc1/KAVQ3TUHiXmaAb6VW9vtiMFf7SLoMd1PdAc4W3KFOFETBJUb90KatHqlsZMWV+R9Gg==` |
| `jsdom` | 27.4.0 | `sha512-mjzqwWRD9Y1J1KUi7W97Gja1bwOOM5Ug0EZ6UDK3xS7j7mndrkwozHtSblfomlzyB4NepioNt+B2sOSzczVgtQ==` |
| `lru-cache` | 11.5.2 | `sha512-4pfM1Ff0x50o0tQwb5ucw/RzNyD0/YJME6IVcStalZuMWxdt3sR3huStTtxz4PUmvZfRguvDejasvQ2kifR11g==` |
| `mdn-data` | 2.27.1 | `sha512-9Yubnt3e8A0OKwxYSXyhLymGW4sCufcLG6VdiDdUGVkPhpqLxlvP5vl1983gQjJl3tqbrM731mjaZaP68AgosQ==` |
| `parse5` | 8.0.1 | `sha512-z1e/HMG90obSGeidlli3hj7cbocou0/wa5HacvI3ASx34PecNjNQeaHNo5WIZpWofN9kgkqV1q5YvXe3F0FoPw==` |
| `require-from-string` | 2.0.2 | `sha512-Xf0nWe6RseziFMu+Ap9biiUbmplq6S9/p+7w7YXP/JBHhrUDDUhwa+vANyubuqfZWTveU//DYVGsDG7RKL/vEw==` |
| `tldts` | 7.4.11 | `sha512-aBiNayCfTQxuIJBm06M+xR14cYaYlDlSXZbgsnKzKNxDKUVq7KFwTjwBSsb7m9Y5xO8WfPnBc63WaYFMTGlvqw==` |
| `tldts-core` | 7.4.11 | `sha512-CW3WN2rIIE/Of21mulhgnGOwoDyEFNygyIBOONSdyAuSATgMMUCpLeUlB+E8sAwA5xRV9hYPl+kyZ9citHCaKg==` |
| `tough-cookie` | 6.0.2 | `sha512-exgYmnmL/sJpR3upZfXG5PoatXQii55xAiXGXzY+sROLZ/Y+SLcp9PgJNI9Vz37HpQ74WvDcLT8eqm+kV3FzrA==` |
| `tr46` | 6.0.0 | `sha512-bLVMLPtstlZ4iMQHpFHTR7GAGj2jxi8Dg0s2h2MafAE4uSWF98FC/3MomU51iQAMf8/qDUbKWf5GxuvvVcXEhw==` |
| `webidl-conversions` | 8.0.1 | `sha512-BMhLD/Sw+GbJC21C/UgyaZX41nPt8bUTg+jWyDeg7e7YN4xOM05YPSIXceACnXVtqyEw/LMClUQMtMZ+PGGpqQ==` |
| `whatwg-mimetype` | 5.0.0 | `sha512-sXcNcHOC51uPGF0P/D4NVtrkjSU2fNsm9iog4ZvZJsL3rjoDAzXZhkm2MWt1y+PUdggKAYVoMAIYcs78wJ51Cw==` |
| `whatwg-url` | 15.1.0 | `sha512-2ytDk0kiEj/yu90JOAp44PVPUkO9+jVhyf+SybKlRHSDlvOOZhdPIrr7xTH64l4WixO2cP+wQIcgujkGBPPz6g==` |


### Baseline byte-decoding identities

Both workspaces had the following exact baseline integrity values, retained here to make the old chain independently identifiable:

| Package/version | Baseline integrity |
| --- | --- |
| jsdom 26.1.0 | `sha512-Cvc9WUhxSMEo4McES3P7oK3QaXldCfNWp7pl2NNeiIFlCoLr3kfq9kb1fxftiwk1FLV7CvpvDfonxtzUDeSOPg==` |
| html-encoding-sniffer 4.0.0 | `sha512-Y22oTqIU4uuPgEemfz7NDJz6OeKf12Lsu+QC+s3BVpda64lTiMYCyGwg5ki4vFxkMwQdeZDl2adZoqUgdFuTgQ==` |
| whatwg-encoding 3.1.1 | `sha512-6qN4hJdMwfYBtE3YBTTHhoeuUrDBPZmbQaxWAqSALV/MeEnR5z1xd8UKud2RAkFoPkmB+hli1TZSnyi84xz1vQ==` |

## Toolchain, hydration and interpreter authority

Baseline and candidate used the same verified official Windows x64 standalone Node **22.23.2**, SHA-256 `0d0f5e39f9f3d9587bc19f73eab3c2c9c4903fd02d6dbf9c853dd81b3d95fad4`. The binary matched the [official release](https://nodejs.org/en/blog/release/v22.23.2) and [official checksums](https://nodejs.org/dist/v22.23.2/SHASUMS256.txt), retrieved 2026-09-06. Existing npm **10.9.3** was called through its exact verified CLI using that binary; script environment inspection confirmed the same Node executable. Its Node engine range is compatible. A task-local npm shim served the unchanged Setup body; system Node, nvm selection, persistent PATH, registry and permissions were unchanged.

The unchanged tracked Windows Setup body was structurally extracted from `.codex/environments/environment.toml`: 23,729 bytes, SHA-256 `9cf8121318d71cebf1e8a7533f6b77c019b77831c94cd448010a6c019010b0a4`. Accepted baseline and final executions each exited zero. This was explicitly task-authorized manual execution of the exact body, **not** proof of automatic UI/lifecycle dispatch. The original Setup owns all Python hydration and `npm ci`; no substitute installation or node_modules deletion workflow was used. No concurrent input edit occurred during Setup.

The final interpreter is the current worktree's `backend/.venv/Scripts/python.exe`, Python **3.13.11**, pip **25.3**. Executable, source import, site-packages, distribution and editable `direct_url.json` identities matched this worktree. Exact absolute executable paths are retained in task-local evidence; machine-specific paths are not portable repository authority. Task-child environments were allowlisted, omitted NODE_OPTIONS/NODE_PATH and ambient provider configuration, and used empty task-owned npm user/global configuration with explicit public registries. No User/Machine or unrelated Process configuration was changed.

Final schema-2 Setup marker read-back matched Python major/minor 3.13, the actual normalized worktree root, and all six final input hashes. The normalized-root digest was `39adf613be271f3eb89693c9e72ef1f5dd72b3ce19591fdc706dcac0d33f5011`; it is execution evidence, not a reusable setup token.

| Marker input | SHA-256 |
| --- | --- |
| backend/pyproject.toml | `cdd140a3902903927d09d5f1bb699e0ac2dd37acf7595703983303d47997b11d` |
| backend/README.md | `6532f80fcc722c9e5afb3d1bb5cc365a4fa93d1a74ff41cc6f5185cc0d95ed51` |
| frontend/package.json | `4b922405f95cdea4bbcc74e7be6d90bf8ceff0ddedba76acb706d30cf0c6d753` |
| frontend/package-lock.json | `dbf5355545e6206b3705c4b22c29b4aea3d11f8c330d86198e5d89dc80f7046c` |
| webextension/package.json | `eb3236039095a50c8b589ddd74d13ec8a61e3c8d4463f7c9b78b54cb4b445ede` |
| webextension/package-lock.json | `29900c31048b84c3428753708e3ddd2be0097c28a21ba85d75528ebeac1b2fa0` |

## Compatibility and verification results

Existing owners were inspected before the upgrade: frontend manifest/lock, Vite config and test setup; actual WebExtension Vite/Vitest configuration and bridge, capture, parserParity, fixtureParity and popup tests; backend README and Environment contract. The review covered DOM parsing, actual TextEncoder/typed-array usage, getComputedStyle/grid assertions, role queries, dialog/focus behavior and pointer/mouse interactions. No dedicated VirtualConsole API consumer or new cookie/localhost semantic probe was added; full existing suites and the bounded encoding probes are the executed coverage, not universal browser compatibility evidence.

jsdom's major-version release notes describe PointerEvent click behavior, CSS selector/style changes, computed/system colors, VirtualConsole changes and localhost cookie handling. These are test-runtime changes even though production source and output bytes are preserved. The full-suite results below, rather than static review alone, determine acceptance.

| Required Node workspace gate | Baseline | Final candidate |
| --- | --- | --- |
| Frontend typecheck | Pass | Pass |
| Frontend canonical full tests | 53 files: 52 passed / 1 failed; 871 cases: 870 passed / 1 failed; 633.11 s; no skips | 53 files / 871 cases passed; 1,029.54 s; zero failures or skips |
| Frontend focused baseline focus-owner diagnosis | After minimal authorized focus wait, all 55 cases passed in 68.68 s | Focus assertion retained in final full run |
| Frontend production build | Pass; 639 modules | Pass; 639 modules; identical output inventory |
| WebExtension typecheck | Pass | Pass |
| WebExtension canonical full tests | 12 files / 69 cases passed; 2.94 s; no skips | 12 files / 69 cases passed; 3.35 s; no skips |
| WebExtension production build | Pass; 13 modules | Pass; 13 modules; identical output inventory |
| WebExtension acceptance build | Pass; 15 modules | Pass; 15 modules; identical output inventory |
| Workspace-local byte encoding probes | 6/6 cases passed across both workspaces | 6/6 cases passed across both workspaces |

Each byte probe loaded the workspace's own resolved jsdom and supplied actual Buffer bytes for English/Simplified Chinese UTF-8, UTF-8 BOM, and correctly declared Windows-1252 containing `é`. Title, body and attribute values matched expectations. An external ResourceLoader rejected any resource request; actual requests were zero, and all windows were closed. These are synthetic compatibility inputs, not collected game/player evidence.

### Real failures and bounded resolution

The original baseline failed `CustomAnalysis.test.tsx`'s first draft-navigation test at the immediate `Saved work` heading focus assertion: the heading existed while focus was still on `Custom analysis`. This predates the dependency upgrade. `LazyWorkspaceBoundary`'s navigation focus is applied by a React effect; element presence is not effect completion. The baseline race correction binds the same `findByRole` result and then `await waitFor(() => expect(savedWorkHeading).toHaveFocus())`. All draft/raw-content assertions remain. [Testing Library async documentation](https://testing-library.com/docs/dom-testing-library/api-async/) supports this distinction.

The first candidate frontend full run was a real failure: 52 passed / one failed file, 868 passed / three failed cases, 1,026.50 seconds. In `CustomAnalysis.test.tsx`, `does not read File contents, write browser storage, or call unapproved endpoints` exceeded 25,000 ms; `keeps Custom file selection unread while explicit Manual Intake Import reads once` exceeded 15,000 ms; `cancels without loss, then atomically replaces a completed draft and requires a fresh preview` exceeded 45,000 ms. The repaired baseline focus case passed. All other 52 files passed. These failures are retained and not relabeled as outer-wait interruptions.

That run overlapped backend validation. The overlapping clean backend full pytest also failed: 4,987 passed / one failed, 19 warnings, 354.28 seconds. `tests/integration/test_auth0_action_claim_parity.py::test_actual_artifact_syntax_and_node_behavior` exceeded its unchanged ten-second Node child deadline using the correct Node binary. With no frontend Vitest running, that exact test passed in 0.88 seconds, then new isolated clean and hostile complete backend suites passed as recorded below. This supports load interference for that attempt; it does not justify weakening deadlines.

Serial execution alone did not resolve frontend acceptance. A second candidate full run, with no concurrent backend validation, still failed: 51 passed / two failed files, 866 passed / five failed cases, 1,023.38 seconds. Four CustomAnalysis cases exceeded their actual test deadlines: Custom-vs-Manual file reads (15 s), Escape/draft preservation (15 s), completed-draft cancellation/replacement (45 s), and Strict Mode handoff (15 s). `ManualIntakeCandidateFind.test.tsx` failed its process-memory/App-mode continuity case because `openMode`'s `findByRole` for the Custom analysis heading exhausted the default one-second async wait; its 60-second test deadline was not the failure. The remaining 87-case ManualIntakeWorkspace file passed in 1,015.357 seconds. Both full failed attempts remain recorded.

The user then explicitly allowed relaxing the failing local timeouts because the local machine has limited performance. The resulting bounded adaptation is:

| Exact owner/case | Before | After |
| --- | --- | --- |
| CustomAnalysis: File/storage/unapproved-request boundary | 25 s test deadline; exceeded in the first candidate run | 40 s |
| CustomAnalysis: Custom selection unread / Manual import reads once | 15 s inherited test deadline | 30 s case override |
| CustomAnalysis: Escape preserves draft and focus | 15 s inherited test deadline | 30 s case override |
| CustomAnalysis: cancel/confirm completed-draft replacement | 45 s case deadline | 60 s |
| CustomAnalysis: Strict Mode one-time handoff / newest-run fallback | 15 s inherited test deadline | 30 s case override |
| ManualIntakeCandidateFind.openMode: Custom analysis heading | 1 s default findByRole wait | 5 s, matching the adjacent Manual research heading wait |

These are explicit user-approved exceptions to the original no-timeout-change scope; they are not represented as unchanged timing contracts. Every behavior assertion remains, including file-read counts, allowed requests, browser storage exclusion, draft continuity, exact handoff, focus and Strict Mode application. Suite/global deadlines, default workers/pool/file parallelism, isolation, zero retry and reporter remain unchanged. No product code, backend file or configuration file changed.

The final frontend invocation used the same canonical command and checked-in default parallelism, a fresh zero-current-worktree-Vitest preflight and a 35-minute external waiting allowance, with no concurrent backend validator. The complete final run passed all 53 files and 871 cases in 1,029.54 seconds with no skipped tests or unhandled errors; both modified owners passed in full. The frontend build was rerun after the final test edits, and the complete 46-file baseline/candidate byte comparison passed again. Upstream [jsdom issue 3985](https://github.com/jsdom/jsdom/issues/3985), retrieved 2026-09-06, describes MUI/DOM/style performance concerns in another jsdom version; it is contextual evidence, not proof of this exact graph's cause. The [Testing Library ByRole performance guidance](https://testing-library.com/docs/queries/byrole/#performance), [within API](https://testing-library.com/docs/dom-testing-library/api-within/) and installed query implementation were inspected; no query replacement, hidden-element option or diagnostic suppression was introduced.

### Backend and application preservation

All Python commands directly used the verified current-worktree backend interpreter. A fresh external temporary root was resolved from GetTempPath and proven outside all 19 registered worktrees; a UTF-8 without BOM probe write/read/delete and child-directory create/delete passed. mypy caches, clean/hostile pytest basetemps and CLI output roots were distinct. Failed-run artifacts were retained rather than reused as successful evidence.

| Gate | Actual result |
| --- | --- |
| pip check | Pass |
| Ruff format --check . | Pass; 324 files already formatted |
| Ruff check . | Pass |
| mypy src tests | Pass; 302 source files |
| mypy tools/auth0_post_login_action.py | Pass; one file; task-child MYPYPATH=src removed afterward |
| Isolated clean full pytest | Pass; 4,988 tests; 19 warnings; 179.10 s |
| Exact-seven-variable-hostile full pytest | Pass; 4,988 tests; 19 warnings; 181.11 s |
| Corrected clean canonical offline CLI | Pass; 7 paths / 8 files / zero provider calls; 9.14 s |
| Exact-seven-variable-hostile canonical offline CLI | Pass; 7 paths / 8 files / zero provider calls; 9.40 s |
| Absent database setting | 30 API operations / 30 health capabilities; zero engine constructions / connection attempts |
| Synthetic unreachable database setting | 30 API operations / 30 health capabilities; zero engine constructions / connection attempts |

The hostile input set was exactly `GMI_PROVIDER=openai`, `OPENAI_MODEL=synthetic-analysis-model`, `GMI_RESEARCH_REPORT_PROVIDER=openai`, `GMI_RESEARCH_REPORT_OPENAI_MODEL=synthetic-report-model`, `OPENAI_API_KEY=synthetic-not-a-secret`, `GMI_IGDB_CLIENT_ID=synthetic-client`, and `GMI_IGDB_CLIENT_SECRET=synthetic-secret`. These are explicit synthetic values, not retrieved credentials. Collection-early environment removal and DNS/socket/OpenAI construction guards remained active. G17W's actual Node parity owner ran rather than being skipped.

Both CLI runs used `python -m tools.verification.offline_cli_smoke` with fresh external hyphenated UUID roots, not raw CLI commands under ambient configuration. The absent/unreachable probe imported the app under the existing offline guards, blocked/counted SQLAlchemy engine creation and SQLAlchemy/psycopg connection paths, then checked the actual health/API inventory. No live DB, provider or network connection was attempted.

The application remains filesystem-backed at 30/30 with no authentication or PostgreSQL composition. Offline tests preserve `g16b0001 -> g16v0011` / 11 revisions; six business tables, 69 columns, 31 indexes, 25 policies, 13 production functions, 27 ACL groups / 11 auth-runtime EXECUTEs; eight stable roles, five login classes, four Session families; 28 authentication-root exports and five equality owners; accepted Runtime 1–4, G17U and G17W. This is offline preservation, not new real-PostgreSQL acceptance.

## Production build preservation

| Output | Files | Total bytes | Baseline/candidate comparison |
| --- | ---: | ---: | --- |
| frontend/dist | 23 | 1,022,767 | Every relative path, byte length and SHA-256 identical |
| webextension/dist/chromium | 10 | 22,141 | Every relative path, byte length and SHA-256 identical |
| webextension/dist/chromium-test | 13 | 24,847 | Every relative path, byte length and SHA-256 identical |

The 46-file comparison is independent of the production dependency graph check. Module counts and emitted chunk/file names agree. No bundler, asset, route, source or extension-permission change was made. The frontend eager index chunk remains 611.92 kB and emits the same unsuppressed 500 kB Vite size advisory under Maintenance.10B's narrow disposition. No threshold or manual chunking change was used.

### Exact baseline/candidate output inventory

Every row has the same relative path, length and SHA-256 before and after. No extra or missing output files occurred.

#### frontend/dist

| Relative file | Bytes | SHA-256 in both builds |
| --- | ---: | --- |
| `assets/AdvancedToolsEntry-BwWS9f4u.js` | 7029 | `5e980ee1bbc71cb6ef87ad7f858fe1b7d3c7a99d973b536889bcd3866632b2ac` |
| `assets/AnalysisExamplesEntry-1Yd2Rf03.js` | 3887 | `8299e3ef7d3bd128495bd9fd3693d491b3020d40f4b16b55461791b6877c3770` |
| `assets/AutomaticReportTechnicalDemoEntry-CFf5HPRr.js` | 5869 | `a13c9618c6302598c7489bec0d6dd39f6f14c8d7a237079e5993522ff2164d49` |
| `assets/CompletedResultPanel-CBZ3I6jh.js` | 43501 | `73f3acbf836a8bff0ce79eb6f633961c89674deb22d8bd4f6ceac6ac168461fd` |
| `assets/CompletedResultPanel-zpXnxmbM.css` | 7634 | `15f76ff226795445400719fa1c3d990104e74125f94bfef0a765b46f2f622f7a` |
| `assets/CustomAnalysisEntry-DTWPWPuO.js` | 28999 | `6afb22433d9ab0e1fae9cc4767c3b424eeb0fea5fd7dfe7d90150029358dca81` |
| `assets/CustomAnalysisEntry-WjE-6ulN.css` | 127 | `7f7fe9f2d0329580f3f92043c7a13e2c7641fe5e6613bb0eb69a376fd7660da5` |
| `assets/decisionContinuity-Wo3ol3mv.js` | 9926 | `50dda259fbd9d9c7684fcda4225896ba2ca80ddebc1b08a2b8f9c9a319cea81d` |
| `assets/ExactIgdbCompatibilityEntry-VYgHL0JS.js` | 3137 | `6eba6f6dd024a963342e76816b7077e463e9628a045f6342d0587f95cf1aeb17` |
| `assets/ExamplesAndDemosEntry-CCS4bn3C.js` | 2956 | `2a6646d4d9cdf3257138416614c137d05a30ca74de1ce647474e9d2d889d2b01` |
| `assets/GameIdentityDiagnosticsEntry-CThNelBv.js` | 3869 | `7d2076fdc783e7a3b2e49f2b2411c7bc62c9ec6e7244ce9073bef58119ee85c6` |
| `assets/index-CAuv6gRp.js` | 611923 | `a50e3838e6e4f0c727e587ce4c88cf4eb92fae960c085f21cc06258c79adf209` |
| `assets/index-DrdKVgqZ.css` | 33374 | `9c66a8c8e7b65eee9e0e8eaa2c66bed2806a1f23bfde1affa4d081eb7ca15b01` |
| `assets/ManualResearchEntry-DW1oZH0O.js` | 138430 | `506ed78054fd4f53410ee8dbb17475596b09d6667be89819909fa7e3941074ad` |
| `assets/ManualResearchEntry-Dyea3pEs.css` | 22016 | `c55e798c19defac471cb821b4bb62804826602a18129a322093f3045a9f57b04` |
| `assets/projectRecordsApi-B5vU209W.js` | 11380 | `9b608cf0da6542b448f696fde700aba1f1e7522a59a4af0fca559817191662ca` |
| `assets/ProjectRecordsEntry-BPVtybec.js` | 23358 | `81e4a3ced32446bda01efe3fd01ef773463fd1ecabdf8f42cae0a8fbe64be6a9` |
| `assets/ProjectRecordsEntry-hwi8X6DT.css` | 2758 | `e61c3565a2cdd216535ad7dd3e5ee5996c4472328491759096081c506e666778` |
| `assets/RecentReportsEntry-ATTKGHY-.css` | 3258 | `a1ffdda2827548cca13d5afc369464e955f4d82cd925439cc0324c9a85ae5f31` |
| `assets/RecentReportsEntry-ClqLfu0W.js` | 53808 | `3d1efc41dcfb92516059ef4e02ec42c635c48ffb4a5e8e3efd4b9888e30fc50c` |
| `assets/SavedWorkEntry-g4sOXaAT.js` | 4607 | `99fbe24adacd8ce29869ee2880aaf65815ad371857e51d473e28efda3fd6c3bc` |
| `gmi-mark.svg` | 440 | `849ecb5b87c7712256c4e9fd885ba37bd0350f5809e0ef8caa752f8188c5c680` |
| `index.html` | 481 | `8845d617c88e7ea80c176bd774d5059d7705b930786eb0355862331bc275b31e` |

#### webextension/dist/chromium

| Relative file | Bytes | SHA-256 in both builds |
| --- | ---: | --- |
| `assets/contracts.js` | 181 | `06e345d6a4894d7d55a013d02f43c2c0326eacebb81e6a4aef4bf1e5390c04c3` |
| `assets/popup.css` | 1334 | `6f3fd54ed4ad401443fa72cb7e4dafadc9251501df20515e625613a2a94ba8d6` |
| `assets/popup.js` | 759 | `e82229630d064be813af8d8879b054af84d1571a3ff328940d50d1feeec25de5` |
| `assets/worker.js` | 9588 | `be69197ee449c23ef762ebc2ec41761c390f8dcb2f869e0377eaf6dcf8a83788` |
| `icons/gmi-mark-128.png` | 4730 | `b394c6173f5212458187b33c5c3f7efb2579c6f0b134829e1e652260226ae593` |
| `icons/gmi-mark-16.png` | 641 | `9affbe0088663b9feb03ccc4fd391a0d6c1b584a6d765cf0d893c95ee5c89e34` |
| `icons/gmi-mark-32.png` | 1200 | `7f63737ff5c85812735e07a78944faca941fc0364029d3ad18a579eb40d71c96` |
| `icons/gmi-mark-48.png` | 1770 | `a2a4d69ce66f7e9870196cc04b55ff0d3eeda83a9bb3c14fc3585714728f98d7` |
| `manifest.json` | 768 | `f7a3ce3b6b4b755a9d2fa0e3d34a9cf53670c7b4dab6b98256b4b0a7f99e1931` |
| `popup.html` | 1170 | `8121ebf9ccfcae30c04490078b878a1421f229c668334d432b1d7c390d8d652b` |

#### webextension/dist/chromium-test

| Relative file | Bytes | SHA-256 in both builds |
| --- | ---: | --- |
| `assets/contracts.js` | 181 | `06e345d6a4894d7d55a013d02f43c2c0326eacebb81e6a4aef4bf1e5390c04c3` |
| `assets/marker.js` | 1399 | `1c0bc1acd6509948bc789fd3aab345e1b78f2503b3a6a907dc6ffabda9e7556f` |
| `assets/offlineAcceptanceDiagnostics.js` | 617 | `a6236ae3e701d7f7d24c9d151e1df889f8177780a887c73e6c6aab85bfadb029` |
| `assets/popup.css` | 1334 | `6f3fd54ed4ad401443fa72cb7e4dafadc9251501df20515e625613a2a94ba8d6` |
| `assets/popup.js` | 2457 | `f12311c1cbd3c350d587a79dea65354f631659dfe1fe6c0064d4507ab5ef3360` |
| `assets/worker.js` | 7337 | `d226585e47043d5e1274d0e958cdfdcef8ae710d72158b29d3040b62805c41d0` |
| `icons/gmi-mark-128.png` | 4730 | `b394c6173f5212458187b33c5c3f7efb2579c6f0b134829e1e652260226ae593` |
| `icons/gmi-mark-16.png` | 641 | `9affbe0088663b9feb03ccc4fd391a0d6c1b584a6d765cf0d893c95ee5c89e34` |
| `icons/gmi-mark-32.png` | 1200 | `7f63737ff5c85812735e07a78944faca941fc0364029d3ad18a579eb40d71c96` |
| `icons/gmi-mark-48.png` | 1770 | `a2a4d69ce66f7e9870196cc04b55ff0d3eeda83a9bb3c14fc3585714728f98d7` |
| `manifest.json` | 819 | `a0eefd25322263bcbe12e55654210d84ae63084f707c8a2d61fd38a067d7748f` |
| `offline-acceptance.html` | 1192 | `c63e6f993748f142f32d007072865d972a52364ea8efb8a8a5c9ee5aa3d8f3d4` |
| `popup.html` | 1170 | `8121ebf9ccfcae30c04490078b878a1421f229c668334d432b1d7c390d8d652b` |


## Warnings, failed preparation and evidence disposition

Accepted baseline Setup emitted `whatwg-encoding@3.1.1` deprecation once per workspace. Final Setup emitted none. This conclusion is corroborated by full lock graphs and installed scans; it is not inferred from quiet logs alone.

The final WebExtension suite emitted four `Could not parse CSS stylesheet` messages: two in `parserParity.test.ts`'s accepted-marker-variants case, one in `capture.test.ts`, and one in `fixtureParity.test.ts`. Inspected fixtures contain deliberately invalid style sentinel text. All exact capsule/parser assertions passed; fixtures, error output and logging were not changed or suppressed. The baseline did not emit those four messages. The final frontend warning/error disposition is no stderr or unhandled-error diagnostics. The unchanged Vite chunk advisory is separate from deprecation and CVEs. Each final backend full suite emitted 19 existing deprecations: one Starlette/AnyIO alias warning and 18 Alembic path_separator warnings.

Preparation failures are retained separately from substantive test results:

- Creation of a generic external runner helper was rejected before execution with only `blocked by policy`. The helper was abandoned and never created. The result did not identify command length, Guardian or a particular policy as the cause. No permission, safety policy or persistent configuration was changed. Explicit bounded task commands subsequently executed.
- An offline npm diagnostic attempted to locate a package named node and returned ENOTCACHED; nothing was downloaded or installed by that diagnostic.
- An initial TOML delimiter extraction produced an empty external Setup copy; structured TOML extraction corrected it before execution. One Setup invocation failed before root resolution because its task-child PATH referenced the wrong Git directory. Another failed its final Python authority check because attempted environment null-setting left empty provider variables. The corrected allowlisted child environment removed those variables, used the discovered Git path, and the exact unchanged Setup then passed.
- A graph-summary display needed PowerShell's hashtable JSON parsing for the lockfile's empty root key. An installed scan first could not find rg in the sanitized PATH and was corrected using its discovered exact executable. Neither was a passing test, and neither required repository changes. A read-back protocol probe initially expected raw GitHub API blob JSON; the connector actually returns decoded UTF-8. The corrected protocol was checked against native Git's full blob bytes, length and SHA-256 before delivery.
- The first clean CLI invocation used a compact UUID without hyphens. The canonical verifier correctly rejected that output-root format before creating outputs. Fresh correctly formatted UUID roots passed the unchanged verifier for clean and hostile environments. The failed invocation log remains retained. The first complete maintenance-document write was rejected before execution by Windows command-line length error 206; a subsequent standard-input probe found the non-interactive runner's input already closed and created no file. The document was then constructed at its approved target using bounded literal insertions, with exact byte read-back and complete native-Git diff verification after each insertion.
- The baseline focus failure, both frontend full-run failures and overlapping backend full-test failure are real failures described above. They were resolved under explicit user repair authorization; no result was silently discarded, relabeled passed, or waived.

Task-owned toolchain, public metadata, synthetic probes, caches, test outputs and logs are **retained**, not cleaned. They contain no accepted live product evidence. G17U/G17W predecessor external directories were not read, traversed or deleted; their inherited dispositions remain unchanged. All task Vitest processes naturally exited; the final zero-current-worktree-Vitest check passed before the final build. No standalone extra final-static batch or nonessential recursive cleanup was required; these activities are **omitted — not passed**, not claimed as newly user-waived or policy-blocked checks. Required file-level read-back/diff review, graph review, actual verification and native-Git delivery checks remain mandatory.

## Roadmap continuity and unexecuted gates

This maintenance implements no G17X offline scaffold, reserves no new authentication phase number, and generates no successor implementation prompt. G17X W2 planning remains closed with Terraform 1.15.9 / auth0/auth0 1.56.0 selected. Full executable secret-exclusion proof, Resend's separate external exception approval, real backend/custody, tenant/region/domain/plan/settings and resource operations retain their own gates. User approval for this maintenance is not scaffold approval.

The following inherited work remains unchanged:

- AuthDB-4, provider events, operator enrollment/MFA/fresh step-up/recovery, account lifecycle with the 30-day grace period, session revocation, audit and quotas.
- Report History / Project Records PostgreSQL, owner RLS, canonical BYTEA artifacts, per-user latest five, immutable lineage and metadata-v1 readability.
- Explicit-owner filesystem migration with backup/copy-first, stage/verify/activate/cutover, rollback and no indefinite dual-write; owner-safe export and deletion convergence across AuthDB/report/project/artifact/Auth0.
- OpenCritic -> IsThereAnyDeal -> Gamalytic, with independent legal/method/offline/live gates. Minimum requires at least one source fully accepted; preferred requires three; zero requires rebaseline.
- Hosting, secrets, TLS, observability and quotas; managed PostgreSQL backup/PITR, isolated restore and artifact parity.
- G12.1–G12.5 continuity, Custom Preview-before-Run and decision continuity, seven report families, language and compatibility boundaries.

Gate 1 remains G14.2 Closed / Overall Mixed-Narrow accepted with retained limitations. Gate 2 remains mandatory, unapproved and not started: at least three non-developer participants and four games in aggregate. Gates 3–6 are not closed here. Existing minimum/preferred/post-v1.0 scope and inherited estimates are not recalculated. This closes only the actually verified maintenance work, not overall dependency/security acceptance.

Real browser/Chrome/Edge/200%/native-download, real PostgreSQL/Docker/migrations, Auth0/Resend/provider resources, IaC, harness 6a/BFF 6b, hosted recovery, source-live and Gate 2 acceptance are all **OMITTED — NOT PASSED**. Build parity is not a substitute for those gates.

## Delivery contract and subsequent independent review

Delivery uses exactly one path: local-only `codex/maintenance-jsdom-test-dependencies` from B, seven-path material M titled `chore: upgrade jsdom test dependency chains`, direct fast-forward into the primary worktree's main, one main-only push and complete read-back, then a two-path status S titled `docs: record jsdom dependency maintenance push status`, followed by the second main-only push/read-back. M's sole parent must be B; S's sole parent must be M. Fresh remote guards must equal B and M before their respective pushes. Each push has one main refspec and `--no-follow-tags`. No PR, remote feature, merge commit, force, amend or third correction is part of this contract.

Only after material first-push/read-back succeeds may handoff/history record M's actual generated SHA/tree/parent/stats and verification. Those status records must not predict their own SHA, second-push success or independent closure. Actual delivery identities belong to the subsequent status records and final native/direct/GitHub read-back, not invented values in this pre-push material record. Final verification must prove B -> S has two linear commits/nine unique paths and all seven material blobs are unchanged by S. The local feature stays at M.

The preserved tag is `v0.9-provider-neutral-game-research`, annotated object `3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled target `6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`. Its Release 370723421, `v0.9 — Provider-Neutral Game Research`, is published, non-prerelease, latest and has zero custom assets. Read-only starting checks matched; final delivery must recheck without changing it.

Independent post-delivery review is still required and has not been performed by this implementation record. The final pushed main SHA must be supplied for that review. Completion of this maintenance does not begin an IaC or authentication successor.

Delivery was authorized, but no executable tag or Release contract was part of this slice.

## Later independent bounded closure and execution-maintenance relationship

On 2026-09-06 the user supplied: **Pass — bounded jsdom dependency maintenance
accepted, with documented scope extensions, local timing changes and retained
diagnostics.** The review inspected GitHub main/commits/compare, both test
patches, current manifests, this record, current AGENTS and official public
sources. It did not rerun npm audit, installed-tree scans, tests/build or inspect
Windows worktrees or old temporary directories.

This records only that bounded closure. Actual delivery was seven material
paths plus two status paths: exact jsdom 27.4.0 in both workspaces, the recorded
additional Browserslist 4.28.7 security repair, the focus-effect wait, five
case deadlines and one navigation wait in two tests. Approval history comes
from user-supplied execution/review reports and repository records, not missing
approval conversations independently witnessed by the later task. Prior
failures, accepted tests, warnings, hashes and delivery facts above remain intact.

The separate [bounded execution maintenance](maintenance_codex_bounded_execution_and_failure_classification.md)
distinguishes policy rejection, Windows 206, closed stdin, environment/locator
errors, real test failures and omitted/waived activities. It preserves unknown
historical root causes and existing proportional waivers. P1 checks current
exact reads/diffs and P2 checks an in-memory synthetic dictionary; P3 was not
executed. These are not repeated dependency, product or provider acceptance.
No old helper/cleanup/final batch or evidence directory was replayed/touched;
no new runner/framework, test, dependency, configuration or runtime change was
made. The original 410-line body remains a byte-identical prefix. Historical
retention and diagnostics remain limitations; G17X scaffold and all inherited
roadmap/acceptance boundaries remain separately gated and unstarted here.
