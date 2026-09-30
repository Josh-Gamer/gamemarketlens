"""Joint titles tolerate capitalization without accepting a different product."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from game_market_intel.sources.steam_store_html import (
    SteamStoreHtmlProjectionError,
    project_steam_store_html,
)

if TYPE_CHECKING:
    from test_steam_store_product_page import _NOW, _html
else:
    from tests.unit.test_steam_store_product_page import _NOW, _html


@pytest.mark.parametrize("title", ["HADES", "hades", "HaDeS"])
def test_joint_title_retains_observed_spelling(title: str) -> None:
    result = project_steam_store_html(
        _html(title=title),
        steam_app_id=1145360,
        expected_title="Hades",
        retrieved_at=_NOW,
        allow_title_case_variants=True,
    )
    assert result.validated_title == title


@pytest.mark.parametrize(
    "title", ["HADES II", "HADES COMPLETE EDITION", "HADES!", "HADÉS"]
)
def test_capitalization_policy_does_not_admit_other_titles(title: str) -> None:
    with pytest.raises(SteamStoreHtmlProjectionError) as error:
        project_steam_store_html(
            _html(title=title),
            steam_app_id=1145360,
            expected_title="Hades",
            retrieved_at=_NOW,
            allow_title_case_variants=True,
        )
    assert error.value.category == "source_identity_mismatch"


def test_case_variants_do_not_override_the_appid() -> None:
    with pytest.raises(SteamStoreHtmlProjectionError) as error:
        project_steam_store_html(
            _html(title="HADES", canonical="https://store.steampowered.com/app/9/"),
            steam_app_id=1145360,
            expected_title="Hades",
            retrieved_at=_NOW,
            allow_title_case_variants=True,
        )
    assert error.value.category == "source_identity_mismatch"


def test_two_title_nodes_may_differ_only_by_case() -> None:
    page = _html(title="HADES").replace(
        '<div class="apphub_AppName">HADES</div>',
        '<div class="apphub_AppName">HADES</div>'
        '<div class="apphub_AppName">Hades</div>',
    )
    result = project_steam_store_html(
        page,
        steam_app_id=1145360,
        expected_title="Hades",
        retrieved_at=_NOW,
        allow_title_case_variants=True,
    )
    assert result.validated_title == "HADES"
