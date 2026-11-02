"""Exact successors for language policy and independent SQL custody."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from game_market_intel.sources.igdb_language_profile import LANGUAGE_FIELDS
from game_market_intel.storage.postgresql import commercial_policy_rules as commercial
from game_market_intel.storage.postgresql import language_collection_rules as language
from game_market_intel.storage.postgresql import news_competition_identity as previous

if TYPE_CHECKING:
    from test_commercial_policy_admission import OLD_POLICY
else:
    from tests.unit.test_commercial_policy_admission import OLD_POLICY


def test_language_policy_is_an_explicit_addition_to_commercial_admission() -> None:
    predecessor = commercial.uniform_validator(OLD_POLICY)
    updated = language.policy(predecessor)
    assert "p_policy ? 'language_profile' THEN 1 ELSE 0 END" in updated
    assert (
        "jsonb_typeof(p_policy->'language_profile') IS DISTINCT FROM 'string'"
        in updated
    )
    assert (
        "'igdb-language-profile-request-v1','igdb-language-profile-request-v2'"
        in updated
    )
    assert "Uniform language profile selection unavailable." in updated
    for protection in (
        "Uniform commercial inventory unavailable.",
        "supplier_allowance_sha256",
        "maximum_comparison_details",
        "profile_permission",
        "starts:=",
    ):
        assert protection in updated
    with pytest.raises(ValueError):
        language.policy(updated)
    with pytest.raises(ValueError):
        language.policy("SELECT true")


@pytest.mark.parametrize("delimiter", ["$competition_news_identity$", "$function$"])
def test_language_identity_adds_exact_custody_without_replacing_old_guards(
    delimiter: str,
) -> None:
    prior = previous.VALIDATE.replace("$competition_news_identity$", delimiter)
    updated = language.identities(prior)
    for protection in (
        "Collection news identity input unavailable.",
        "Collection news identity inventory differs.",
        "Collection news identity profile differs.",
        "Collection news identity edge differs.",
        "Collection news identity provider differs.",
        "Collection language identity or purpose differs.",
        "Collection language query, time or content differs.",
        "gmi.news_binding_canonical(identity_row,0)",
        "identity_row#>'{profile,use}'",
        "unknown_not_unsupported",
        "strategy_evidence_v6",
        LANGUAGE_FIELDS,
    ):
        assert protection in updated
    assert "CREATE FUNCTION gmi.validate_competition_news_identities(" in updated
    assert "SECURITY INVOKER" in updated
    assert "GRANT " not in updated
    assert "INSERT " not in updated
    assert "__LANGUAGE_FIELDS__" not in updated
    with pytest.raises(ValueError):
        language.identities(updated)
    with pytest.raises(ValueError):
        language.identities("SELECT true")
