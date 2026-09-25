# Maintenance.4 — nanoid Security Lock and Verification-Tooling Governance

## Decision and classification

Maintenance.4 is a bounded transitive-development-dependency security update
and stable verification-governance slice. It moves the WebExtension lock from
`nanoid` 3.3.17 to 3.3.18, the patched version selected by npm within PostCSS's
existing `^3.3.17` range, and records durable outer-wait and native-PNG evidence
rules learned during Maintenance.3 verification.

The slice changes no application runtime source, package manifest, direct
dependency, Vite version, Vitest configuration, test assertion, worker, retry,
per-test timeout, browser permission, endpoint, API, schema, provider, report,
capture protocol, persistence, history, Environment configuration, tag, or
Release behavior.

## Starting authority and delivery boundary

Implementation starts from pushed `main`
`96ed8721dca3d296df739eb589f14e2f1ae36d63` (`docs: record Maintenance.3 push
status`), tree `2f2d6dfc25c9cca90f0f11be5b97662485692b36`, with sole parent
`2485ba6fc7b82659987d65a70735568f065f1e98`.

Delivery is direct fast-forward only: one local Maintenance.4 feature branch
produces one three-path material commit, clean `main` is fast-forwarded and
pushed, and only `PROJECT_HANDOFF.md` plus `docs/history/milestone_history.md`
receive the compact pushed-status correction and second push. There is no remote
feature branch, pull request, merge commit, force push, tag, GitHub Release, or
repository metadata action.

## Dependency-security contract

The vulnerable path is WebExtension development tooling:
`vite@7.3.6 -> postcss@8.5.26 -> nanoid@3.3.17`. The npm advisory applies to
`nanoid <3.3.18`. The repository does not declare `nanoid` directly; npm's
lock-only audit fix updates exactly the transitive lock entry to 3.3.18 and
refreshes its registry artifact integrity while retaining the current manifest
and parent dependency ranges.

The tracked automatic Codex Environment remains the exclusive owner of
lockfile-fixed `npm ci`. This slice does not rebuild the existing generated
`node_modules` tree or alter its ignored completion marker. A fresh automatic
Setup consumes the corrected lock. Security acceptance is based on the checked-
in lock graph and npm lockfile audit, not a claim that an already-prepared,
untracked dependency tree was mutated in place.

## Test-assertion disposition

The two WebExtension static-test failures discovered during Maintenance.3 were
caused by using the unavailable `jest-dom` matcher `toHaveAttribute`. They were
already corrected inside Maintenance.3 with native DOM `getAttribute` assertions
because that slice could not ship with a failing required gate. Maintenance.4
therefore verifies those owning tests and the full WebExtension suite but makes
no duplicate test edit and does not add `jest-dom`.

## Full-frontend outer-wait governance

The canonical full frontend suite remains Vitest's checked-in default-parallel
execution contract. Its first invocation in a task now receives at least a
30-minute repository-external outer waiting allowance because the current
Windows suite routinely runs longer than ten minutes. This is caller/process
observation time only. It changes no Vitest or per-test timeout, worker, pool,
isolation, file parallelism, retry, reporter, assertion, script, dependency, or
checked-in configuration.

An early outer-wait expiry remains an incomplete environment execution rather
than a pass or test failure. Existing current-worktree process attribution,
single-invocation, observation, precise cleanup, zero-residual, exact-command
rerun, and real-failure stop rules continue to apply.

## Native-PNG evidence governance

Screenshot authority comes from persisted bytes, not a requested format, MIME
label, filename, or extension. Required PNG evidence must pass signature, first-
chunk `IHDR`, exact-dimension, bounded chunk/metadata, visual/privacy, and
SHA-256 checks before downstream use or delivery. JPEG-signature bytes targeting
a `.png` path are rejected, never renamed or converted into required PNG
evidence, and are overwritten by a fresh native capture or removed from the
validated task-owned temporary root.

The default recapture path is the same controlled tab's CDP
`Page.captureScreenshot(format: "png")`. If a Windows compositor repeats or
clips a large single frame, the bounded fallback is same-tab, DPR-calibrated,
native-PNG segmented capture plus deterministic stitching. Every segment and the
final image must be verified; no JPEG intermediate is permitted, transient
emulation must be restored, and the delivery record must disclose the segmented
method rather than claim one untouched frame.

## Verification and exact material scope

Material verification covers lock parsing, the exact transitive dependency
path, a zero-vulnerability npm lockfile audit, WebExtension typecheck, the full
default-parallel WebExtension Vitest suite, production and isolated-acceptance
builds, absence of `toHaveAttribute`, Markdown/path/static checks, and
`git diff --check`. The unrelated ten-plus-minute frontend full suite is omitted,
not passed: this slice changes its caller-side governance only and does not touch
frontend code, tests, dependencies, or configuration.

The material commit owns exactly three paths: this contract, `AGENTS.md`, and
`webextension/package-lock.json`. `PROJECT_HANDOFF.md` and milestone history are
excluded until the post-push status correction. All package manifests, frontend
files, runtime source, tests, Environment files, screenshots, and WebExtension
production source remain outside the material scope.
