# Explicit local legacy workbench

Status: retained local compatibility, outside the hosted default. Manual Intake, Custom Analysis, Structured Review, analyst decisions and Projects remain available through their explicit local opt-in. Default local report-only16/16 and legacy30/30 are separate measured compositions; legacy is not a second hosted product or an automatic v1.1 promise.

The backend's explicit `create_legacy_app` factory owns legacy composition; the default app does not enable it through a request flag or environment surface switch. Frontend `legacy.html` is the opt-in entry. Follow the exact [backend](../../../backend/README.md) and [frontend](../../../frontend/README.md) workspace instructions; this documentation task did not start either server.

Use [manual packet workflow](research_packet_workflow.md), [packet showcase](manual_research_packet_showcase.md) and the [offline current-analysis sample](sample_report.md) for retained input/evidence/decision semantics. Original source labels, normalized cmp/fb evidence, citation coverage and display-only review metadata remain distinct.

Projects retain explicit-root, metadata-only persistence. D1 private sidecars are the narrow approved decision-context exception: plaintext JSON, no automatic TTL or secure-erase guarantee, not general full-report persistence. Existing held-data export/delete/custody responsibilities remain; excluding legacy from hosted does not establish that no data exists. ProjectPG/cloud migration has no schedule. See [data responsibilities](../../project/responsibilities.md#b---legacy-and-held-data-custody).

Earlier proposals/decisions are accessible through the [contract catalog](../../contracts/README.md) and [historical index](../../history/milestone_history.md). Their date or directory does not grant execution authority.
