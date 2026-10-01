"""Resolve display-only IGDB artwork from the validated saved identity binding."""

from game_market_intel.research_reports.joint_report import JointReportExport


def bound_visual_game_id(value: JointReportExport) -> int | None:
    """Native QIDs/AppIDs never enter the IGDB image namespace."""
    identity = value.report.research_object
    if identity.canonical_source == "IGDB":
        return int(identity.canonical_source_id)
    binding = next(
        (row for row in value.descriptor.scope.bindings if row.stream == "igdb"),
        None,
    )
    if (
        binding is None
        or binding.method != "official_cross_id"
        or any(
            row.stream == "igdb" and row.reason == "identity_conflict"
            for row in value.outcomes
        )
    ):
        return None
    return int(binding.provider_id)
