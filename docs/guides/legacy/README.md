# Retained legacy backend and held data

Status: current compatibility/data guide. The legacy React workbench, including Manual Intake, Custom Analysis, Structured Review, decisions and Projects UI, is retired. The explicit backend/CLI compatibility remains; default local report-only16/16 and legacy30/30 remain separate compositions. This is not a second hosted product or an automatic v1.1 promise.

The backend's explicit `create_legacy_app` factory owns legacy composition; the default app does not enable it through a request flag or environment surface switch. Frontend `legacy.html` is removed. Existing browser drafts are not automatically read or cleared; see the exact cleanup boundary in the [retirement record](../../project/legacy-frontend-retirement.md). Follow the exact [backend](../../../backend/README.md) and [frontend](../../../frontend/README.md) workspace instructions; the retired UI is no longer a supported local entry.

For historical input semantics, consult [manual packet workflow](research_packet_workflow.md), [packet showcase](manual_research_packet_showcase.md) and the [offline current-analysis sample](sample_report.md) for retained input/evidence/decision semantics; their old UI instructions are historical, not current frontend entry instructions. Original source labels, normalized cmp/fb evidence, citation coverage and display-only review metadata remain distinct.

Projects retain explicit-root, metadata-only persistence. D1 private sidecars are the narrow approved decision-context exception: plaintext JSON, no automatic TTL or secure-erase guarantee, not general full-report persistence. Existing held-data export/delete/custody responsibilities remain; excluding legacy from hosted does not establish that no data exists. ProjectPG/cloud migration has no schedule. See [data responsibilities](../../project/responsibilities.md#b---legacy-and-held-data-custody).

Earlier proposals/decisions are accessible through the [contract catalog](../../contracts/README.md) and [historical index](../../history/milestone_history.md). Their date or directory does not grant execution authority.
