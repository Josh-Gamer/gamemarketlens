# Render Node alignment — September 28, 2026

Role: bounded production configuration and acceptance record. The user explicitly
approved upgrading production configuration after the remaining Render Node
24.14.1 override was explained. Scope: set only NODE_VERSION to24.21.0, rebuild
and deploy the existing service, then read back build, startup and readiness.
This closes only the production Node-version gap recorded in the R6/interface
handoff. Schema, credentials, research/registration, costs, source admission,
Auth0 Action Node22 and independent acceptance remain unchanged.

## Authority and exact change

- Starting pushed main: `efd270b4be05e71e4b63bc50955add894a1fa448`, tree
  `e21b541009d52a90f5f45e2c386fb4911d34d88c`, sole parent c27ca7c.
  Fresh native fetch/FETCH_HEAD/HEAD/main/origin/main/direct remote and GitHub
  agreed; both assigned feature and primary worktrees were clean.
- Reuse assigned e4d2 feature `codex/gamemarketlens-r6-redesign`. Repository
  render.yaml already pins24.21.0; no executable source or Blueprint edit needed.
- Existing Render service `srv-daj0dkm7bikc73aac6g0` was operated in the existing
  authenticated Chrome session. Only its exact NODE_VERSION row was revealed
  and changed from24.14.1 to24.21.0; no credential values were revealed or exported.
- The first focus/fill reached the masked-value reveal layer and left24.14.1.
  Fresh DOM inspection identified the actual field; the next fill was independently
  read back as24.21.0 before Save, rebuild, and deploy. No failed value was saved.
- This user-approved configuration deploy is distinct from the preceding normal
  Auto-Deploy of c27ca7c. It used source efd270b, whose only added changes are the
  two status documents. Runtime source remains the CI-accepted material.

## Observed result

- Deploy `dep-dasujsvpn0mc73a54oa0`: manually deployed via Dashboard,
  **Deploy succeeded | Live**, duration1m39s, initiated2026-09-28T04:15:47Z.
- Build log explicitly selected **Node.js24.21.0 via NODE_VERSION**, observed
  04:16:17Z and04:16:37Z; build successful04:16:45Z. Python service topology stayed
  unchanged. System/project/frontend/extension CI and Render now agree on24.21.0;
  Auth0 Action's independent Node22 compatibility target remains.
- Safe application startup2026-09-28T04:17:16.975721Z reported research mode
  **closed**, policy null, ends_at null; service-live line04:17:27Z.
- HTTPS readiness at2026-09-28T04:17:55.7203875Z returned **204**, zero bytes,
  Cache-Control:no-store with ordinary certificate validation.
- A safe deployment-page screenshot was visually checked and retained externally;
  actual bytes are JPEG (88,788 bytes), named .jpg. It is not native PNG evidence.

## Verification and boundaries

The unchanged executable material already passed full CI36374028010:
9783 backend/two existing skips,1322 frontend,129 extension, both582-file typing
checks,733-file Ruff,seven offline CLI paths, protected build/loader and extension
build. Status efd270b passed docs CI36376714972/job108783948757: classification and
required-step verification passed;19 runtime steps were SKIPPED, not rerun passes.
This operation adds an actual Render24.21.0 build/start/health check, not another
full production test run. No login, report generation/download, live source/model
call, migration, credential change or private production report read was initiated.

Existing final UI/200%/native-PDF acceptance remains valid for unchanged UI source;
no further zoom, certificate installation or protected fixture was needed. All
prior NOT RUN/OMITTED/PARTIAL gates remain. The runtime-baseline index now links
this dated Node observation and labels R6 PDF v4 as historical alongside current
v5; that wording does not create new PDF or production-data acceptance.

Only this record and the affected runtime-baseline index are material repository
changes for the follow-up. Exact doc CI and final Git delivery belong to the
handoff/status correction. No tag or Release specification applies.
