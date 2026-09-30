"""Code-owned source locations only; never serialize exceptions or frame locals."""

from __future__ import annotations

# Keep these labels finite. Absolute filenames and provider values are not receipts.
_COMPONENTS = {
    f"game_market_intel.sources.{name}": name
    for name in (
        "igdb_game_profile",
        "igdb_critic_identity",
        "joint_igdb_identity",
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


def source_failure_location(error: BaseException) -> tuple[str, int | None]:
    component = "unknown"
    line: int | None = None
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
                component, line = label, trace.tb_lineno
            trace = trace.tb_next
        current = current.__cause__ or current.__context__
    return component, line
