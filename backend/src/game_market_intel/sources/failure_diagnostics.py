"""Code-owned source locations only; never serialize exceptions or frame locals."""

from __future__ import annotations

# Keep these labels finite. Absolute filenames and provider values are not receipts.
_COMPONENTS = {
    f"game_market_intel.sources.{name}": name
    for name in (
        "igdb_game_profile",
        "igdb_critic_identity",
        "joint_igdb_identity",
        "joint_transport",
        "steam_store_html",
        "steam_store_product_page",
        "steam_store_transport",
        "steam_user_reviews",
        "opencritic_critic",
        "itad_prices",
        "itad_projection",
        "wikidata_game_profile",
    )
}
_COMPONENTS.update(
    {
        f"game_market_intel.{name}": name
        for name in (
            "api.bff_trial_runtime",
            "api.bff_joint_resources",
            "api.bff_study_host",
            "api.bff_quality_study",
            "api.bff_study_collection",
            "identity.service",
            "identity.igdb",
            "identity.transport",
            "services.experiment_acquisition",
            "services.experiment_bridge",
            "services.experiment_collection",
            "services.experiment_comparison",
            "services.experiment_control",
            "services.experiment_custody",
            "services.experiment_fresh_run",
            "services.experiment_seal_handoff",
            "services.experiment_successor",
            "services.experiment_fresh_sources",
            "services.experiment_linked_worker",
            "services.experiment_native_reader",
            "services.experiment_native_replay",
            "services.experiment_native_strategy",
            "services.experiment_panel",
            "services.experiment_panel_accounts",
            "services.experiment_panel_admission",
            "services.experiment_panel_cell",
            "services.experiment_panel_gate",
            "services.experiment_panel_launch",
            "services.experiment_panel_preflight",
            "services.experiment_panel_projection",
            "services.experiment_panel_queue",
            "services.experiment_panel_recovery",
            "services.experiment_panel_runtime",
            "services.experiment_panel_worker",
            "services.experiment_permissions",
            "services.experiment_source_review",
            "services.experiment_supervisor",
            "services.experiment_supply",
            "services.experiment_transport",
            "research_reports.quality_pair.experiment_sources",
            "research_reports.quality_pair.experiment_release",
            "research_reports.quality_pair.experiment_target",
            "storage.postgresql.evaluation_source_journal",
            "storage.postgresql.evaluation_store",
            "api.bff_direct_research_runtime",
            "api.bff_direct_research_http",
            "api.bff_research_admission",
            "storage.postgresql.research_trial",
            "storage.postgresql.joint_sources",
            "storage.postgresql.joint_registry",
            "storage.postgresql.research_cost",
            "research_reports.controlled_research",
            "api.bff_joint_runtime",
            "services.joint_game_evidence",
            "research_reports.joint_synthesis",
            "research_reports.joint_report",
            "research_reports.cost_provider",
            "api.bff_initial_strategy",
            "services.owned_competition_models",
            "services.strategy_model_work",
            "research_reports.strategy_agents",
            "research_reports.strategy_provider",
            "research_reports.strategy_semantic_units",
        )
    }
)


def source_failure_trace(error: BaseException) -> tuple[tuple[str, int], ...]:
    locations: list[tuple[str, int]] = []
    seen: set[int] = set()
    current: BaseException | None = error
    for _ in range(8):
        if current is None or id(current) in seen:
            break
        seen.add(id(current))
        trace = current.__traceback__
        while trace is not None:
            label = _COMPONENTS.get(trace.tb_frame.f_globals.get("__name__", ""))
            if label is not None:
                locations.append((label, trace.tb_lineno))
                locations = locations[-12:]
            trace = trace.tb_next
        current = current.__cause__ or current.__context__
    return tuple(locations)


def source_failure_location(error: BaseException) -> tuple[str, int | None]:
    locations = source_failure_trace(error)
    return locations[-1] if locations else ("unknown", None)
