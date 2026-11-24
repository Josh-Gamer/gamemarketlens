"""Event publication must replay the source selection used at dispatch."""

import pytest

from game_market_intel.storage.postgresql import (
    event_absence_publication,
    event_model_completion,
    event_model_records,
    official_site_policy,
    verified_official_sites,
)


@pytest.mark.parametrize(
    ("signature", "predecessor"),
    [
        (event_model_completion.INPUT_SIGNATURE, event_model_completion.INPUT),
        (event_absence_publication.INPUT_SIGNATURE, event_absence_publication.INPUT),
    ],
)
def test_publication_replays_dispatch_site_policy(
    signature: str, predecessor: str
) -> None:
    def discovery(body: str) -> str:
        return next(
            line for line in body.splitlines() if line.strip().startswith("discovery:=")
        )

    dispatch = verified_official_sites.TRANSFORMS[
        "read_event_model_input_internal(uuid,uuid,integer)"
    ]
    expected = discovery(
        dispatch(official_site_policy.saved_input(event_model_records.READ))
    )
    assert "derive_selected_site_search(" in expected
    assert "news_binding_time(started+interval '240 seconds')" in expected

    saved = verified_official_sites.TRANSFORMS[signature](predecessor)
    assert discovery(saved) == expected
    assert saved.replace(expected, discovery(predecessor), 1) == predecessor
